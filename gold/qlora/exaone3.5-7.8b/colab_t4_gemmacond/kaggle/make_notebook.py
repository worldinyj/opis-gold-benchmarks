"""EXAONE-3.5-7.8B Gemma 조건 학습 Kaggle 노트북 생성기: python kaggle/make_notebook.py <출력.ipynb>

Colab판(colab/make_notebook.py)과 scripts/ 는 같고 실행 환경만 다르다.
- 'Save & Run All' 한 번으로 모든 단계를 백그라운드에서 실행한다(브라우저를 닫아도 됨).
- 실패해도 예외로 끝내지 않고 남은 단계를 건너뛴 뒤 결과를 묶는다(중간 체크포인트가 Output에 남게).
- 이어서 하기: 이전 버전의 Output을 Input으로 붙이면 gc_run/ 을 복사해 이어간다.
"""
import json
import sys

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})


md(r"""
# EXAONE-3.5-7.8B QLoRA — Gemma 학습 조건 — Kaggle(무료 T4)

Gemma를 학습한 조건 그대로 EXAONE을 학습해 Gemma·Qwen과 같은 valid 196건으로 비교합니다(2단계, EXAONE 편).

**실행 전 설정(오른쪽 패널 Settings / Input)**
1. Input: 비공개 Dataset `exaone-gemmacond-bundle`을 붙입니다.
2. Accelerator: **GPU T4 x2** (P100은 안 됩니다. GPU는 한 장만 씁니다.)
3. Internet: **On** (전화번호 인증이 된 계정만 보입니다)
4. 오른쪽 위 **Save Version → Save & Run All (Commit)**. 브라우저를 닫아도 끝까지 실행됩니다.

노트북과 Dataset은 **비공개(Private)로 유지**하세요. Output에 어댑터가 들어 있고 EXAONE 라이선스(1.1-NC) 대상입니다.

| 단계 | 예상 시간(T4, 추정) |
|---|---|
| 설정·설치 | 5분 |
| 허브 원본 31GB 내려받아 4bit로 변환 | 10~20분 |
| 스모크 8 iters / 기준선 채점 | 10분 / 15분 |
| 학습 544 iters | 1.5~2시간(Qwen은 Colab T4에서 112분) |
| 최종 채점·비교·묶기 | 15분 |

**중간에 멈췄을 때**: 편집 화면 → Add Input → 이 노트북의 이전 버전 Output을 붙이고 다시 Save & Run All. 마지막 체크포인트부터 이어갑니다.
""")

md("## 1. 번들 찾기 · 이전 결과 이어받기 · GPU 확인")
code(r'''
import glob, hashlib, json, os, shutil, subprocess, sys, time, zipfile

PROFILE, FOLD, SEED = "exaone3.5-7.8b", "fold_0", 0
INPUT, OUT = "/kaggle/input", "/kaggle/working/gc_run"
TMP = max((d for d in ("/kaggle/tmp", "/tmp") if os.path.isdir(d)), key=lambda d: shutil.disk_usage(d).free)
ROOT, QLOCAL = f"{TMP}/gc", f"{TMP}/models/exaone35-7.8b-bnb-nf4"
NEED = ["bundle_manifest.json", "scripts/gc_lib.py", "scripts/prequantize.py", "data/single_s2048_sample_v2_inf/fold_0/train.jsonl"]

smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True) \
    if shutil.which("nvidia-smi") else None
assert smi and smi.returncode == 0, "GPU가 없습니다. Settings → Accelerator → GPU T4 x2"
print("GPU:", smi.stdout.strip().replace("\n", " / "))
assert "T4" in smi.stdout, "T4가 아닙니다. Settings → Accelerator → GPU T4 x2 로 바꾸세요(P100은 PyTorch와 맞지 않음)."

def bundles(base):
    tops = [os.path.dirname(p) for p in glob.glob(f"{base}/**/bundle_manifest.json", recursive=True)]
    return [t for t in tops if all(os.path.exists(f"{t}/{n}") for n in NEED)]

found = bundles(INPUT)
if not found:   # Kaggle이 zip을 풀지 않은 경우
    for z in glob.glob(f"{INPUT}/**/exaone-gemmacond-bundle*.zip", recursive=True):
        zipfile.ZipFile(z).extractall(f"{TMP}/unzipped")
    found = bundles(f"{TMP}/unzipped")
assert found, "번들을 찾지 못했습니다. 오른쪽 Input에 exaone-gemmacond-bundle Dataset을 붙였는지 확인하세요."
SRC = found[0]
man = json.load(open(f"{SRC}/bundle_manifest.json", encoding="utf-8"))
bad = [p for p, h in man["files"].items()
       if not os.path.exists(f"{SRC}/{p}") or hashlib.sha256(open(f"{SRC}/{p}", "rb").read()).hexdigest() != h]
assert not bad, f"업로드가 덜 됐거나 다른 판인 파일: {bad}"
print(f"번들: {SRC} | 파일 {len(man['files'])}개 해시 OK | 코드 {man['code_commit'][:8]}")

# 이전 버전 Output 이어받기: 체크포인트와 완료 표시가 가장 많은 것 하나
def progress(d):
    cks = [int(os.path.basename(p).split("_")[1]) for p in glob.glob(f"{d}/adapters/*colab_*/ckpt_*") if not p.endswith(".tmp")]
    return len(glob.glob(f"{d}/logs/*.done")), max(cks, default=0)
prev = sorted((d for d in glob.glob(f"{INPUT}/**/gc_run", recursive=True) if os.path.isdir(d)), key=progress)
if not os.path.exists(OUT) and prev:
    shutil.copytree(prev[-1], OUT)
    print("이어받음:", prev[-1], "(완료 단계 수, 마지막 체크포인트) =", progress(OUT))

shutil.rmtree(ROOT, ignore_errors=True)
shutil.copytree(SRC, ROOT)
for d in ("adapters", "preds", "logs"):       # 결과는 Output에 남는 /kaggle/working 에 쓴다
    os.makedirs(f"{OUT}/{d}", exist_ok=True)
    os.symlink(f"{OUT}/{d}", f"{ROOT}/{d}")
LOGS = f"{OUT}/logs"
free = shutil.disk_usage(TMP).free / 2**30
print(f"작업 폴더 {ROOT} (여유 {free:.0f}GB) | 결과 폴더 {OUT} (여유 {shutil.disk_usage(OUT).free/2**30:.0f}GB)")
assert free > 40 or os.path.exists(QLOCAL), "임시 디스크가 부족합니다(원본 31GB + 사본 5GB 필요). 이 출력을 알려 주세요."
''')

md("""## 2. 패키지 설치
EXAONE 원격 코드에 맞춰 **transformers 5.1.0**으로 고정합니다. torch는 Kaggle 기본을 쓰고, 맞지 않으면 import를 깨는 `kernels`·`torchao`는 지웁니다.""")
code(r'''
!pip uninstall -y -q kernels torchao
!pip install -q transformers==5.1.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2
!pip freeze > "{LOGS}/requirements-kaggle.lock"
chk = subprocess.run([sys.executable, "-c", "import torch, transformers, peft, accelerate, bitsandbytes as b; "
                      "print(torch.__version__, transformers.__version__, peft.__version__, accelerate.__version__, b.__version__); "
                      "assert transformers.__version__ == '5.1.0' and torch.cuda.is_available(); print((torch.ones(4, device='cuda') * 2).sum().item())"],
                     capture_output=True, text=True, env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
print(chk.stdout, chk.stderr[-1500:])
assert chk.returncode == 0, "설치 실패. Settings → Internet이 On인지 확인하세요."
''')

md("""## 3. 실행 도우미
출력은 화면과 `gc_run/logs/<이름>.log`에 함께 남습니다. 끝난 단계는 `.done` 표시로 건너뜁니다. 한 단계가 실패하면 뒤 단계는 건너뛰고 마지막 셀에서 알려 줍니다.""")
code(r'''
ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", GC_PROFILE=PROFILE, HF_HOME=f"{TMP}/hf_home",
           CUDA_VISIBLE_DEVICES="0", HF_HUB_DISABLE_PROGRESS_BARS="1", TQDM_DISABLE="1", TOKENIZERS_PARALLELISM="false")
COMMON = ["--root", ROOT, "--fold", FOLD, "--seed", str(SEED), "--model", QLOCAL]
FAILED = []

def run(name, args, marker, keep_done=True):
    done = f"{LOGS}/{name}.done"
    if FAILED:
        print(f"[건너뜀] {name} — 앞 단계 실패: {FAILED}"); return False
    if keep_done and os.path.exists(done):
        print(f"[건너뜀] {name} — 이미 끝남 ({open(done).read().strip()})"); return True
    t0, seen = time.time(), False
    with open(f"{LOGS}/{name}.log", "a", encoding="utf-8") as lf:
        lf.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(args)}\n")
        p = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace")
        for line in p.stdout:
            print(line, end=""); lf.write(line); lf.flush(); seen = seen or marker in line
        rc = p.wait()
    mins = (time.time() - t0) / 60
    if rc != 0 or not seen:
        FAILED.append(name); print(f"[실패] {name} (rc={rc}, {mins:.1f}분)"); return False
    if keep_done:
        open(done, "w").write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {mins:.1f}분\n")
    print(f"[완료] {name} {mins:.1f}분"); return True

print("이미 끝난 단계:", sorted(os.path.basename(p)[:-5] for p in glob.glob(f"{LOGS}/*.done")) or "없음")
''')

md("## 4. 4bit 모델 준비 (세션마다)\n허브 원본(리비전 553ea250)을 받아 EXAONE T-A 실험과 같은 설정(NF4, double quant)으로 변환합니다. 사본은 임시 디스크에만 두고 Output에 남기지 않습니다.")
code(r'''
if os.path.exists(f"{LOGS}/4_score_final.done"):
    print("모든 GPU 단계가 이미 끝나 모델을 준비하지 않습니다.")
else:
    run("0_prequantize", ["scripts/prequantize.py", "--local", QLOCAL], marker="PREQUANT OK", keep_done=False)
''')

md("## 5. G1: 스모크 (8 iters)\n확인할 것: `LoRA 대상 종류` 7종, `trainable params` 약 41.9M, `sec/iter`, `peak_mem`")
code(r'''
run("1_smoke", ["scripts/train_gc.py", *COMMON, "--tag-prefix", "smoke_exaone3.5-7.8b", "--max-iters", "8"], marker="train 종료");
''')

md("## 6. 기준선: 학습 전 모델 valid 196 채점")
code(r'''
run("2_score_base", ["scripts/score_gc.py", *COMMON, "--base-only"], marker="점수 파일");
''')

md("## 7. G2: 학습 fold_0 · seed 0 (544 iters)\n24 iters마다 체크포인트를 저장합니다. 초반의 `[scaler] 갱신 건너뜀` 몇 번은 정상입니다.")
code(r'''
run("3_train", ["scripts/train_gc.py", *COMMON], marker="train 종료");
''')

md("## 8. G3: 최종 어댑터 채점 + Gemma·Qwen과 비교")
code(r'''
if run("4_score_final", ["scripts/score_gc.py", *COMMON], marker="점수 파일"):
    r = subprocess.run([sys.executable, "scripts/summarize_gc.py", "--root", ROOT, "--fold", FOLD, "--out", f"{LOGS}/summary_{FOLD}.json"],
                       cwd=ROOT, env=ENV, capture_output=True, text=True)
    print(r.stdout, r.stderr[-2000:])
    if r.returncode: FAILED.append("summarize")
''')

md("""## 9. 결과 묶기
Output 탭에서 **`results_exaone3.5-7.8b_gemmacond.zip`만** 내려받아 알려 주세요(점수·로그만, 원문·어댑터 없음).""")
code(r'''
z = "/kaggle/working/results_exaone3.5-7.8b_gemmacond.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in glob.glob(f"{OUT}/preds/*.jsonl") + glob.glob(f"{LOGS}/*"):
        zf.write(p, os.path.relpath(p, OUT))
print(z, f"{os.path.getsize(z)/1e6:.2f} MB")
print("=" * 60)
print(f"결과: 실패한 단계 {FAILED} — logs를 확인하고 이 Output을 Input으로 붙여 다시 실행하세요." if FAILED else "결과: 모든 단계 성공")
''')

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"},
                                   "kaggle": {"accelerator": "nvidiaTeslaT4", "isGpuEnabled": True, "isInternetEnabled": True,
                                              "language": "python", "sourceType": "notebook"}},
      "nbformat": 4, "nbformat_minor": 4}
for c in cells:
    src = c["source"]
    c["source"] = [l + "\n" for l in src.split("\n")[:-1]] + [src.split("\n")[-1]]
json.dump(nb, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", sys.argv[1], len(cells), "cells")
