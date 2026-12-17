"""0단계(운영 조건 성능) Colab 노트북 생성기: python colab/make_deploy_check_notebook.py <출력.ipynb>

v2 checkpoint-92를 'BM25만으로 발췌한 valid'(valid_bm25only.jsonl)로 채점하고, 원래 valid 결과와 비교한다.
"""
import json
import sys

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": s.strip("\n").splitlines(keepends=True)})


md("""
# 0단계: 운영 조건(BM25만 발췌) 성능 측정 — v2 checkpoint-92 × valid

학습·평가 데이터는 **취약 예제에만 정답 근거 문단을 발췌 맨 앞에 넣었습니다.** 실제 보고서를 올리면 근거를 모르므로 BM25만으로 발췌합니다.
이 노트북은 valid 183건을 **BM25만으로 다시 발췌한 파일**로 v2 ckpt-92를 채점해, 원래 valid 결과(F1 0.895, AUC 0.986)와 비교합니다.
v2는 valid를 학습에 쓰지 않았으므로 깨끗한 측정입니다. test는 쓰지 않습니다.

**실행**: 런타임 → 런타임 유형 변경 → **T4 GPU** → 위에서부터 차례로 실행. 약 20분(설치 3분 + 모델 적재 2분 + 채점 약 13분).
결과는 Drive `deploy_check/`에 저장되며, 이미 결과가 있으면 채점을 건너뜁니다.
""")

code(r'''
# 1. Drive 연결 · 경로 · 입력 확인
from google.colab import drive
drive.mount("/content/drive")
import hashlib, json, os, shutil, subprocess, sys

PROJ = "/content/drive/MyDrive/02_Dev/sLLM/qwen-qlora"      # 다른 계정이면 같은 경로에 공유 폴더 바로가기
CK = f"{PROJ}/runs/qwen3-8b-ta-4096-v2-ep2/checkpoint-92"
DATA = f"{PROJ}/deploy_check/valid_bm25only.jsonl"
DATA_SHA = "fd4059dfcfcb16017788b6b773f1f18f0af9664159a48f288bddc8ce3d61b807"
ORIG = f"{PROJ}/logs/qwen3-8b-ta-4096/eval_v2_checkpoint-92.json"   # 원래 valid 채점(비교 기준)
OUT = f"{PROJ}/deploy_check/eval_v2ck92_valid_bm25only.json"
LOG = f"{PROJ}/deploy_check/eval_v2ck92_valid_bm25only.log"
WORK = "/content/work"

for p in (CK + "/adapter_model.safetensors", DATA, ORIG, f"{PROJ}/scripts/eval_pweak.py"):
    assert os.path.exists(p), f"없음: {p}"
assert hashlib.sha256(open(DATA, "rb").read()).hexdigest() == DATA_SHA, "valid_bm25only.jsonl 해시 불일치(업로드가 덜 끝났거나 손상)"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(f"{PROJ}/scripts", f"{WORK}/scripts", ignore=shutil.ignore_patterns("desktop.ini"))
shutil.copy(DATA, f"{WORK}/valid_bm25only.jsonl")
print("입력 OK |", subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                  capture_output=True, text=True).stdout.strip())
''')

code(r'''
# 2. 라이브러리 설치 (학습·채점 때와 같은 버전)
!pip install -q transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
import torch; print("torch", torch.__version__, "| GPU", torch.cuda.get_device_name(0))
''')

code(r'''
# 3. 채점 (약 13분). 결과가 이미 있으면 건너뜀 — 다시 하려면 OUT 파일을 지우세요.
if os.path.exists(OUT):
    print("이미 결과가 있어 건너뜁니다:", OUT)
else:
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa")
    cmd = [sys.executable, "scripts/eval_pweak.py", "--adapter", CK, "--data", "valid_bm25only.jsonl", "--out", "result.json"]
    with open(LOG, "w", encoding="utf-8") as f:
        p = subprocess.Popen(cmd, cwd=f"{WORK}/scripts/..", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            if "Loading weights" in line: continue
            print(line, end=""); f.write(line); f.flush()
        p.wait()
    assert p.returncode == 0, f"채점 실패(exit {p.returncode}) — 로그: {LOG}"
    shutil.copy(f"{WORK}/result.json", OUT)
    print("저장:", OUT)
''')

code(r'''
# 4. 원래 valid(정답 근거 선배치)와 비교
import re
new = json.load(open(OUT, encoding="utf-8"))["results"]["checkpoint-92"]
old = json.load(open(ORIG, encoding="utf-8"))["results"]["checkpoint-92"]
keys = ["auc", "micro_f1", "f1_ci95", "precision", "recall", "predicted_positive", "sweep_best_f1", "sweep_best_thr", "mean_decision_mass"]
print(f"{'지표':<20}{'원래 valid':>22}{'BM25만(운영)':>22}")
for k in keys:
    print(f"{k:<20}{str(old['metrics'].get(k)):>22}{str(new['metrics'].get(k)):>22}")

# 취약 예제: 정답 근거 문단이 BM25 발췌에 들어 있는지에 따라 나눠 보기
ex = {e["example_id"]: e for e in map(json.loads, open(DATA, encoding="utf-8"))}
o = {r["example_id"]: r for r in old["rows"]}
groups = {"근거 전부 포함": [], "일부 포함": [], "포함 안 됨": []}
for r in new["rows"]:
    if not r["label"]:
        continue
    e = ex[r["example_id"]]
    ids = set(re.findall(r"^\[([A-Z]+-\d+-p\d+-\d+)\]", e["messages"][1]["content"], flags=re.M))
    ev = [x["span_id"] for x in json.loads(e["messages"][2]["content"])["evidence"]]
    k = "근거 전부 포함" if ev and all(i in ids for i in ev) else "일부 포함" if any(i in ids for i in ev) else "포함 안 됨"
    groups[k].append((r["example_id"], o[r["example_id"]]["p_weak"], r["p_weak"]))
print("\n취약 예제 50건 — 발췌에 정답 근거가 들어간 정도별 재현율(@0.5)")
for k, v in groups.items():
    if v:
        print(f"  {k:<10} {len(v):>3}건 | 원래 {sum(a >= 0.5 for _, a, _ in v)}/{len(v)} → 운영 {sum(b >= 0.5 for _, _, b in v)}/{len(v)}")
neg_same = sum(1 for r in new["rows"] if not r["label"] and (r["p_weak"] >= 0.5) == (o[r["example_id"]]["p_weak"] >= 0.5))
print(f"비취약 133건: 판정이 원래와 같은 건 {neg_same}건 (발췌가 같으므로 거의 전부 같아야 정상)")
print("\n놓친 취약 예제(운영 p_weak < 0.5):")
for k, v in groups.items():
    for i, a, b in v:
        if b < 0.5:
            print(f"  [{k}] {i}: 원래 {a:.3f} → 운영 {b:.3f}")
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
out = sys.argv[1] if len(sys.argv) > 1 else "deploy_check_colab.ipynb"
json.dump(nb, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("→", out)
