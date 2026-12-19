"""Qwen3-8B를 Gemma 학습 조건으로 학습하는 Colab 노트북 생성기: python colab/make_notebook.py <출력.ipynb>

2단계(Qwen·EXAONE을 Gemma 조건으로 재학습)의 Qwen 편. 실행 도우미(.done 표시, 로그 Drive 저장)·상태 점검·결과 zip은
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
# Qwen3-8B QLoRA — Gemma 학습 조건(BM25 발췌) — Google Colab(무료 T4)

Gemma 4 E4B를 학습한 조건 그대로 **Qwen3-8B**를 학습해 같은 valid로 비교합니다(2단계, Qwen 편).

| 항목 | Gemma와 같게 맞춘 값 |
|---|---|
| 데이터 | gold_bench `single_s2048_sample_v2_inf` fold_0(정답셋 619ed32ee7): 실제 사용처럼 **BM25로 고른 발췌**, train 269 · valid 196(취약 62) |
| 레시피 | LoRA r16/α32·dropout 0·7개 projection, LR 2e-5(warmup 5% → cosine), **2에폭 544 iters(갱신 68회)**, 유효 배치 8, AdamW wd 0.01, 판정 토큰 balanced 손실(가중 2), seed 0, fp16 |
| 데이터 순서 | 길이순 정렬 후 에폭마다 seed로 섞음(MLX와 같은 순서) |
| 채점 | 최종 어댑터, 판정 토큰 로짓 fp32, p_weak ≥ 0.5 |
| 비교 기준 | Gemma QAT s0(Colab): valid 196건 AUC 0.861 · F1 0.667 |

모델 때문에 다른 점은 기반 모델(`unsloth/Qwen3-8B-unsloth-bnb-4bit`, Qwen T-A 실험과 같음), 채팅 템플릿(thinking 끔), 판정 토큰 id(830/895), 최대 길이입니다.
최대 길이는 2560입니다. 같은 텍스트가 Qwen 토크나이저로 최대 2,121토큰이라 2048이면 일부 정답이 잘립니다. 텍스트는 Gemma와 같습니다.

**준비(한 번만)**: 로컬 번들 폴더 `qwen-gemmacond-qlora`를 Drive `내 드라이브/02_Dev/sLLM/`에 폴더째 올립니다.
런타임 → 런타임 유형 변경 → **T4 GPU**. 위에서부터 차례로 실행합니다.

**끊겼을 때**: 런타임 다시 연결 → 1·2·3번 셀 → 끊긴 단계 셀을 다시 실행합니다. 학습은 Drive의 마지막 체크포인트(24 iters마다)에서 이어갑니다. 끝난 단계는 `.done` 표시로 건너뜁니다.

| 단계 | 셀 | 예상 시간(T4, 추정) |
|---|---|---|
| 환경 점검·설치 | 1–3 | 3분 |
| G1 스모크(8 iters + 검증손실 1회) | 4 | 15분(모델 다운로드 5.5GB 포함) |
| 기준선(기본 모델) valid 196 | 5 | 10분 |
| G2 학습 fold_0 seed 0 (544 iters) | 6 | 약 1~1.5시간 |
| G3 채점 + Gemma와 비교 | 7 | 10분 |
| 결과 회수(zip) | 8 | 1분 |

시간은 추정입니다. 실제 값은 진행현황 문서에 기록합니다.
""")

md("## 1. Drive 연결 · 폴더 찾기 · GPU 확인")
code(r'''
import os, subprocess, json, time, glob
from google.colab import drive
drive.mount("/content/drive")

PROFILE = "qwen3-8b"
FOLD, SEED = "fold_0", 0
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/qwen-gemmacond-qlora",
              "/content/drive/MyDrive/qwen-gemmacond-qlora"]      # 공유받은 계정의 바로가기
NEED = ["scripts/gc_lib.py", "scripts/train_gc.py", "scripts/score_gc.py", "scripts/summarize_gc.py",
        "refs/gemma4-e4b_qat_colab_s0-fold_0.jsonl", "data/single_s2048_sample_v2_inf/fold_0/train.jsonl"]
ROOT = next((c for c in CANDIDATES if all(os.path.exists(f"{c}/{n}") for n in NEED)), None)
if ROOT is None:
    hits = [os.path.dirname(os.path.dirname(p)) for p in glob.glob("/content/drive/MyDrive/**/scripts/train_gc.py", recursive=True)]
    ROOT = hits[0] if len(hits) == 1 else None
assert ROOT, f"번들 폴더를 찾지 못했습니다. 후보: {CANDIDATES}"
LOGS = f"{ROOT}/logs"; os.makedirs(LOGS, exist_ok=True)
print("작업 폴더:", ROOT)

smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True)
assert smi.returncode == 0, "GPU가 없습니다. 런타임 → 런타임 유형 변경 → T4 GPU"
print("GPU:", smi.stdout.strip())
''')

md("## 2. 패키지 설치 (Qwen T-A 실험과 같은 버전) — 이 셀을 HF 관련 import보다 먼저 실행")
code(r'''
!pip install -q transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
!pip freeze > "{LOGS}/requirements-colab.lock"
import importlib.metadata as md
assert md.version("transformers") == "5.26.0", "런타임 → 세션 다시 시작 후 1번 셀부터 다시 실행하세요"
print({p: md.version(p) for p in ["torch", "transformers", "peft", "bitsandbytes", "accelerate"]})
''')

md("""## 3. 실행 도우미 · 상태 점검
`run(이름, 인자)`는 출력을 화면과 `logs/<이름>.log`에 함께 남기고, 성공하면 `logs/<이름>.done`을 만듭니다. `.done`이 있으면 건너뜁니다.
다시 하고 싶으면 `.done`을 지우는 대신 이름을 바꿔 실행하세요(이전 기록 보존).""")
code(r'''
ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", GC_PROFILE=PROFILE, HF_HOME="/content/hf_home")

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

md("""## 4. G1: 스모크 — 모델 로드·메모리·속도 확인 (8 iters)
- 확인할 것: `판정 토큰 위치 확인 완료`, `LoRA 대상 종류`가 7종, `trainable params` 약 43.6M, `peak_mem`, `sec/iter`.
- 결과는 `smoke_` 이름으로 따로 저장되어 본 학습과 섞이지 않습니다.""")
code(r'''
run("1_smoke", ["scripts/train_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED),
                "--tag-prefix", "smoke_qwen3-8b", "--max-iters", "8"], marker="train 종료")
''')

md("## 5. 기준선: 기본 모델(학습 전) valid 196 채점")
code(r'''
run("2_score_base", ["scripts/score_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED), "--base-only"], marker="점수 파일")
''')

md("""## 6. G2: 학습 fold_0 · seed 0 (544 iters)
- 24 iters마다 Drive에 체크포인트를 저장합니다. 끊기면 1·2·3번 셀 → 이 셀을 다시 실행하면 이어갑니다.
- 96 iters마다 valid 손실을 기록합니다(Gemma와 같음). `[scaler] 갱신 건너뜀`이 가끔 나오는 것은 fp16 정상 동작입니다. 계속 나오면 멈추고 알려 주세요.""")
code(r'''
run("3_train", ["scripts/train_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED)], marker="train 종료")
''')

md("""## 7. G3: 최종 어댑터 채점 + Gemma와 비교
Gemma와 같이 **최종 어댑터**로 채점합니다(체크포인트를 골라 쓰지 않음). 요약은 `logs/summary_fold_0.json`에 저장됩니다.""")
code(r'''
run("4_score_final", ["scripts/score_gc.py", "--root", ROOT, "--fold", FOLD, "--seed", str(SEED)], marker="점수 파일")
r = subprocess.run(["python", "scripts/summarize_gc.py", "--root", ROOT, "--fold", FOLD, "--out", f"{LOGS}/summary_{FOLD}.json"],
                   cwd=ROOT, env=ENV, capture_output=True, text=True)
print(r.stdout, r.stderr[-2000:])
''')

md("""## 8. 결과 회수(zip)
점수 파일·로그·요약·패키지 목록을 `results_qwen3-8b_gemmacond.zip`으로 묶습니다(점수·사건/속성 코드만, 원문 없음). Drive에서 내려받아 알려 주세요.
어댑터(`adapters/`)는 저장소에 올리지 않습니다.

**참고값(같은 조건)**: Gemma QAT s0 valid 196 — AUC 0.861 · F1@0.5 0.667(37/12/25) · 최적 F1 0.692.
183건(T-A와 겹치는 행): Gemma 0.863/0.659, 이전 T-A 학습 Qwen ck92 0.840/0.651, EXAONE ck60 0.850/0.613.""")
code(r'''
import zipfile
z = f"{ROOT}/results_qwen3-8b_gemmacond.zip"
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
