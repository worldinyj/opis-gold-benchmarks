"""2단계 세 모델 test 채점 노트북 생성기: python kaggle_test/make_notebook.py <출력 폴더>

  stage2_test_kaggle.ipynb          Kaggle: 재현 확인 → (CONFIRM_TEST=True일 때만) test 207건 1회 채점 → 비교표
  stage2_collect_adapters_colab.ipynb  Colab: Drive에 있는 Gemma·Qwen 최종 어댑터만 zip으로 내려받기
"""
import json
import os
import sys


def write(path, cells, meta):
    out = []
    for kind, s in cells:
        s = s.strip("\n")
        c = {"cell_type": kind, "metadata": {}, "source": [l + "\n" for l in s.split("\n")[:-1]] + [s.split("\n")[-1]]}
        if kind == "code":
            c.update(execution_count=None, outputs=[])
        out.append(c)
    nb = {"cells": out, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                     "language_info": {"name": "python"}, **meta}, "nbformat": 4, "nbformat_minor": 4}
    json.dump(nb, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("written", path, len(out), "cells")


K = []
K.append(("markdown", r"""
# 2단계 세 모델 test 채점 — Kaggle(무료 T4)

Gemma 조건으로 학습한 Gemma·EXAONE·Qwen을 같은 test 207건(사건 8, 취약 38)으로 **한 번만** 채점합니다.

**미리 정한 규칙**
- 어댑터: 각 모델의 최종 어댑터(seed 0, fold_0). 임계값: 0.5. 결과를 본 뒤 어댑터나 임계값을 바꾸지 않습니다.
- test를 열기 전에 valid 사건 2건을 다시 채점해 기록한 점수와 맞는지 확인합니다. 한 모델이라도 다르면 test를 채점하지 않습니다.

**실행 전 설정**
1. Input 두 개: 비공개 Dataset `stage2-test-bundle`(번들 zip, Gemma·Qwen 어댑터 zip), **EXAONE 학습 노트북의 Output**
2. Accelerator **GPU T4 x2**, Internet **On**
3. 바로 아래 셀의 `CONFIRM_TEST`를 정합니다.
4. **Save Version → Save & Run All (Commit)**

노트북과 Dataset은 **비공개(Private)**로 유지하세요.
"""))
K.append(("code", r"""
CONFIRM_TEST = False   # True로 바꾸면 재현 확인을 통과한 뒤 test 207건을 채점합니다. False면 재현 확인까지만 합니다.
"""))
K.append(("markdown", "## 1. 번들·어댑터 찾기"))
K.append(("code", r'''
import glob, hashlib, json, os, shutil, subprocess, sys, time, zipfile

INPUT, OUT = "/kaggle/input", "/kaggle/working/gc_test"
TMP = max((d for d in ("/kaggle/tmp", "/tmp") if os.path.isdir(d)), key=lambda d: shutil.disk_usage(d).free)
ROOT, EXLOCAL = f"{TMP}/gct", f"{TMP}/models/exaone35-7.8b-bnb-nf4"
CHECK_CASES = "ROOT-001,ROOT-011"
RUN = "single_s2048_sample_v2_inf_bal_{}s0-fold_0"
COMMON_PKGS = ["peft==0.22.0", "accelerate==1.16.0"]
# 패키지는 각 모델을 학습·채점할 때 쓴 버전
MODELS = {
    "gemma":  dict(profile="gemma4-e4b", tag="colab_qat_lr2e5e2", base="google/gemma-4-E4B-it-qat-q4_0-unquantized", base_has="gemma-4-e4b-it-qat",
                   ref="gemma4-e4b_qat_colab_s0-fold_0.jsonl", pkgs=["transformers==5.25.1", "bitsandbytes==0.51.0"]),
    "qwen":   dict(profile="qwen3-8b", tag="colab_qwen3-8b_lr2e5e2", base="unsloth/Qwen3-8B-unsloth-bnb-4bit", base_has="qwen3-8b",
                   ref="qwen3-8b_gemmacond_colab_s0-fold_0.jsonl", pkgs=["transformers==5.26.0", "bitsandbytes==0.50.2"]),
    "exaone": dict(profile="exaone3.5-7.8b", tag="colab_exaone3.5-7.8b_lr2e5e2", base=EXLOCAL, base_has="exaone",
                   ref="exaone3.5-7.8b_gemmacond_kaggle_s0-fold_0.jsonl", pkgs=["transformers==5.1.0", "bitsandbytes==0.50.2"]),
}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

smi = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True) \
    if shutil.which("nvidia-smi") else None
assert smi and smi.returncode == 0 and "T4" in smi.stdout, "Settings → Accelerator → GPU T4 x2 로 바꾸세요."
print("GPU:", smi.stdout.strip().replace("\n", " / "))

# Kaggle이 풀지 않은 zip은 직접 푼다
spots = [INPUT]
for i, z in enumerate(sorted(glob.glob(f"{INPUT}/**/*.zip", recursive=True))):
    names = zipfile.ZipFile(z).namelist()
    if any(n.endswith(("stage2_manifest.json", "adapter_model.safetensors")) for n in names):
        zipfile.ZipFile(z).extractall(f"{TMP}/unzipped/{i}")
if os.path.isdir(f"{TMP}/unzipped"): spots.append(f"{TMP}/unzipped")
find = lambda name: [p for s in spots for p in sorted(glob.glob(f"{s}/**/{name}", recursive=True))]

mans = find("stage2_manifest.json")
assert mans, "stage2-test-bundle.zip 을 찾지 못했습니다. Input을 확인하세요."
SRC = os.path.dirname(mans[0]); man = json.load(open(mans[0], encoding="utf-8"))
bad = [p for p, h in man["files"].items() if not os.path.exists(f"{SRC}/{p}") or sha(f"{SRC}/{p}") != h]
assert not bad, f"업로드가 덜 됐거나 다른 판인 파일: {bad}"
print(f"번들: 파일 {len(man['files'])}개 해시 OK | 코드 {man['code_commit'][:8]}")

# 최종 어댑터 찾기: 폴더 이름(학습 이름) 또는 adapter_config의 기반 모델로 구분. 체크포인트·스모크는 제외
missing = []
for k, m in MODELS.items():
    run, hits = RUN.format(m["tag"]), []
    for p in find("adapter_model.safetensors"):
        d = os.path.dirname(p); parts = d.split(os.sep)
        if any(x.startswith("ckpt_") or "smoke" in x for x in parts) or not os.path.exists(f"{d}/adapter_config.json"): continue
        base = str(json.load(open(f"{d}/adapter_config.json")).get("base_model_name_or_path", "")).lower()
        named = any(x.startswith("single_s2048") for x in parts)
        if m["base_has"] in base and (run in parts or not named): hits.append(d)
    if len({sha(f"{d}/adapter_model.safetensors") for d in hits}) == 1 and os.path.exists(f"{hits[0]}/DONE"):
        m["adir"], m["sha"] = hits[0], sha(f"{hits[0]}/adapter_model.safetensors")
        print(f"{k:7s} 어댑터 {hits[0]} sha256 {m['sha'][:12]}")
    else:
        missing.append(f"{k}: {'서로 다른 어댑터가 여러 개 ' + str(hits) if len(hits) > 1 else 'DONE 파일 없음 ' + hits[0] if hits else '찾지 못함'} (폴더 이름 {run})")
assert not missing, "어댑터 문제:\n" + "\n".join(missing)

# 이전 버전 Output 이어받기. 이미 채점한 test는 다시 하지 않는다
prev = sorted((d for d in glob.glob(f"{INPUT}/**/gc_test", recursive=True) if os.path.isdir(d)), key=lambda d: len(glob.glob(f"{d}/logs/*.done")))
if not os.path.exists(OUT) and prev:
    shutil.copytree(prev[-1], OUT); print("이어받음:", prev[-1])
shutil.rmtree(ROOT, ignore_errors=True); shutil.copytree(SRC, ROOT)
for d in ("preds", "logs"):
    os.makedirs(f"{OUT}/{d}", exist_ok=True); os.symlink(f"{OUT}/{d}", f"{ROOT}/{d}")
os.makedirs(f"{ROOT}/adapters")
for m in MODELS.values(): os.symlink(m["adir"], f"{ROOT}/adapters/{RUN.format(m['tag'])}")
LOGS = f"{OUT}/logs"
lock = {"threshold": 0.5, "adapters": {k: m["sha"] for k, m in MODELS.items()}, "test": man["files"]["data/single_s2048_sample_v2_inf/fold_0/test.jsonl"]}
if os.path.exists(f"{LOGS}/protocol.json"):
    assert json.load(open(f"{LOGS}/protocol.json")) == lock, "이전 실행과 어댑터 또는 test 데이터가 다릅니다. test 1회 원칙 때문에 멈춥니다."
else:
    json.dump(lock, open(f"{LOGS}/protocol.json", "w"), indent=1)
'''))
K.append(("markdown", "## 2. 실행 도우미\n모델마다 학습 때 쓴 패키지 버전으로 바꿔 설치합니다. 한 단계가 실패하면 뒤 단계는 건너뜁니다."))
K.append(("code", r'''
FAILED, CURRENT = [], None
VERSIONS = "import torch, transformers as t, bitsandbytes as b; import peft, transformers.activations; assert torch.cuda.is_available(); print('[환경] torch', torch.__version__, 'transformers', t.__version__, 'bitsandbytes', b.__version__)"

def use_env(k):
    global CURRENT
    pk = MODELS[k]["pkgs"]
    if FAILED or CURRENT == pk: return
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *COMMON_PKGS, *pk], capture_output=True, text=True)
    # transformers 5.25 이상이 다시 설치하는 kernels 는 5.1.0(EXAONE)과 충돌한다. EXAONE 학습 때처럼 지운다
    if k == "exaone": subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "kernels", "torchao"], capture_output=True)
    v = subprocess.run([sys.executable, "-c", VERSIONS], capture_output=True, text=True, env=dict(os.environ, CUDA_VISIBLE_DEVICES="0"))
    print(v.stdout.strip())
    if r.returncode or v.returncode:
        FAILED.append(f"install_{k}"); print(r.stderr[-1500:], v.stderr[-1500:]); return
    CURRENT = pk
    open(f"{LOGS}/versions_{k}.txt", "w").write(v.stdout)

def run(name, args, marker, profile="exaone3.5-7.8b", keep_done=True):
    done = f"{LOGS}/{name}.done"
    if FAILED: print(f"[건너뜀] {name} — 앞 단계 실패: {FAILED}"); return False
    if keep_done and os.path.exists(done): print(f"[건너뜀] {name} — 이미 끝남"); return True
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", GC_PROFILE=profile, HF_HOME=f"{TMP}/hf_home", CUDA_VISIBLE_DEVICES="0",
               HF_HUB_DISABLE_PROGRESS_BARS="1", TQDM_DISABLE="1", TOKENIZERS_PARALLELISM="false")
    t0, seen = time.time(), False
    with open(f"{LOGS}/{name}.log", "a", encoding="utf-8") as lf:
        p = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        for line in p.stdout:
            print(line, end=""); lf.write(line); lf.flush(); seen = seen or marker in line
        rc = p.wait()
    mins = (time.time() - t0) / 60
    if rc or not seen: FAILED.append(name); print(f"[실패] {name} (rc={rc}, {mins:.1f}분)"); return False
    if keep_done: open(done, "w").write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {mins:.1f}분\n")
    print(f"[완료] {name} {mins:.1f}분"); return True

def prepare(k):
    use_env(k)
    if k == "exaone" and not os.path.isdir(EXLOCAL):
        run("0_prequantize", ["scripts/prequantize.py", "--local", EXLOCAL], "PREQUANT OK", keep_done=False)

def score(k, name, extra):
    m = MODELS[k]
    return run(name, ["scripts/score_gc.py", "--root", ROOT, "--fold", "fold_0", "--seed", "0", "--model", m["base"], "--tag-prefix", m["tag"], *extra],
               "점수 파일", profile=m["profile"])

left = lambda prefix: [k for k in MODELS if not os.path.exists(f"{LOGS}/{prefix}_{k}.done")]
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "kernels", "torchao"], capture_output=True)
'''))
K.append(("markdown", "## 3. 재현 확인 (valid 사건 2건, 41속성)\n기록한 valid 점수와의 차이가 평균 0.02, 최대 0.10 이하여야 합니다. test는 아직 열지 않습니다."))
K.append(("code", r'''
for k in ["gemma", "qwen", "exaone"]:
    if k not in left("2_repro"): print(f"[건너뜀] {k} 재현 확인 — 이미 통과"); continue
    prepare(k)
    if score(k, f"1_check_{k}", ["--cases", CHECK_CASES]):
        run(f"2_repro_{k}", ["scripts/stage2_test.py", "check", "--ref", f"refs/{MODELS[k]['ref']}",
                             "--new", f"preds/{RUN.format(MODELS[k]['tag'])}-score-fold_0-check-fp32.jsonl"], "REPRO OK")
GATE = not FAILED and not left("2_repro")
print("재현 확인:", "세 모델 모두 통과" if GATE else f"통과하지 못함 {FAILED}")
'''))
K.append(("markdown", "## 4. test 채점 (1회)"))
K.append(("code", r'''
if not GATE:
    print("재현 확인을 통과하지 못해 test를 채점하지 않습니다.")
elif not CONFIRM_TEST:
    print("CONFIRM_TEST = False 이므로 test를 채점하지 않습니다.")
else:
    for k in ["exaone", "qwen", "gemma"]:
        if k in left("3_test"): prepare(k)
        score(k, f"3_test_{k}", ["--split", "test"])
    run("4_report", ["scripts/stage2_test.py", "report", "--root", ROOT, "--out", f"{LOGS}/summary_test.json"], "TEST REPORT OK")
'''))
K.append(("markdown", "## 5. 결과 묶기\nOutput 탭에서 **`results_stage2_test.zip`만** 내려받아 알려 주세요(점수·로그만, 원문·어댑터 없음)."))
K.append(("code", r'''
z = "/kaggle/working/results_stage2_test.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in glob.glob(f"{OUT}/preds/*.jsonl") + glob.glob(f"{LOGS}/*"): zf.write(p, os.path.relpath(p, OUT))
print(z, f"{os.path.getsize(z)/1e6:.2f} MB"); print("=" * 60)
if FAILED: print(f"결과: 실패한 단계 {FAILED} — logs를 확인하세요. 이 Output을 Input으로 붙이면 이어서 실행합니다.")
elif os.path.exists(f"{LOGS}/4_report.done"): print("결과: test 채점과 비교표까지 성공")
else: print("결과: 재현 확인까지 성공. test는 채점하지 않았습니다(CONFIRM_TEST = False).")
'''))

A = []
A.append(("markdown", r"""
# Gemma·Qwen 최종 어댑터 내려받기 (Colab, GPU 불필요)

Drive에 있는 2단계 최종 어댑터만 모델별 zip으로 묶어 내려받습니다(체크포인트 제외, 모델당 약 0.2GB 이하). Drive 파일은 읽기만 합니다.
두 모델이 **서로 다른 구글 계정**의 Drive에 있으면 계정마다 한 번씩 실행하세요. 한 계정에서 하나만 나와도 정상입니다.
"""))
A.append(("code", r'''
import glob, os, zipfile
from google.colab import drive, files
drive.mount("/content/drive")
RUNS = {"gemma": ("gemma-qlora", "single_s2048_sample_v2_inf_bal_colab_qat_lr2e5e2s0-fold_0"),
        "qwen": ("qwen-gemmacond-qlora", "single_s2048_sample_v2_inf_bal_colab_qwen3-8b_lr2e5e2s0-fold_0")}
NEED = ["adapter_model.safetensors", "adapter_config.json", "DONE"]
for k, (folder, run) in RUNS.items():
    d = f"/content/drive/MyDrive/02_Dev/sLLM/{folder}/adapters/{run}"
    if not os.path.isdir(d):
        d = next(iter(glob.glob(f"/content/drive/MyDrive/**/adapters/{run}", recursive=True)), None)
    if not d: print(f"{k}: 이 계정의 Drive에 없음"); continue
    miss = [n for n in NEED if not os.path.exists(f"{d}/{n}")]
    if miss: print(f"{k}: {d} 에 없는 파일 {miss}"); continue
    z = f"/content/adapter_{k}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
        for n in NEED: zf.write(f"{d}/{n}", f"{run}/{n}")
    print(f"{k}: {d} → {z} {os.path.getsize(z)/1e6:.0f} MB"); files.download(z)
'''))

if __name__ == "__main__":
    o = sys.argv[1]
    write(os.path.join(o, "stage2_test_kaggle.ipynb"), K,
          {"kaggle": {"accelerator": "nvidiaTeslaT4", "isGpuEnabled": True, "isInternetEnabled": True, "language": "python", "sourceType": "notebook"}})
    write(os.path.join(o, "stage2_collect_adapters_colab.ipynb"), A, {"colab": {"provenance": []}})
