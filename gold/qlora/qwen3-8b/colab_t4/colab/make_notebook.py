"""Colab 노트북 생성기: python make_nb.py <출력 경로>"""
import json
import sys

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": s.strip("\n").splitlines(keepends=True)})


md("""
# Qwen3 T-A QLoRA — Google Colab(무료 T4) 실행 노트북

로컬(RX 6600M)에서 못 하는 **전체 길이(max-len 4096, 절단 없음)** 학습·평가를 Colab에서 수행합니다.
스크립트는 로컬과 같은 `scripts/`를 그대로 씁니다(수정 없음, `ATTN=sdpa`만 지정).

**준비(한 번만)**: 로컬 `C:\\ft\\colab_bundle\\qwen-qlora` 폴더를 Google Drive에 올립니다(현재 위치: `내 드라이브/02_Dev/sLLM/qwen-qlora`). 다른 곳에 두면 1번 셀의 `DRIVE_PROJ`를 고치거나 비워 두세요(비우면 2번 셀이 검색).
→ `내 드라이브/qwen-qlora/scripts`, `내 드라이브/qwen-qlora/data` 가 보여야 합니다.

**매 세션**: 런타임 → 런타임 유형 변경 → **T4 GPU** 선택 후, 위에서부터 차례로 실행합니다.
- 1~3번 셀(설정·드라이브·설치)은 세션마다 다시 실행해야 합니다.
- 4번 이후 단계는 끝나면 Drive에 `.done` 표시가 남아 **다시 실행해도 건너뜁니다.**
- 학습은 Drive의 체크포인트에서 **자동 재개**합니다. 세션이 끊기면 처음부터 다시 실행하면 됩니다.
- 무료 Colab은 브라우저 탭을 닫거나 오래 방치하면 끊깁니다. 학습 중에는 탭을 열어 두세요.
- test 분할은 채점하지 않습니다(최종 1회 원칙).
""")

code(r'''
# 1. 설정 — 모델을 바꾸려면 BASE와 TAG만 고칩니다.
BASE = "unsloth/Qwen3-8B-unsloth-bnb-4bit"          # 4B: "unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit"
TAG = "qwen3-8b-ta-4096"                             # 4B: "qwen3-4b-ta-4096"
MAX_LEN = "4096"                                     # 자연 길이 최대 3,835 → 절단 없음

DRIVE_PROJ = "/content/drive/MyDrive/02_Dev/sLLM/qwen-qlora"   # 번들 위치. 없거나 비우면 내 드라이브에서 자동으로 찾습니다(느릴 수 있음)
WORK = "/content/qwen-qlora"                         # 실행용 로컬 사본(빠름, 세션 끝나면 사라짐)
''')

code(r'''
# 2. Drive 연결 + 번들 위치 찾기 + 스크립트·데이터를 로컬로 복사 + 데이터 무결성 확인
from google.colab import drive
drive.mount("/content/drive")

import hashlib, json, os, shutil, subprocess
MYDRIVE = "/content/drive/MyDrive"
NEED = ["scripts/train_qlora.py", "scripts/common.py", "scripts/eval_pweak.py",
        "data/train.jsonl", "data/valid.jsonl", "data/build_report.json"]

def is_bundle(d):
    return all(os.path.isfile(os.path.join(d, p)) for p in NEED)

def find_bundles(root, max_depth=4):
    """root 아래(최대 max_depth 단계)에서 scripts/와 data/를 함께 가진 폴더를 찾는다."""
    found, partial = [], []
    for cur, dirs, files in os.walk(root):
        depth = cur[len(root):].count(os.sep)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("runs", "logs")] if depth < max_depth else []
        if "train_qlora.py" in files and os.path.basename(cur) == "scripts":
            parent = os.path.dirname(cur)
            (found if is_bundle(parent) else partial).append(parent)
    return found, partial

if DRIVE_PROJ and not is_bundle(DRIVE_PROJ):
    print(f"{DRIVE_PROJ} 에 번들이 없어 내 드라이브를 검색합니다(폴더가 많으면 몇 분 걸릴 수 있음).")
    DRIVE_PROJ = ""
if not DRIVE_PROJ:
    found, partial = find_bundles(MYDRIVE)
    if len(found) == 1:
        DRIVE_PROJ = found[0]
    else:
        print("내 드라이브 최상위 목록:", sorted(os.listdir(MYDRIVE))[:50])
        for p in partial:
            missing = [n for n in NEED if not os.path.isfile(os.path.join(p, n))]
            print(f"  일부만 있는 폴더: {p} → 없는 파일 {missing} (업로드가 덜 끝났거나 data/가 빠짐)")
        if len(found) > 1:
            raise RuntimeError(f"번들이 여러 곳에 있습니다: {found}\n1번 셀의 DRIVE_PROJ에 쓸 경로를 지정하세요.")
        raise RuntimeError(
            "내 드라이브에서 번들(scripts/ + data/)을 찾지 못했습니다.\n"
            "  - 로컬 C:\\ft\\colab_bundle\\qwen-qlora 폴더를 '새로 만들기 → 폴더 업로드'로 내 드라이브에 올렸는지,\n"
            "  - 업로드가 끝났는지(Drive 웹 오른쪽 아래 진행 표시),\n"
            "  - '공유 문서함'이나 다른 Google 계정이 아닌지 확인하세요.")
print("번들 위치:", DRIVE_PROJ)
RUNS = f"{DRIVE_PROJ}/runs"                          # 체크포인트·어댑터(Drive에 보존)
LOGS = f"{DRIVE_PROJ}/logs/{TAG}"                    # 단계별 로그·완료 표시·채점 결과

os.chdir(os.path.dirname(WORK))                     # 셀을 다시 실행할 때 작업 폴더 안에 있으면 지울 수 없음
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(DRIVE_PROJ, WORK, ignore=shutil.ignore_patterns("runs", "logs", "*.ipynb"))
os.makedirs(RUNS, exist_ok=True); os.makedirs(LOGS, exist_ok=True)
os.chdir(WORK)

rep = json.load(open("data/build_report.json", encoding="utf-8"))
for name, want in rep["outputs_sha256"].items():
    got = hashlib.sha256(open(f"data/{name}", "rb").read()).hexdigest()
    assert got == want, f"{name} 해시 불일치(업로드 손상?)"
print("정답셋 커밋:", rep["gold"]["commit"], "| max_len:", rep["args"]["max_len"], "| 데이터 해시 OK")
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv"], capture_output=True, text=True).stdout)
''')

code(r'''
# 3. 라이브러리 설치(로컬 lock과 같은 버전) + 설치 목록 기록. torch는 Colab 기본을 씁니다.
!pip install -q transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2 tensorboard
!pip freeze > "{LOGS}/requirements-colab.lock"
import torch; print("torch", torch.__version__, "| cuda", torch.version.cuda, "| GPU", torch.cuda.get_device_name(0))
''')

code(r'''
# 실행 도우미: 로그를 Drive에 남기고, 완료 문구가 나오면 .done 표시. 이미 끝난 단계는 건너뜁니다.
import datetime, sys

ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa", BASE_MODEL=BASE, MAX_LEN=MAX_LEN)

def run(name, args, marker, env=None):
    done = f"{LOGS}/{name}.done"
    if os.path.exists(done):
        print(f"[{name}] 이미 완료, 건너뜀 (다시 하려면 {done} 삭제)"); return
    log = f"{LOGS}/{name}.log"
    print(f"[{name}] 시작 {datetime.datetime.now():%H:%M:%S} → 로그 {log}")
    seen = False
    with open(log, "a", encoding="utf-8") as f:
        p = subprocess.Popen([sys.executable, *map(str, args)], cwd=WORK, env={**ENV, **(env or {})},
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            print(line, end=""); f.write(line); f.flush()
            seen = seen or (marker in line)
        p.wait()
    if p.returncode != 0 or not seen:
        raise RuntimeError(f"[{name}] 실패(exit={p.returncode}, 완료 문구 {'있음' if seen else '없음'}). 로그: {log}")
    open(done, "w").write(datetime.datetime.now().isoformat())
    print(f"[{name}] 완료 {datetime.datetime.now():%H:%M:%S}")

def head(src, dst, n):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, encoding="utf-8") as a, open(dst, "w", encoding="utf-8") as b:
        for i, line in enumerate(a):
            if i >= n: break
            b.write(line)
''')

md("## 4. 환경 점검 · 메모리 벤치(seq 4096) · 스모크")

code(r'''
run("0_verify_env", ["scripts/verify_env.py"], marker="G1b PASS")
# seq 4096에서 메모리·tok/s를 한 번 잽니다(학습 시간 추정용, 약 수 분).
run("1_bench_4096", ["scripts/bench_qlora.py"], marker="allocated peak", env={"SEQS": MAX_LEN})
''')

code(r'''
# 작은 입력으로 학습→저장→채점 경로를 통과시킵니다(로컬 1a·1b와 같음).
head("data/train.jsonl", "data/smoke/train.jsonl", 8)
head("data/valid.jsonl", "data/smoke/valid.jsonl", 6)
SMOKE = f"{RUNS}/{TAG}-smoke"
run("2a_smoke_train", ["scripts/train_qlora.py"], marker="완료. 다음:",
    env={"DATA_DIR": "data/smoke", "OUT_DIR": SMOKE, "GRAD_ACCUM": "4", "SAVE_STEPS": "1"})
run("2b_smoke_eval", ["scripts/eval_pweak.py", "--base-model", BASE, "--adapter", f"{SMOKE}/final_adapter",
                      "--data", "data/smoke/valid.jsonl", "--out", f"{LOGS}/eval_smoke.json"], marker="→ ")
''')

md("## 5. 기준선 (기본 모델, valid, 전체 길이)\n로컬 기준선(AUC 0.9709)은 2048로 자른 입력이라 이 값과 직접 비교하지 않습니다.")

code(r'''
run("3_eval_base", ["scripts/eval_pweak.py", "--base-model", BASE, "--base-only",
                    "--out", f"{LOGS}/eval_base.json"], marker="→ ")
''')

md("## 6. v1: 1에폭 학습 → 체크포인트별 채점\n세션이 끊기면 1~3번 셀과 도우미 셀을 다시 실행한 뒤 이 셀을 실행하세요. 체크포인트에서 재개합니다.")

code(r'''
V1 = f"{RUNS}/{TAG}-v1"
run("4_train_v1", ["scripts/train_qlora.py"], marker="완료. 다음:", env={"OUT_DIR": V1})
run("5_eval_v1", ["scripts/eval_pweak.py", "--base-model", BASE, "--checkpoints-dir", V1,
                  "--out", f"{LOGS}/eval_v1.json"], marker="→ ")
''')

md("## 7. v2: 2에폭 학습 → 채점\n92스텝을 20스텝마다 저장합니다(체크포인트 5개, 채점 약 1시간). 학습 약 2시간 40분 예상. 무료 Colab 사용 한도로 끊기면 같은 셀을 다시 실행하면 이어집니다.")

code(r'''
V2 = f"{RUNS}/{TAG}-v2-ep2"
run("6_train_v2", ["scripts/train_qlora.py"], marker="완료. 다음:", env={"OUT_DIR": V2, "EPOCHS": "2", "SAVE_STEPS": "20"})
run("7_eval_v2", ["scripts/eval_pweak.py", "--base-model", BASE, "--checkpoints-dir", V2,
                  "--out", f"{LOGS}/eval_v2.json"], marker="→ ")
''')

md("## 7b·9·10. 추가 채점(12-15 실행 기록)\n끊긴 v2 채점의 나머지, test 최종 1회 채점(v2 ckpt-92 확정), 기본 모델 test 비교. 모두 `.done`이 있어 다시 실행해도 건너뜁니다.")

code(r'''
V2 = f"{RUNS}/{TAG}-v2-ep2"
for ck in ["checkpoint-80", "checkpoint-92"]:
    run(f"7b_eval_v2_{ck}", ["scripts/eval_pweak.py", "--base-model", BASE, "--adapter", f"{V2}/{ck}",
                             "--out", f"{LOGS}/eval_v2_{ck}.json"], marker="→ ")
run("9_final_test", ["scripts/eval_pweak.py", "--base-model", BASE, "--adapter", f"{V2}/checkpoint-92",
                     "--data", "data/test.jsonl", "--final", "--threshold", "0.5",
                     "--out", f"{LOGS}/eval_final_test.json"], marker="→ ")
run("10_base_test", ["scripts/eval_pweak.py", "--base-model", BASE, "--base-only",
                     "--data", "data/test.jsonl", "--final", "--threshold", "0.5",
                     "--out", f"{LOGS}/eval_base_test.json"], marker="→ ")
''')

md("""
## 11. 최종판: train+valid 전체로 재학습
v2와 같은 레시피(2에폭, 마지막 체크포인트 사용)를 검증 fold까지 포함한 `data_full/`로 다시 학습합니다. PI 취약 사례 3 → 7건.
- **준비**: 로컬 `C:\\ft\\colab_bundle\\qwen-qlora\\data_full` 폴더를 Drive의 번들 폴더(`scripts/`, `data/`가 있는 곳)에 올린 뒤 1~3번 셀과 도우미 셀을 다시 실행합니다.
- 528행, 132스텝, 약 4시간 15분. 20스텝마다 저장하므로 끊기면 이 셀을 다시 실행하면 이어집니다.
- 학습 후 valid 채점은 **점검용**입니다(valid가 학습에 들어가 점수가 낙관적). test는 다시 채점하지 않습니다.
""")

code(r'''
import hashlib, json
rep_full = json.load(open("data_full/build_report.json", encoding="utf-8"))
for name, want in rep_full["outputs_sha256"].items():
    assert hashlib.sha256(open(f"data_full/{name}", "rb").read()).hexdigest() == want, f"data_full/{name} 해시 불일치(업로드 손상?)"
assert rep_full["args"]["train_on_valid"] == "True", "data_full이 --train-on-valid 빌드가 아닙니다"
print("data_full 해시 OK | 학습", rep_full["splits"]["train.jsonl"]["n"], "행 | 정답셋 커밋", rep_full["gold"]["commit"][:8])

VF = f"{RUNS}/{TAG}-full-ep2"
run("11_train_full", ["scripts/train_qlora.py"], marker="완료. 다음:",
    env={"OUT_DIR": VF, "EPOCHS": "2", "SAVE_STEPS": "20", "DATA_DIR": "data_full"})
run("12_check_full", ["scripts/eval_pweak.py", "--base-model", BASE, "--adapter", f"{VF}/final_adapter",
                      "--out", f"{LOGS}/eval_full_check_valid.json"], marker="→ ")
''')

md("""
## 8. 결과 회수
- Drive의 `qwen-qlora/logs/<TAG>/`(로그·채점 JSON·`requirements-colab.lock`)와 `qwen-qlora/runs/`(어댑터)를 로컬로 내려받습니다.
- Drive 무료 용량은 15GB입니다. 8B 체크포인트는 개당 수백 MB이므로 고른 체크포인트 외에는 정리하세요.
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("written", sys.argv[1], len(cells), "cells")
