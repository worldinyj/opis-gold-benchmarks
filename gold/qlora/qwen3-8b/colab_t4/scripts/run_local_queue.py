"""로컬 무인 실행 큐: seq 2048, 기본 SDPA, Qwen3-4B (3-6의 충돌 조건을 피한 설정).

사용: C:\\ft\\.venv\\Scripts\\python.exe scripts/run_local_queue.py
  단계별 로그와 완료 표시는 C:\\ft\\queue\\ 에 남는다. 다시 실행하면 끝난 단계는 건너뛰고,
  학습은 마지막 체크포인트에서 재개한다. 한 단계라도 실패하면 이후 단계는 실행하지 않는다.
  monitor.csv 에는 30초마다 GPU 메모리(전용/공유)를 기록한다(충돌 원인 추적용).
"""
import datetime
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = Path(r"C:\ft\queue")
RUNS = Path(r"C:\ft\runs")
GOLD = r"C:\ft\opis-gold-benchmarks"
COMMIT = "1921921a3e3401b43cd290db08dff348c8ae975a"
BASE = "unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit"
MAX_LEN = "2048"
V1 = RUNS / "qwen3-4b-ta-2048-v1"
V2 = RUNS / "qwen3-4b-ta-2048-v2-ep2"
SMOKE = RUNS / "smoke"

ENV = dict(
    os.environ,
    PYTHONUNBUFFERED="1",
    PYTHONUTF8="1",
    HF_HUB_OFFLINE="1",
    ATTN="sdpa",
    BASE_MODEL=BASE,
    MAX_LEN=MAX_LEN,
)


def now():
    return datetime.datetime.now().strftime("%m-%d %H:%M:%S")


def append(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def status(msg):
    print(f"{now()} {msg}", flush=True)
    append(QUEUE / "status.log", f"{now()} {msg}")


def monitor(stop):
    cmd = (
        "$c=(Get-Counter '\\GPU Adapter Memory(*)\\Dedicated Usage','\\GPU Adapter Memory(*)\\Shared Usage').CounterSamples;"
        "$d=($c|?{$_.Path -like '*dedicated*'}|Measure-Object CookedValue -Sum).Sum/1GB;"
        "$s=($c|?{$_.Path -like '*shared*'}|Measure-Object CookedValue -Sum).Sum/1GB;"
        "'{0:N2},{1:N2}' -f $d,$s"
    )
    while not stop.is_set():
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=25)
            append(QUEUE / "monitor.csv", f"{now()},{out.stdout.strip()}")
        except Exception as e:  # 모니터 실패가 작업을 멈추면 안 된다
            append(QUEUE / "monitor.csv", f"{now()},error {type(e).__name__}")
        stop.wait(30)


def execute(args, env, log, marker, limit_min):
    """자식을 실행한다. 일부 실행은 끝나거나 오류가 난 뒤에도 프로세스가 남으므로(HIP 종료 처리) 로그로도 판정한다."""
    start_size = log.stat().st_size if log.exists() else 0
    with open(log, "a", encoding="utf-8") as f:
        p = subprocess.Popen([sys.executable, *map(str, args)], cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
    t0, size, changed = time.time(), -1, time.time()
    while p.poll() is None:
        time.sleep(5)
        with open(log, "rb") as f:
            f.seek(start_size)
            new = f.read().decode("utf-8", errors="replace")
        if len(new) != size:
            size, changed = len(new), time.time()
        quiet = time.time() - changed
        ok = marker in new and quiet > 60
        bad = "Traceback (most recent call last)" in new and quiet > 120
        late = time.time() - t0 > limit_min * 60
        if ok or bad or late:
            # venv 런처가 실제 파이썬을 자식으로 두므로 트리째 종료한다(대상은 이 큐가 띄운 PID뿐).
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            p.wait()
            return 0 if ok else ("시간 초과" if late else "오류 후 멈춤")
    with open(log, "rb") as f:
        f.seek(start_size)
        new = f.read().decode("utf-8", errors="replace")
    if p.returncode == 0 and marker not in new:
        return "완료 문구 없음"
    return p.returncode


def run(name, args, marker, limit_min, env=None):
    done = QUEUE / f"{name}.done"
    if done.exists():
        status(f"[{name}] 이미 완료, 건너뜀")
        return
    log = QUEUE / f"{name}.log"
    status(f"[{name}] 시작")
    code = execute(args, dict(ENV, **(env or {})), log, marker, limit_min)
    if code != 0:
        status(f"[{name}] 실패(exit={code}). 로그: {log}. 이후 단계를 중단한다.")
        sys.exit(1)
    done.write_text(now(), encoding="utf-8")
    status(f"[{name}] 완료")


def head(src, dst, n):
    lines = (ROOT / src).read_text(encoding="utf-8").splitlines()[:n]
    (ROOT / dst).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / dst).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    QUEUE.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    threading.Thread(target=monitor, args=(stop,), daemon=True).start()
    status("큐 시작")

    run("0_data", ["scripts/build_dataset.py", "--gold-dir", GOLD, "--base-model", BASE,
                   "--max-len", MAX_LEN, "--expected-commit", COMMIT], "정답셋 커밋:", 10)

    # 1: 본 실행 전에 학습·저장·채점 경로를 작은 입력으로 한 번 통과시킨다.
    head("data/train.jsonl", "data/smoke/train.jsonl", 8)
    head("data/valid.jsonl", "data/smoke/valid.jsonl", 6)
    run("1a_smoke_train", ["scripts/train_qlora.py"],
        env={"DATA_DIR": "data/smoke", "OUT_DIR": str(SMOKE), "GRAD_ACCUM": "4", "SAVE_STEPS": "1"}, marker="완료. 다음:", limit_min=20)
    run("1b_smoke_eval", ["scripts/eval_pweak.py", "--base-model", BASE, "--adapter", SMOKE / "final_adapter",
                          "--data", "data/smoke/valid.jsonl", "--out", "runs/eval_smoke.json"], "→ ", 15)

    # 2: 안정성 게이트(계획서 Phase 2-4, seq 2048)
    run("2_soak", ["scripts/bench_qlora.py"], marker="연속 테스트 완료", limit_min=55,
        env={"SEQS": MAX_LEN, "SOAK_MINUTES": "30"})

    run("3_eval_base", ["scripts/eval_pweak.py", "--base-model", BASE, "--base-only"], "→ ", 45)
    run("4_train_v1", ["scripts/train_qlora.py"], marker="완료. 다음:", limit_min=180, env={"OUT_DIR": str(V1)})
    run("5_eval_v1", ["scripts/eval_pweak.py", "--base-model", BASE, "--checkpoints-dir", V1], "→ ", 180)
    run("6_train_v2", ["scripts/train_qlora.py"], marker="완료. 다음:", limit_min=300, env={"OUT_DIR": str(V2), "EPOCHS": "2"})
    run("7_eval_v2", ["scripts/eval_pweak.py", "--base-model", BASE, "--checkpoints-dir", V2], "→ ", 300)

    stop.set()
    status("큐 전체 완료")


if __name__ == "__main__":
    main()
