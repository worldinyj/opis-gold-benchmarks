"""방안 B Colab 노트북 생성기: python colab/make_winB_notebook.py <출력.ipynb>

조각(창) 형식 학습 데이터(winB/train.jsonl)로 v2와 같은 레시피(1에폭)로 새로 학습 →
방안 A와 같은 valid 조각(deploy_check/valid_windows.jsonl)으로 채점 → A(v2 ckpt-92)와 비교.
"""
import json
import sys

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": s.strip("\n").splitlines(keepends=True)})


FIND = r'''
import glob, hashlib, json, os, shutil, subprocess, sys
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/qwen-qlora", "/content/drive/MyDrive/qwen-qlora",
              *glob.glob("/content/drive/.shortcut-targets-by-id/*/qwen-qlora"),
              *glob.glob("/content/drive/MyDrive/*/qwen-qlora"), *glob.glob("/content/drive/MyDrive/*/*/qwen-qlora")]
PROJ = next((p for p in CANDIDATES if os.path.isdir(f"{p}/runs") and os.path.isdir(f"{p}/winB")), None)
assert PROJ, f"qwen-qlora 폴더(winB 포함)를 찾지 못했습니다. 후보: {CANDIDATES}"
DC = f"{PROJ}/deploy_check"
RUN = f"{PROJ}/runs/qwen3-8b-ta-4096-winB-ep1"       # 체크포인트 20스텝마다 → 끊겨도 이어서 학습
ADAPTER = f"{RUN}/final_adapter"
ROWS = f"{DC}/windows_rows_winB.jsonl"
OUT = f"{DC}/windows_summary_winB.json"
A_SUM = f"{DC}/windows_summary_v2ck92.json"          # 방안 A 결과(비교용)
LOGS = f"{PROJ}/logs/winB"
os.makedirs(LOGS, exist_ok=True)
'''

md("""
# 방안 B: 조각(창) 형식 재학습 → valid 조각 채점

방안 A(재학습 없이 조각 판정)는 재현율 0.86을 회복했지만 오탐이 8 → 38건으로 늘었습니다(F1 0.657).
여기서는 학습 데이터도 운영과 같은 **조각 형식**으로 만들어 새로 학습합니다.

- 학습 데이터 `winB/train.jsonl` 1,133행: 취약 = 정답 근거가 든 조각(106개 × 2회), 비취약 = 예제당 조각 2개(그중 약 1/3은 같은 사건의 다른 속성 근거가 든 '어려운' 조각).
- 학습 레시피는 v2와 같음(LR 5e-5, 판정 가중 16, r 16, 길이 4096), **1에폭 142스텝 ≈ 4시간**.
- 채점: 방안 A와 같은 valid 조각 2,788개 ≈ 2.5시간.

**실행**: T4 GPU → 1 → 2 → 3(학습) → 4(채점) → 5(비교).
끊기면 1·2번 후 **끊긴 셀부터** 다시 실행하면 이어집니다(학습은 마지막 체크포인트부터, 채점은 남은 조각부터).
5번 셀은 GPU 없이 단독 실행 가능(채점 미완료면 중간 집계).
""")

code("# 1. Drive 연결 · 폴더 자동 탐색 · 입력 확인\nfrom google.colab import drive\ndrive.mount(\"/content/drive\")" + FIND + r'''
print("프로젝트 폴더:", PROJ)
TRAIN_SHA = "bcebabc2ee91899bec30bd1e4a634939a1ad3e7db22a43d5b2499d8fea23e760"
VALID_SHA = "487263f53d0c04269133e8add557eaa56e46bf4c1b554d9e2838c504fdef485d"
for p in (f"{PROJ}/winB/train.jsonl", f"{DC}/valid_windows.jsonl", f"{DC}/eval_windows_v2.py", A_SUM,
          f"{PROJ}/scripts/train_qlora.py", f"{PROJ}/scripts/common.py"):
    assert os.path.exists(p), f"없음: {p}"
assert hashlib.sha256(open(f"{PROJ}/winB/train.jsonl", "rb").read()).hexdigest() == TRAIN_SHA, "train.jsonl 해시 불일치"
assert hashlib.sha256(open(f"{DC}/valid_windows.jsonl", "rb").read()).hexdigest() == VALID_SHA, "valid_windows.jsonl 해시 불일치"
WORK = "/content/work"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(f"{PROJ}/scripts", f"{WORK}/scripts", ignore=shutil.ignore_patterns("desktop.ini"))
shutil.copy(f"{DC}/eval_windows_v2.py", f"{WORK}/scripts/eval_windows.py")
os.makedirs(f"{WORK}/data", exist_ok=True)
shutil.copy(f"{PROJ}/winB/train.jsonl", f"{WORK}/data/train.jsonl")
shutil.copy(f"{DC}/valid_windows.jsonl", f"{WORK}/valid_windows.jsonl")
def run(args, log, env):
    p = subprocess.Popen([sys.executable, *args], cwd=WORK, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in p.stdout:
        if "Loading weights" in line or "Fetching" in line: continue
        print(line, end="")
        with open(log, "a", encoding="utf-8") as f: f.write(line)   # 줄마다 닫아야 Drive에 바로 반영
    p.wait()
    return p.returncode

cks = sorted(d for d in os.listdir(RUN) if d.startswith("checkpoint-")) if os.path.isdir(RUN) else []
n_done = sum(1 for l in open(ROWS, encoding="utf-8") if l.strip()) if os.path.exists(ROWS) else 0
print(f"입력 OK | 학습: {'완료' if os.path.isdir(ADAPTER) else ('체크포인트 ' + ', '.join(cks) if cks else '처음부터')}"
      f" | 채점된 조각 {n_done}/2788 |",
      subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip())
''')

code(r'''
# 2. 라이브러리 설치 (학습·채점 때와 같은 버전). pip 의존성 경고(cudf/pyarrow)는 무시해도 됩니다.
!pip install -q transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
import torch; print("torch", torch.__version__, "| GPU", torch.cuda.get_device_name(0))
''')

code(r'''
# 3. 학습 (약 4시간, 142스텝, 20스텝마다 체크포인트). 끊기면 1·2번 후 이 셀 다시 → 마지막 체크포인트부터.
if os.path.isdir(ADAPTER):
    print("학습 완료(final_adapter 있음) → 4번 셀로")
else:
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa", DATA_DIR="data", OUT_DIR=RUN,
               BASE_MODEL="unsloth/Qwen3-8B-unsloth-bnb-4bit", MAX_LEN="4096", EPOCHS="1", SAVE_STEPS="20")
    rc = run(["scripts/train_qlora.py"], f"{LOGS}/train.log", env)
    assert rc == 0 and os.path.isdir(ADAPTER), f"학습이 끝나지 않았습니다(exit {rc}) — 로그 {LOGS}/train.log"
    print("학습 완료 →", ADAPTER)
''')

code(r'''
# 4. valid 조각 채점 (약 2.5시간). 끊기면 1·2번 후 이 셀 다시 → 남은 조각부터.
assert os.path.isdir(ADAPTER), "학습(3번 셀)이 아직 끝나지 않았습니다"
env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa")
rc = run(["scripts/eval_windows.py", "--adapter", ADAPTER, "--data", "valid_windows.jsonl",
          "--rows-out", ROWS, "--out", OUT], f"{LOGS}/eval_windows.log", env)
assert rc == 0 and os.path.exists(OUT), f"채점이 끝나지 않았습니다(exit {rc})"
''')

code("# 5. 비교: 방안 A(v2 ckpt-92, 재학습 없음) vs 방안 B(조각 형식 재학습). 단독 실행 가능(GPU 불필요).\nfrom google.colab import drive\ndrive.mount(\"/content/drive\")" + FIND + r'''
if os.path.exists(OUT):
    SUM = OUT
else:
    SUM = "/content/windows_summary_winB_partial.json"
    r = subprocess.run([sys.executable, f"{DC}/eval_windows_v2.py", "--data", f"{DC}/valid_windows.jsonl", "--rows-out", ROWS,
                        "--out", SUM, "--aggregate-only", "--partial"], cwd=f"{PROJ}/scripts",
                       env=dict(os.environ, PYTHONPATH=f"{PROJ}/scripts", PYTHONUTF8="1"),
                       capture_output=True, text=True, encoding="utf-8")
    print(r.stdout[-2000:], r.stderr[-1500:])
    assert os.path.exists(SUM), "중간 집계를 못 만들었습니다(채점된 예제가 아직 없음)"
    print("※ 중간 집계입니다.\n")
B = json.load(open(SUM, encoding="utf-8")); A = json.load(open(A_SUM, encoding="utf-8"))
ids = {e["example_id"] for e in B["examples"]}
def stats(S, rule="max", thr=0.5):
    ex = [e for e in S["examples"] if e["example_id"] in ids]
    pos = [e for e in ex if e["label"]]; neg = [e for e in ex if not e["label"]]
    tp = sum(e[rule] >= thr for e in pos); fp = sum(e[rule] >= thr for e in neg)
    p = tp / max(tp + fp, 1); r = tp / max(len(pos), 1)
    return tp, len(pos), fp, len(neg), round(p, 3), round(r, 3), round(2 * p * r / max(p + r, 1e-9), 3)
print(f"예제 {len(ids)}/183건 기준 · 임계 0.5\n{'방식':<22}{'재현':>8}{'오탐':>9}{'정밀도':>8}{'재현율':>8}{'F1':>7}")
for name, S in (("A: 재학습 없음", A), ("B: 조각 재학습", B)):
    for rule in ("max", "top2_mean"):
        tp, np_, fp, nn, p, r, f = stats(S, rule)
        print(f"{name + ' ' + rule:<22}{tp:>4}/{np_:<3}{fp:>5}/{nn:<3}{p:>8}{r:>8}{f:>7}")
print("\nB 지표(전체 규칙):")
for rule, m in B["metrics"].items():
    print(f"  {rule:<10} AUC {m['auc']}  F1 {m['micro_f1']} {m['f1_ci95']}  정밀도 {m['precision']}  재현율 {m['recall']}  최적F1 {m['sweep_best_f1']}({m['sweep_best_thr']:.3f})")
pos = [e for e in B["examples"] if e["label"]]; neg = [e for e in B["examples"] if not e["label"]]
print("\nB 놓친 취약:", [(e["example_id"], round(e["max"], 3)) for e in pos if e["max"] < 0.5])
print("B 오탐:", [(e["example_id"], round(e["max"], 2), e["n_over"]) for e in neg if e["max"] >= 0.5])
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
out = sys.argv[1] if len(sys.argv) > 1 else "winB_colab.ipynb"
json.dump(nb, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("→", out)
