"""EXAONE-3.5-7.8B를 Gemma 학습 조건으로 학습하는 Colab 노트북 생성기: python colab/make_notebook.py <출력.ipynb>

2단계(Qwen·EXAONE을 Gemma 조건으로 재학습)의 EXAONE 편. 실행 도우미(.done 표시, 로그 Drive 저장)·상태 점검·결과 zip은
EXAONE 노트북 v2와 같은 방식이고, 학습·점수 스크립트는 Gemma Colab 실행 코드(gemma4-e4b/colab_t4)를 모델 프로필로 일반화한 것이다.
"""
import json
import sys

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})


md(r"""
# EXAONE-3.5-7.8B QLoRA — Gemma 학습 조건(BM25 발췌) — Google Colab(무료 T4)

Gemma 4 E4B를 학습한 조건 그대로 **EXAONE-3.5-7.8B**를 학습해 같은 valid로 비교합니다(**2단계의 마지막, EXAONE 편**).

| 항목 | Gemma·Qwen과 같게 맞춘 값 |
|---|---|
| 데이터 | gold_bench `single_s2048_sample_v2_inf` fold_0: 실제 사용처럼 **BM25로 고른 발췌**, train 269 · valid 196(취약 62) |
| 레시피 | LoRA r16/α32·dropout 0·7개 projection, LR 2e-5(warmup 5% → cosine), **2에폭 544 iters(갱신 68회)**, 유효 배치 8, AdamW wd 0.01, 판정 토큰 balanced 손실(가중 2), seed 0, fp16 |
| 채점 | 최종 어댑터, 판정 토큰 로짓 fp32, p_weak ≥ 0.5 |
| 비교 기준(valid 196) | Gemma QAT s0 AUC 0.861 · F1 0.667 / Qwen s0 AUC 0.731 · F1 0.543 |

모델 때문에 다른 점
- 기반 모델: EXAONE T-A 실험과 같은 원본·리비전(553ea250)의 **4bit 사본**. 예전에 Drive `exaone-qlora/models/`에 만든 것을 찾아 씁니다.
- 패키지: **transformers 5.1.0** (Qwen·Gemma 노트북은 5.26.0). 그래서 다른 노트북과 런타임을 같이 쓰면 안 됩니다.
- 판정 토큰 위치: 정답 시작 + 6(Gemma·Qwen은 + 4). 프롬프트와 정답을 따로 토큰화해 잇습니다.
- 최대 길이 2048은 Gemma와 같습니다(EXAONE 토큰으로 최대 1,816).

**준비(한 번만)**: 로컬 번들 폴더 `exaone-gemmacond-qlora`를 Drive `내 드라이브/02_Dev/sLLM/`에 폴더째 올립니다. 기존 `exaone-qlora` 폴더는 **지우거나 옮기지 마세요**.
런타임 → 런타임 유형 변경 → **T4 GPU**. 위에서부터 차례로 실행합니다.

**끊겼을 때**: 런타임 다시 연결 → **1·2·3·4번 셀** → 끊긴 단계 셀을 다시 실행합니다. 학습은 Drive의 마지막 체크포인트(24 iters마다)에서 이어갑니다. 끝난 단계는 `.done` 표시로 건너뜁니다.

| 단계 | 셀 | 예상 시간(T4, 추정) |
|---|---|---|
| 환경 점검·설치·도우미 | 1–3 | 3분 |
| 4bit 사본 가져오기(세션마다) | 4 | 사본이 있으면 몇 분, 없으면 10분 이상(31GB 다운로드) |
| G1 스모크(8 iters + 검증손실 1회) | 5 | 10~15분 |
| 기준선(기본 모델) valid 196 | 6 | 약 15분 |
| G2 학습 fold_0 seed 0 (544 iters) | 7 | 약 1.5~2시간(Qwen 실측 112분) |
| G3 채점 + Gemma·Qwen과 비교 | 8 | 약 15분 |
| 결과 회수(zip) | 9 | 1분 |

시간은 추정입니다. 실제 값은 진행현황 문서에 기록합니다.
""")

md("## 1. Drive 연결 · 폴더 찾기 · GPU 확인")
code(r'''
import os, subprocess, json, time, glob
from google.colab import drive
drive.mount("/content/drive")

PROFILE = "exaone3.5-7.8b"
FOLD, SEED = "fold_0", 0
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/exaone-gemmacond-qlora",
              "/content/drive/MyDrive/exaone-gemmacond-qlora"]      # 공유받은 계정의 바로가기
NEED = ["scripts/gc_lib.py", "scripts/train_gc.py", "scripts/score_gc.py", "scripts/summarize_gc.py", "scripts/prequantize.py",
        "refs/gemma4-e4b_qat_colab_s0-fold_0.jsonl", "refs/qwen3-8b_gemmacond_colab_s0-fold_0.jsonl", "data/single_s2048_sample_v2_inf/fold_0/train.jsonl"]
ROOT = next((c for c in CANDIDATES if all(os.path.exists(f"{c}/{n}") for n in NEED)), None)
if ROOT is None:
    hits = [os.path.dirname(os.path.dirname(p)) for p in glob.glob("/content/drive/MyDrive/**/scripts/prequantize.py", recursive=True)]
    hits = [h for h in hits if all(os.path.exists(f"{h}/{n}") for n in NEED)]
    ROOT = hits[0] if len(hits) == 1 else None
assert ROOT, f"번들 폴더를 찾지 못했습니다. 후보: {CANDIDATES}"
LOGS = f"{ROOT}/logs"; os.makedirs(LOGS, exist_ok=True)
import hashlib
man = json.load(open(f"{ROOT}/bundle_manifest.json", encoding="utf-8"))
bad = [p for p, h in man["files"].items() if not p.endswith(".ipynb")
       and (not os.path.exists(f"{ROOT}/{p}") or hashlib.sha256(open(f"{ROOT}/{p}", "rb").read()).hexdigest() != h)]
assert not bad, f"업로드가 덜 됐거나 다른 판인 파일: {bad}"
print(f"파일 {len(man['files'])-1}개 해시 OK | 코드 {man['code_commit'][:8]}")
print("작업 폴더:", ROOT)

smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True)
assert smi.returncode == 0, "GPU가 없습니다. 런타임 → 런타임 유형 변경 → T4 GPU"
print("GPU:", smi.stdout.strip())
''')

md("## 2. 패키지 설치 (EXAONE T-A 실험과 같은 버전) — 이 셀을 HF 관련 import보다 먼저 실행\nEXAONE 원격 코드가 transformers 5.1.0 API에 맞춰져 있어 **5.1.0으로 고정**합니다. `kernels` 패키지가 있으면 5.1.0 import가 깨져 지웁니다.")
code(r'''
!pip uninstall -y -q kernels
!pip install -q transformers==5.1.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
!pip freeze > "{LOGS}/requirements-colab.lock"
import importlib.metadata as md
assert md.version("transformers") == "5.1.0", "런타임 → 세션 다시 시작 후 1번 셀부터 다시 실행하세요"
print({p: md.version(p) for p in ["torch", "transformers", "peft", "bitsandbytes", "accelerate"]})
''')

md("""## 3. 실행 도우미 · 상태 점검
`run(이름, 인자)`는 출력을 화면과 `logs/<이름>.log`에 함께 남기고, 성공하면 `logs/<이름>.done`을 만듭니다. `.done`이 있으면 건너뜁니다.
다시 하고 싶으면 `.done`을 지우는 대신 이름을 바꿔 실행하세요(이전 기록 보존).""")
code(r'''
ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", GC_PROFILE=PROFILE, HF_HOME="/content/hf_home")
QLOCAL = "/content/models/exaone35-7.8b-bnb-nf4"      # 4번 셀이 준비하는 4bit 사본(세션마다 로컬로 복사)
MODEL = ["--model", QLOCAL]

def run(name, args, marker=None):
    done = f"{LOGS}/{name}.done"
    if os.path.exists(done):
        print(f"[건너뜀] {name} — 이미 끝남 ({open(done).read().strip()})"); return
    t0 = time.time(); tail = []
    with open(f"{LOGS}/{name}.log", "a", encoding="utf-8") as lf:
        lf.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(args)}\n")
        p = subprocess.Popen(["python", *args], cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            print(line, end=""); lf.write(line); lf.flush(); tail = (tail + [line])[-50:]
        rc = p.wait()
    mins = (time.time() - t0) / 60
    if rc != 0 or (marker and not any(marker in l for l in tail)):
        raise RuntimeError(f"{name} 실패(rc={rc}, {mins:.1f}분). logs/{name}.log 끝부분을 확인하세요.")
    open(done, "w").write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {mins:.1f}분\n")
    print(f"[완료] {name} {mins:.1f}분")

def status():
    print("완료 단계:", sorted(os.path.basename(p)[:-5] for p in glob.glob(f"{LOGS}/*.done")))
    for d in sorted(glob.glob(f"{ROOT}/adapters/*")):
        cks = sorted(os.path.basename(c) for c in glob.glob(f"{d}/ckpt_*") if not c.endswith(".tmp"))
        print(os.path.basename(d), "| 체크포인트", cks[-3:], "| DONE" if os.path.exists(f"{d}/DONE") else "")
    print("점수 파일:", sorted(os.path.basename(p) for p in glob.glob(f"{ROOT}/preds/*.jsonl")))
status()
''')

md("""## 4. 4bit 사본 준비 (세션마다 실행)
- 예전 EXAONE 실험의 사본(`exaone-qlora/models/exaone35-7.8b-bnb-nf4`, 약 4.9GB)을 찾아 원본·리비전·파일 크기를 확인하고 로컬 디스크로 복사합니다. 기존 폴더는 읽기만 합니다.
- 사본이 없으면 허브 원본을 받아 새로 만들고 이 폴더의 `models/`에 저장합니다(Drive 여유 5GB 필요).
- `PREQUANT OK`가 나와야 합니다. 런타임이 바뀌면 로컬 사본이 사라지므로 **다시 연결할 때마다 실행**합니다.""")
code(r'''
NAME = "exaone35-7.8b-bnb-nf4"
BASE_DIR = os.path.dirname(ROOT)
FIND = [f"{BASE_DIR}/exaone-qlora/models/{NAME}", f"/content/drive/MyDrive/02_Dev/sLLM/exaone-qlora/models/{NAME}",
        f"/content/drive/MyDrive/exaone-qlora/models/{NAME}"]
r = subprocess.Popen(["python", "scripts/prequantize.py", "--local", QLOCAL, "--drive", f"{ROOT}/models/{NAME}", "--find", *dict.fromkeys(FIND)],
                     cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
out = []
for line in r.stdout:
    print(line, end=""); out.append(line)
assert r.wait() == 0 and any("PREQUANT OK" in l for l in out), "4bit 사본 준비 실패. 위 출력을 알려 주세요."
''')

md("""## 5. G1: 스모크 — 모델 로드·메모리·속도 확인 (8 iters)
- 확인할 것: `판정 토큰 위치 확인 완료`, `LoRA 대상 종류`가 7종, `trainable params` 약 41.9M, `peak_mem`, `sec/iter`.
- 결과는 `smoke_` 이름으로 따로 저장되어 본 학습과 섞이지 않습니다.""")
code(r'''
run("1_smoke", ["scripts/train_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED),
                "--tag-prefix", "smoke_exaone3.5-7.8b", "--max-iters", "8", *MODEL], marker="train 종료")
''')

md("## 6. 기준선: 기본 모델(학습 전) valid 196 채점")
code(r'''
run("2_score_base", ["scripts/score_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED), "--base-only", *MODEL], marker="점수 파일")
''')

md("""## 7. G2: 학습 fold_0 · seed 0 (544 iters)
- 24 iters마다 Drive에 체크포인트를 저장합니다. 끊기면 1·2·3·4번 셀 → 이 셀을 다시 실행하면 이어갑니다.
- 96 iters마다 valid 손실을 기록합니다(Gemma와 같음). `[scaler] 갱신 건너뜀`이 가끔 나오는 것은 fp16 정상 동작입니다. 계속 나오면 멈추고 알려 주세요.""")
code(r'''
run("3_train", ["scripts/train_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED), *MODEL], marker="train 종료")
''')

md("""## 8. G3: 최종 어댑터 채점 + Gemma·Qwen과 비교
Gemma와 같이 **최종 어댑터**로 채점합니다(체크포인트를 골라 쓰지 않음). 요약은 `logs/summary_fold_0.json`에 저장됩니다.""")
code(r'''
run("4_score_final", ["scripts/score_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED), *MODEL], marker="점수 파일")
r = subprocess.run(["python", "scripts/summarize_gc.py", "--root", ROOT, "--fold", FOLD, "--out", f"{LOGS}/summary_{FOLD}.json"],
                   cwd=ROOT, env=ENV, capture_output=True, text=True)
print(r.stdout, r.stderr[-2000:])
''')

md("""## 9. 결과 회수(zip)
점수 파일·로그·요약·패키지 목록을 `results_exaone3.5-7.8b_gemmacond.zip`으로 묶습니다(점수·사건/속성 코드만, 원문 없음). Drive에서 내려받아 알려 주세요.
어댑터(`adapters/`)와 4bit 사본(`models/`)은 저장소에 올리거나 공유하지 않습니다(EXAONE 라이선스 1.1-NC).

**참고값(같은 조건, valid 196)**: Gemma QAT s0 AUC 0.861 · F1 0.667(37/12/25), Qwen s0 AUC 0.731 · F1 0.543(44/56/18).
이전 T-A 학습 EXAONE의 BM25 점수(0.850/0.613)는 **다른 발췌**로 잰 값이라 여기에 나란히 놓지 않습니다.""")
code(r'''
import zipfile
z = f"{ROOT}/results_exaone3.5-7.8b_gemmacond.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in glob.glob(f"{ROOT}/preds/*.jsonl") + glob.glob(f"{LOGS}/*"):
        zf.write(p, os.path.relpath(p, ROOT))
print(z, f"{os.path.getsize(z)/1e6:.2f} MB"); status()
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
for c in cells:
    src = c["source"]
    c["source"] = [l + "\n" for l in src.split("\n")[:-1]] + [src.split("\n")[-1]]
json.dump(nb, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", sys.argv[1], len(cells), "cells")
