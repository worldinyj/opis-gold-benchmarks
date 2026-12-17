"""방안 A Colab 노트북 생성기: python colab/make_windows_notebook.py <출력.ipynb>

재학습 없이, v2 checkpoint-92로 valid 보고서 '전체'를 겹치는 조각(창)마다 판정 → 예제별 최댓값.
BM25만 발췌(0단계, F1 0.651)보다 재현율이 회복되는지, 오탐이 얼마나 느는지 본다.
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
# 방안 A: 보고서 전체 조각(창) 판정 — v2 checkpoint-92 × valid (재학습 없음)

0단계에서 BM25만으로 발췌하면 정답 근거가 발췌에서 빠져 재현율이 0.94 → 0.56으로 떨어졌습니다.
여기서는 보고서 전체를 겹치는 조각(실제 토큰 3,000 이하, 앞 조각 끝 문단 2개 겹침)으로 나눠 **조각마다 판정하고 예제별 최댓값**을 씁니다.
valid 183건 → 조각 2,788개, **약 3시간**(조각당 약 4초).

**실행**: T4 GPU 런타임 → 위에서부터 차례로. 세션이 끊기면 **1·2번 셀 후 3번 셀을 다시 실행하면 이어서** 채점합니다(조각 결과를 20개마다 Drive에 저장).
**4번 셀은 따로 실행 가능**: 런타임이 끊긴 뒤에도 4번 셀만 실행하면(GPU 불필요) 그때까지의 중간 집계를 보여 줍니다.
계정마다 공유 폴더 위치가 달라도 1번 셀이 자동으로 찾습니다.
""")

code(r'''
# 1. Drive 연결 · 프로젝트 폴더 자동 탐색 · 입력 확인
from google.colab import drive
drive.mount("/content/drive")
import glob, hashlib, json, os, shutil, subprocess, sys
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/qwen-qlora", "/content/drive/MyDrive/qwen-qlora",
              *glob.glob("/content/drive/.shortcut-targets-by-id/*/qwen-qlora"),
              *glob.glob("/content/drive/MyDrive/*/qwen-qlora"), *glob.glob("/content/drive/MyDrive/*/*/qwen-qlora")]
PROJ = next((p for p in CANDIDATES if os.path.isdir(f"{p}/runs") and os.path.isdir(f"{p}/deploy_check")), None)
assert PROJ, f"qwen-qlora 폴더를 찾지 못했습니다. 후보: {CANDIDATES}"
DC = f"{PROJ}/deploy_check"
SCRIPT = f"{DC}/eval_windows_v2.py"
ROWS = f"{DC}/windows_rows_v2ck92.jsonl"          # 조각별 결과(20개마다 닫으며 추가 → 끊겨도 Drive에 남음)
OUT = f"{DC}/windows_summary_v2ck92.json"
LOG = f"{DC}/windows_v2ck92.log"
BM25 = f"{DC}/eval_v2ck92_valid_bm25only.json"     # 0단계 결과(비교용)
print("프로젝트 폴더:", PROJ)
CK = f"{PROJ}/runs/qwen3-8b-ta-4096-v2-ep2/checkpoint-92"
DATA = f"{DC}/valid_windows.jsonl"
DATA_SHA = "487263f53d0c04269133e8add557eaa56e46bf4c1b554d9e2838c504fdef485d"
WORK = "/content/work"

for p in (CK + "/adapter_model.safetensors", DATA, BM25, SCRIPT, f"{PROJ}/scripts/common.py"):
    assert os.path.exists(p), f"없음: {p}"
assert hashlib.sha256(open(DATA, "rb").read()).hexdigest() == DATA_SHA, "valid_windows.jsonl 해시 불일치(업로드가 덜 끝났거나 손상)"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(f"{PROJ}/scripts", f"{WORK}/scripts", ignore=shutil.ignore_patterns("desktop.ini"))
shutil.copy(SCRIPT, f"{WORK}/scripts/eval_windows.py")
shutil.copy(DATA, f"{WORK}/valid_windows.jsonl")
n_done = sum(1 for l in open(ROWS, encoding="utf-8") if l.strip()) if os.path.exists(ROWS) else 0
print(f"입력 OK | 이미 채점된 조각 {n_done}/2788 |",
      subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip())
''')

code(r'''
# 2. 라이브러리 설치 (학습·채점 때와 같은 버전). pip 의존성 경고(cudf/pyarrow)는 무시해도 됩니다.
!pip install -q transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
import torch; print("torch", torch.__version__, "| GPU", torch.cuda.get_device_name(0))
''')

code(r'''
# 3. 조각 채점 (약 3시간). 끊기면 1·2번 후 이 셀을 다시 실행 → 이어서 채점.
env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa")
cmd = [sys.executable, "scripts/eval_windows.py", "--adapter", CK, "--data", "valid_windows.jsonl",
       "--rows-out", ROWS, "--out", OUT]
p = subprocess.Popen(cmd, cwd=WORK, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in p.stdout:
    if "Loading weights" in line or "Fetching" in line: continue
    print(line, end="")
    with open(LOG, "a", encoding="utf-8") as f: f.write(line)   # 줄마다 닫아야 Drive에 바로 반영
p.wait()
assert p.returncode == 0 and os.path.exists(OUT), f"채점이 끝나지 않았습니다(exit {p.returncode}) — 로그: {LOG}"
''')

code(r'''
# 4. 비교: 원래(근거 선배치) · BM25만(0단계) · 조각 최댓값(방안 A)
#    런타임이 끊긴 뒤에도 이 셀만 실행하면 됩니다(GPU·라이브러리 설치 불필요).
#    채점이 다 끝나지 않았으면 조각이 모두 채점된 예제만으로 '중간 집계'를 보여 줍니다.
from google.colab import drive
drive.mount("/content/drive")
import glob, json, os, subprocess, sys
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/qwen-qlora", "/content/drive/MyDrive/qwen-qlora",
              *glob.glob("/content/drive/.shortcut-targets-by-id/*/qwen-qlora"),
              *glob.glob("/content/drive/MyDrive/*/qwen-qlora"), *glob.glob("/content/drive/MyDrive/*/*/qwen-qlora")]
PROJ = next((p for p in CANDIDATES if os.path.isdir(f"{p}/runs") and os.path.isdir(f"{p}/deploy_check")), None)
assert PROJ, f"qwen-qlora 폴더를 찾지 못했습니다. 후보: {CANDIDATES}"
DC = f"{PROJ}/deploy_check"
SCRIPT = f"{DC}/eval_windows_v2.py"
ROWS = f"{DC}/windows_rows_v2ck92.jsonl"          # 조각별 결과(20개마다 닫으며 추가 → 끊겨도 Drive에 남음)
OUT = f"{DC}/windows_summary_v2ck92.json"
LOG = f"{DC}/windows_v2ck92.log"
BM25 = f"{DC}/eval_v2ck92_valid_bm25only.json"     # 0단계 결과(비교용)
if os.path.exists(OUT):
    SUM = OUT
else:
    SUM = "/content/windows_summary_partial.json"
    r = subprocess.run([sys.executable, SCRIPT, "--data", f"{DC}/valid_windows.jsonl", "--rows-out", ROWS, "--out", SUM,
                        "--aggregate-only", "--partial"], cwd=f"{PROJ}/scripts", env=dict(os.environ, PYTHONPATH=f"{PROJ}/scripts", PYTHONUTF8="1"),
                       capture_output=True, text=True, encoding="utf-8")
    print(r.stdout[-3000:], r.stderr[-2000:])
    assert os.path.exists(SUM), "중간 집계를 못 만들었습니다(아직 다 채점된 예제가 없을 수 있음)"
    print("※ 중간 집계입니다 — 3번 셀을 다시 실행해 마저 채점하면 최종 결과가 나옵니다.\n")
S = json.load(open(SUM, encoding="utf-8"))
B = json.load(open(BM25, encoding="utf-8"))["results"]["checkpoint-92"]
print("원래 valid(근거 선배치): AUC 0.986, F1 0.895, 정밀도 0.85, 재현율 0.94, 취약 판정 55\n")
print(f"{'방식':<16}{'AUC':>7}{'F1':>7}{'CI95':>17}{'정밀도':>7}{'재현율':>7}{'pred+':>6}  최적F1(임계)")
rowsfmt = [("BM25만(0단계)", B["metrics"])] + [(f"조각 {k}", m) for k, m in S["metrics"].items()]
for name, m in rowsfmt:
    print(f"{name:<16}{m['auc']:>7}{m['micro_f1']:>7}{str(m['f1_ci95']):>17}{m['precision']:>7}{m['recall']:>7}{m['predicted_positive']:>6}  {m['sweep_best_f1']} ({m['sweep_best_thr']:.3f})")

ex = S["examples"]
pos = [e for e in ex if e["label"]]; neg = [e for e in ex if not e["label"]]
print(f"\n취약 {len(pos)}건: 조각 최댓값 ≥0.5 → {sum(e['max'] >= 0.5 for e in pos)}건 | 근거가 든 조각의 최댓값 ≥0.5 → {sum((e['ev_max'] or 0) >= 0.5 for e in pos)}건")
print(f"비취약 {len(neg)}건: 조각 최댓값 ≥0.5(오탐) → {sum(e['max'] >= 0.5 for e in neg)}건 (BM25만: {sum(1 for r in B['rows'] if not r['label'] and r['p_weak'] >= 0.5)}건)")
print("\n놓친 취약(조각 최댓값 < 0.5):")
for e in sorted(pos, key=lambda e: e["max"]):
    if e["max"] < 0.5: print(f"  {e['example_id']}: 최댓값 {e['max']:.3f}, 근거 조각 {e['ev_max'] if e['ev_max'] is None else round(e['ev_max'], 3)}")
print("\n사건별 오탐(조각 최댓값 ≥0.5인 비취약):")
by = {}
for e in neg:
    if e["max"] >= 0.5: by.setdefault(e["case_id"], []).append(f"{e['attribute']}({e['max']:.2f}, 조각{e['n_over']}개)")
for c, v in sorted(by.items()): print(f"  {c}: {', '.join(v)}")
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
out = sys.argv[1] if len(sys.argv) > 1 else "windows_colab_v2.ipynb"
json.dump(nb, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("→", out)
