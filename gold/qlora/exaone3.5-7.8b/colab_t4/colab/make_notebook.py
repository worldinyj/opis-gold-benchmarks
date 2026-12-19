"""EXAONE-3.5-7.8B T-A QLoRA Colab 노트북 생성기: python colab/make_notebook.py <출력.ipynb>

Qwen판(gold/qlora/qwen3-8b/colab_t4/colab/make_notebook.py)의 구조(실행 도우미·.done 표시·체크포인트 자동 재개)를
그대로 쓰고, 다음을 바꿨다.
  - Drive 폴더: 내 드라이브/02_Dev/sLLM/exaone-qlora (노트북도 이 폴더에 두고 Drive에서 Colab으로 연다)
  - G1에 사전 양자화(prequantize.py) 추가: 허브 원본(fp32 31GB)을 한 번만 받아 4bit 사본을 Drive에 저장
  - 학습은 Qwen에서 확정된 v2 레시피(2에폭, 20스텝마다 저장)로 바로 진행(v1 1에폭 단계 생략)
  - 운영 조건(BM25만 발췌)·조각(창) 채점을 처음부터 포함(Qwen은 test 채점 뒤에 발견)
  - test 채점은 체크포인트를 사람이 확정해 CHOSEN에 적어야만 실행(최종 1회 원칙)
  - transformers 5.1.0 고정(Qwen은 5.26.0): EXAONE 원격 코드가 5.1.0 API에 맞춰져 있음(로컬 소형 모델 검사로 확인)

v2(2026-12-18, 첫 완주 뒤 개정). 실제로 겪은 문제를 반영:
  - 계정 전환(A→B→C): 공유 폴더 바로가기 위치(내 드라이브/exaone-qlora 등)를 자동으로 찾도록 후보 경로 추가
  - GPU 미연결 시 nvidia-smi FileNotFoundError 대신 런타임 유형 안내
  - 런타임 끊김 뒤 '지금 어디까지 했나'를 보여주는 상태 확인 셀 추가
  - 처음부터 다시 학습할 때 기존 실행을 지우지 않고 이름을 바꿔 보관하는 셀 추가(기본 꺼짐)
  - 체크포인트 선택(CHOSEN)을 한 셀에서 한 번만 적도록 정리(9·10번 셀이 같은 값을 씀)
  - 결과 회수(점수·로그·lock만 zip) 셀 추가
  - 시간표를 실측값으로, 첫 완주 결과를 재현 확인용 참고값으로 기록
  - 원래 셀을 덮어쓰지 말고 '+ 코드'로 새 셀을 만들어 점검하라는 운영 수칙 명시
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
# EXAONE-3.5-7.8B-Instruct T-A QLoRA — Google Colab(무료 T4)

KHNP 안전문화 40속성 취약 판정(T-A)을 **EXAONE-3.5-7.8B-Instruct**에 QLoRA로 학습합니다.
Qwen3-8B 실험(`qwen-qlora`)과 **같은 정답셋 커밋(1921921a)·같은 분할·같은 레시피·같은 채점**이라 수치를 나란히 비교할 수 있습니다.

**준비(한 번만)**: 로컬 번들 폴더 `exaone-qlora`를 Drive `내 드라이브/02_Dev/sLLM/` 에 폴더째 올립니다.
→ `exaone-qlora/scripts`, `exaone-qlora/data`, `exaone-qlora/exaone_qlora_colab.ipynb`가 보여야 합니다.
이 노트북은 Drive에서 더블클릭(또는 우클릭 → 연결 앱 → Google Colaboratory)으로 엽니다.

**매 세션**: 런타임 → 런타임 유형 변경 → **T4 GPU** → 1~3번 셀, 도우미 셀, 상태 확인 셀을 실행한 뒤, 진행할 단계 셀을 실행합니다.
- 끝난 단계는 Drive `logs/`에 `.done` 표시가 남아 **다시 실행해도 건너뜁니다.** 그래서 세션이 끊겨도 위에서부터 다시 실행하면 됩니다.
- 학습은 Drive의 체크포인트(20스텝마다)에서 **자동 재개**합니다. 끊기면 1~3번 + 도우미 셀 → 7번 셀을 다시 실행하세요.
- 무료 Colab은 탭을 닫거나 오래 방치하면, 또는 하루 GPU 한도를 넘으면 끊깁니다. 학습 중에는 탭을 열어 두세요.

**운영 수칙(첫 완주 때 실제로 겪은 일)**
- **원래 셀을 고치거나 덮어쓰지 마세요.** 점검 코드는 `+ 코드`로 새 셀을 만들어 넣습니다(덮어쓴 셀을 되살리느라 시간이 들었음). 노트북이 망가지면 Drive의 이 파일을 번들의 새 사본으로 바꾸면 됩니다.
- **다른 Google 계정으로 옮길 때**: 원래 계정에서 `exaone-qlora` 폴더를 새 계정에 '편집자'로 공유 → 새 계정 Drive의 '공유 문서함'에서 폴더 우클릭 → 정리 → **바로가기 추가 → 내 드라이브** → 런타임 연결 해제 및 삭제 후 1번 셀부터. 2번 셀이 바로가기 위치를 자동으로 찾습니다. 파일은 원래 계정 용량을 씁니다. **두 계정에서 동시에 실행하지 마세요.**
- 아래 경고는 무해합니다: PEFT `Support for Transformers < 5.6 is deprecated`, TensorFlow `Could not find cuda drivers`, 설치 때 cudf↔pyarrow 의존성 경고.

| 단계 | 셀 | 실측 시간(T4, 2026-12-18 첫 완주) |
|---|---|---|
| G1 환경 점검 + 4bit 사본 만들기(처음 1회) | 4 | 12분(다운로드 5분 포함) |
| G2 메모리 벤치 + 스모크 | 5 | 5분 |
| 기준선(기본 모델) valid · BM25만 valid | 6 | 19분(각 9분) |
| G3 학습 v2(2에폭, 92스텝) | 7 | 약 1.5~2시간(60~78초/스텝, 계정마다 다름) |
| G4 체크포인트 채점 → 선택 | 8 | 37분(체크포인트 4개 × 9분) |
| 운영 조건: 선택 체크포인트 × BM25만 / 조각 | 9 | 8분 / 약 2시간(선택) |
| G5 test 최종 1회 | 10 | 15분(학습 모델 + 기본 모델) |
| 결과 회수(zip) | 11 | 1분 |
""")

code(r'''
# 1. 설정
HUB = "LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct"          # 원본(fp32). 리비전은 scripts/common.py에 고정
TAG = "exaone35-7.8b-ta-4096"
MAX_LEN = "4096"                                       # EXAONE 토큰 최대 3,413 → 절단 없음(Qwen과 같은 설정)

DRIVE_PROJ = ""   # 번들 위치. 비우면 아래 후보 → 내 드라이브 전체 순서로 찾습니다
CANDIDATES = ["/content/drive/MyDrive/02_Dev/sLLM/exaone-qlora",   # 업로드한 계정
              "/content/drive/MyDrive/exaone-qlora"]               # 공유받은 계정의 바로가기(내 드라이브 최상위)
WORK = "/content/exaone-qlora"                         # 실행용 로컬 사본(빠름, 세션 끝나면 사라짐)
HF_HOME = "/content/hf_cache"                          # 허브 원본 캐시는 Drive가 아닌 로컬 디스크에
''')

code(r'''
# 2. Drive 연결 + 번들 찾기 + 로컬 복사 + 데이터 무결성 확인
from google.colab import drive
drive.mount("/content/drive")

import hashlib, json, os, shutil, subprocess
MYDRIVE = "/content/drive/MyDrive"
NEED = ["scripts/train_qlora.py", "scripts/common.py", "scripts/eval_pweak.py", "scripts/prequantize.py",
        "data/train.jsonl", "data/valid.jsonl", "data/test.jsonl", "data/build_report.json"]

def is_bundle(d):
    return all(os.path.isfile(os.path.join(d, p)) for p in NEED)

def find_bundles(root, max_depth=4):
    found = []
    for cur, dirs, files in os.walk(root, followlinks=True):   # Drive 바로가기(공유 폴더)는 링크로 보인다
        depth = cur[len(root):].count(os.sep)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("runs", "logs", "models")] if depth < max_depth else []
        if "prequantize.py" in files and os.path.basename(cur) == "scripts" and is_bundle(os.path.dirname(cur)):
            found.append(os.path.dirname(cur))
    return found

if not DRIVE_PROJ:
    DRIVE_PROJ = next((c for c in CANDIDATES if is_bundle(c)), "")
if DRIVE_PROJ and not is_bundle(DRIVE_PROJ):
    print(f"{DRIVE_PROJ} 에 번들이 없거나 덜 올라가 검색합니다.")
    if os.path.isdir(DRIVE_PROJ):
        print("  없는 파일:", [p for p in NEED if not os.path.isfile(os.path.join(DRIVE_PROJ, p))])
    DRIVE_PROJ = ""
if not DRIVE_PROJ:
    found = find_bundles(MYDRIVE)
    if len(found) != 1:
        raise RuntimeError(f"번들(scripts/ + data/)을 {'여러 곳에서' if found else '못'} 찾았습니다: {found}\n"
                           "1번 셀 DRIVE_PROJ를 지정하거나, 업로드가 끝났는지·같은 Google 계정인지 확인하세요.\n"
                           "다른 계정이 공유한 폴더는 '공유 문서함'에만 있으면 보이지 않습니다 → 우클릭 → 정리 → 바로가기 추가 → 내 드라이브,\n"
                           "그다음 런타임 → 런타임 연결 해제 및 삭제 후 다시 실행하세요.")
    DRIVE_PROJ = found[0]
print("번들 위치:", DRIVE_PROJ)
RUNS = f"{DRIVE_PROJ}/runs"
LOGS = f"{DRIVE_PROJ}/logs/{TAG}"
QMODEL = f"{DRIVE_PROJ}/models/exaone35-7.8b-bnb-nf4"   # 4번 셀이 만드는 4bit 사본

os.chdir("/content")
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(DRIVE_PROJ, WORK, ignore=shutil.ignore_patterns("runs", "logs", "models", "*.ipynb", "desktop.ini"))
os.makedirs(RUNS, exist_ok=True); os.makedirs(LOGS, exist_ok=True)
os.chdir(WORK)

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

rep = json.load(open("data/build_report.json", encoding="utf-8"))
for name, want in rep["outputs_sha256"].items():
    assert sha(f"data/{name}") == want, f"data/{name} 해시 불일치(업로드 손상?)"
man = json.load(open("bundle_manifest.json", encoding="utf-8"))
for p, want in man["sha256"].items():
    assert sha(p) == want, f"{p} 해시 불일치(업로드 손상 또는 로컬과 다른 판)"
assert rep["gold"]["commit"].startswith("1921921a"), "정답셋 커밋이 Qwen 실험(1921921a)과 다릅니다"
print("정답셋 커밋:", rep["gold"]["commit"][:8], "| max_len:", rep["args"]["max_len"], f"| 파일 {len(man['sha256'])}개 해시 OK")
if not shutil.which("nvidia-smi"):
    raise RuntimeError("GPU가 연결되지 않았습니다. 런타임 → 런타임 유형 변경 → T4 GPU → 저장 후 1번 셀부터 다시 실행하세요.\n"
                       "T4를 고를 수 없으면 이 계정의 무료 GPU 한도가 찬 것입니다(몇 시간 뒤 또는 다른 계정).")
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv"], capture_output=True, text=True).stdout)
''')

code(r'''
# 3. 라이브러리 설치 + 설치 목록 기록. torch는 Colab 기본을 씁니다.
# transformers는 5.1.0으로 고정합니다(Qwen 실험은 5.26.0). EXAONE 원격 코드(리비전 553ea250, 2026-02-06)가
# 5.1.0 API에 맞춰 쓰여 있어 5.25 이상(use_kernel_func_from_hub 없음)·5.2 이상(create_causal_mask 인자 변경)에서는 로드가 실패합니다.
# 나머지(peft·accelerate·datasets·bitsandbytes)는 Qwen과 같습니다. kernels 패키지가 있으면 5.1.0 import가 깨져 지웁니다.
!pip uninstall -y -q kernels
!pip install -q transformers==5.1.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 bitsandbytes==0.50.2 tensorboard
!pip freeze > "{LOGS}/requirements-colab.lock"
import importlib.metadata as md
assert md.version("transformers") == "5.1.0", f"transformers {md.version('transformers')} — 런타임 → 세션 다시 시작 후 3번 셀부터 다시 실행하세요"
import torch; print("torch", torch.__version__, "| cuda", torch.version.cuda, "| GPU", torch.cuda.get_device_name(0))
''')

code(r'''
# 실행 도우미: 로그를 Drive에 남기고, 완료 문구가 나오면 .done 표시. 이미 끝난 단계는 건너뜁니다.
import datetime, sys

ENV = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONUTF8="1", ATTN="sdpa", MAX_LEN=MAX_LEN, HF_HOME=HF_HOME,
           BASE_MODEL=QMODEL)   # 4번 셀 이후로는 Drive의 4bit 사본을 씁니다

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

def summary(path, key=None):
    r = json.load(open(path, encoding="utf-8"))["results"]
    for k, v in r.items():
        if key is None or k == key:
            m = v["metrics"]
            print(f"  {k:<18} AUC {m['auc']:<7} F1@0.5 {m['micro_f1']:<7} CI {m['f1_ci95']}  P {m['precision']}  R {m['recall']}  pred+ {m['predicted_positive']}  mass {m.get('mean_decision_mass')}")
''')

code(r'''
# 상태 확인: 어느 단계까지 끝났는지, 학습 체크포인트, 진행 중이던 로그의 마지막 줄을 봅니다(실행만 하고 아무것도 바꾸지 않음).
import glob, re
print("완료된 단계:", sorted(os.path.basename(p)[:-5] for p in glob.glob(f"{LOGS}/*.done")) or "없음")
V2 = f"{RUNS}/{TAG}-v2-ep2"
cks = sorted(glob.glob(f"{V2}/checkpoint-*"), key=lambda p: int(p.rsplit("-", 1)[1]))
print("학습 체크포인트:", [os.path.basename(c) for c in cks] or "없음", "| final_adapter", os.path.isdir(f"{V2}/final_adapter"))
for lg in sorted(glob.glob(f"{LOGS}/*.log"), key=os.path.getmtime)[-1:]:
    if not os.path.exists(lg[:-4] + ".done"):
        tail = open(lg, encoding="utf-8", errors="replace").read().replace("\r", "\n").splitlines()[-3:]
        print(f"끝나지 않은 단계 {os.path.basename(lg)} 마지막 줄:", *tail, sep="\n  ")
        steps = re.findall(r"(\d+)/92 \[", "\n".join(tail))
        if steps: print(f"  → 학습 {steps[-1]}/92스텝에서 멈춤. 7번 셀을 다시 실행하면 마지막 체크포인트부터 이어집니다.")
''')

md("""
### (필요할 때만) 학습을 처음부터 다시 하기
학습 도중 끊긴 실행을 **이어가지 않고** 처음부터 다시 하려면, 기존 실행 폴더와 로그를 지우지 말고 이름을 바꿔 보관합니다.
`ARCHIVE = True`로 바꿔 한 번 실행한 뒤 7번 셀을 실행하세요. 이어서 하려면 이 셀은 건너뜁니다.
""")

code(r'''
ARCHIVE = False   # 처음부터 다시 학습할 때만 True
if ARCHIVE:
    V2 = f"{RUNS}/{TAG}-v2-ep2"
    stamp = datetime.datetime.now().strftime("%m%d_%H%M")
    for src in [V2, f"{LOGS}/5_train_v2.log", f"{LOGS}/5_train_v2.done"]:
        if os.path.exists(src):
            d, b = os.path.split(src)
            os.rename(src, os.path.join(d, f"_보관{stamp}_{b}")); print("보관:", b, "→", f"_보관{stamp}_{b}")
    print("이제 7번 셀을 실행하면 처음부터 학습합니다.")
''')

md("""
## 4. G1: 환경 점검 + 4bit 사본 만들기(처음 1회)
- `0_verify_env`: GPU·fp16·SDPA·bitsandbytes 4bit 확인.
- `1_prequantize`: 허브 원본(fp32, 7개 샤드 31GB)을 받아 NF4로 양자화해 `models/exaone35-7.8b-bnb-nf4`(실측 4.92GB)에 저장하고, 다시 불러와 NaN·판정 토큰을 점검합니다. **원격 모델 코드는 리비전 553ea250으로 고정**되어 있습니다.
- Drive 무료 용량(15GB)을 확인하세요: 4bit 사본 약 6GB + 체크포인트(개당 약 0.3GB).
""")

code(r'''
run("0_verify_env", ["scripts/verify_env.py"], marker="G1b PASS")
run("1_prequantize", ["scripts/prequantize.py", "--out", QMODEL], marker="PREQUANT OK", env={"BASE_MODEL": ""})
''')

md("## 5. G2: 메모리 벤치(seq 4096) + 스모크(학습→저장→채점 경로 점검)")

code(r'''
run("2_bench_4096", ["scripts/bench_qlora.py"], marker="allocated peak", env={"SEQS": MAX_LEN})
head("data/train.jsonl", "data/smoke/train.jsonl", 8)
head("data/valid.jsonl", "data/smoke/valid.jsonl", 6)
SMOKE = f"{RUNS}/{TAG}-smoke"
run("3a_smoke_train", ["scripts/train_qlora.py"], marker="완료. 다음:",
    env={"DATA_DIR": "data/smoke", "OUT_DIR": SMOKE, "GRAD_ACCUM": "4", "SAVE_STEPS": "1"})
run("3b_smoke_eval", ["scripts/eval_pweak.py", "--adapter", f"{SMOKE}/final_adapter",
                      "--data", "data/smoke/valid.jsonl", "--out", f"{LOGS}/eval_smoke.json"], marker="→ ")
''')

md("""
## 6. 기준선(기본 모델, 학습 전)
- valid(원래 발췌)와 valid(BM25만 발췌) 두 조건을 모두 잽니다. `mass`(판정 토큰 확률 합)가 0.9 미만이면 기본 모델이 형식을 따르지 않는다는 뜻입니다(학습 후에는 약 1이 되어야 함).
- 참고(Qwen3-8B 기본 모델 valid): AUC 0.888, F1@0.5 0.510.
""")

code(r'''
run("4a_eval_base", ["scripts/eval_pweak.py", "--base-only", "--out", f"{LOGS}/eval_base.json"], marker="→ ")
run("4b_eval_base_bm25", ["scripts/eval_pweak.py", "--base-only", "--data", "data_bm25/valid_bm25only.jsonl",
                          "--out", f"{LOGS}/eval_base_bm25only.json"], marker="→ ")
summary(f"{LOGS}/eval_base.json"); summary(f"{LOGS}/eval_base_bm25only.json")
''')

md("""
## 7. G3: 학습 v2 레시피 (Qwen에서 확정된 설정 그대로)
LR 5e-5 · LoRA r16(alpha 32) · 7개 projection(EXAONE 이름) · 판정 토큰 가중 16 · 유효 배치 8 · **2에폭(92스텝)** · 20스텝마다 Drive에 저장.
끊기면 1~3번 + 도우미 셀 → 이 셀을 다시 실행하면 마지막 체크포인트에서 이어집니다(같은 설정인지 `run_config.json`으로 확인).
""")

code(r'''
V2 = f"{RUNS}/{TAG}-v2-ep2"
run("5_train_v2", ["scripts/train_qlora.py"], marker="완료. 다음:", env={"OUT_DIR": V2, "EPOCHS": "2", "SAVE_STEPS": "20"})
''')

md("""
## 8. G4: 체크포인트별 valid 채점 → 선택
**선택 규칙(미리 정함)**: valid F1@0.5가 가장 높은 체크포인트, 동률이면 AUC, 그래도 같으면 나중 스텝.
아래 셀은 규칙에 따른 **제안**만 출력합니다. 확인한 뒤 바로 아래 '체크포인트 확정' 셀의 `CHOSEN`에 직접 적습니다.
""")

code(r'''
V2 = f"{RUNS}/{TAG}-v2-ep2"
run("6_eval_v2", ["scripts/eval_pweak.py", "--checkpoints-dir", V2, "--out", f"{LOGS}/eval_v2.json"], marker="→ ")
summary(f"{LOGS}/eval_v2.json")
res = json.load(open(f"{LOGS}/eval_v2.json", encoding="utf-8"))["results"]
step = lambda k: int(k.split("-")[1]) if k.startswith("checkpoint-") else 10**9
SUGGEST = max(res, key=lambda k: (res[k]["metrics"]["micro_f1"], res[k]["metrics"]["auc"], step(k)))
print("\n규칙에 따른 제안:", SUGGEST, "→ 확인 후 바로 아래 셀의 CHOSEN에 적으세요.")
''')

md("""
### 체크포인트 확정 (한 번만 적기)
8번 셀의 제안을 확인하고 아래 `CHOSEN`에 적습니다. 9·10번 셀이 이 값을 씁니다. 세션이 끊겼다면 이 셀만 다시 실행하면 됩니다.
첫 완주(2026-12-18)에서는 규칙 제안 그대로 `checkpoint-60`을 골랐습니다.
""")

code(r'''
CHOSEN = ""   # 예: "checkpoint-60"  ← 8번 셀 제안을 보고 직접 적기
assert CHOSEN, "8번 셀 결과를 보고 CHOSEN을 적으세요."
CK = f"{RUNS}/{TAG}-v2-ep2/{CHOSEN}"
assert os.path.isdir(CK), f"{CK} 가 없습니다. 이름을 확인하세요."
print("확정:", CHOSEN)
''')

md("""
## 9. 운영 조건 채점 (선택한 체크포인트)
- **BM25만 발췌**(실제 사용과 같은 조건, 약 8분): Qwen v2 ckpt-92는 여기서 F1 0.895 → 0.651, EXAONE ckpt-60은 0.960 → 0.613으로 떨어졌습니다.
- **조각(창) 최댓값**(선택, 조각 2,444개, 약 2시간): 20조각마다 저장되어 끊겨도 이어서 채점합니다.
""")

code(r'''
assert globals().get("CHOSEN"), "위 '체크포인트 확정' 셀을 먼저 실행하세요."
CK = f"{RUNS}/{TAG}-v2-ep2/{CHOSEN}"
run(f"7_bm25_{CHOSEN}", ["scripts/eval_pweak.py", "--adapter", CK, "--data", "data_bm25/valid_bm25only.jsonl",
                         "--out", f"{LOGS}/eval_{CHOSEN}_valid_bm25only.json"], marker="→ ")
summary(f"{LOGS}/eval_{CHOSEN}_valid_bm25only.json")

RUN_WINDOWS = False    # 조각 채점(약 2시간)까지 하려면 True
if RUN_WINDOWS:
    run(f"8_windows_{CHOSEN}", ["scripts/eval_windows.py", "--adapter", CK, "--data", "data_windows/valid_windows.jsonl",
                                "--rows-out", f"{LOGS}/windows_rows_{CHOSEN}.jsonl",
                                "--out", f"{LOGS}/windows_summary_{CHOSEN}.json"], marker="→ ")
''')

md("""
## 10. G5: test 최종 1회 채점
**체크포인트·임계(0.5)를 확정한 뒤 한 번만** 실행합니다. 결과를 보고 다시 고르지 않습니다.
기본 모델 test도 함께 잽니다(보고용 비교). 참고(Qwen3-8B v2 ckpt-92 test): AUC 0.973, F1 0.816(CI 0.64–0.91).
`CONFIRM_TEST = True`로 바꾸기 전에는 일부러 멈춥니다(오류가 아님).
""")

code(r'''
CONFIRM_TEST = False   # 체크포인트·임계 0.5를 확정했으면 True
assert globals().get("CHOSEN"), "위 '체크포인트 확정' 셀을 먼저 실행하세요."
assert CONFIRM_TEST, "CONFIRM_TEST=True로 바꿔야 test를 채점합니다(최종 1회 원칙). 오류가 아니라 안전장치입니다."
print("test 채점 체크포인트:", CHOSEN)
CK = f"{RUNS}/{TAG}-v2-ep2/{CHOSEN}"
run("9_final_test", ["scripts/eval_pweak.py", "--adapter", CK, "--data", "data/test.jsonl", "--final",
                     "--threshold", "0.5", "--out", f"{LOGS}/eval_final_test.json"], marker="→ ")
run("10_base_test", ["scripts/eval_pweak.py", "--base-only", "--data", "data/test.jsonl", "--final",
                     "--threshold", "0.5", "--out", f"{LOGS}/eval_base_test.json"], marker="→ ")
summary(f"{LOGS}/eval_final_test.json"); summary(f"{LOGS}/eval_base_test.json")
''')

md("""
## 11. 결과 회수
- 아래 셀이 채점 JSON·로그·`.done`·`requirements-colab.lock`을 `exaone-qlora/results_<TAG>.zip`으로 묶습니다(점수·예제 ID만, 원문 없음, 약 0.1MB).
- Drive에서 zip을 내려받아 저장소 `colab_t4/results/colab/<TAG>/`에 JSON과 lock을 넣고 커밋합니다(로그는 `.gitignore` 대상).
- 어댑터(`runs/`)와 4bit 사본(`models/`)은 저장소에 올리지 않습니다. **EXAONE 라이선스(1.1-NC)상 외부 배포 금지**이고 파생물 이름에 `EXAONE`을 붙입니다.

**재현 확인용 참고값(첫 완주, 2026-12-18)** — 같은 번들로 다시 돌리면 비슷해야 합니다(GPU 연산 차이로 소수점 셋째 자리 정도는 달라질 수 있음).

| 항목 | AUC | F1@0.5 |
|---|---|---|
| 기본 모델 valid / BM25만 / test | 0.886 / 0.774 / 0.822 | 0.505 / 0.474 / 0.405 |
| v2 ckpt-20 / 40 / 60 / 80 / 92 (valid) | 0.963 / 0.991 / 0.996 / 0.996 / 0.996 | 0.387 / 0.903 / 0.960 / 0.925 / 0.941 |
| v2 ckpt-60 BM25만 (valid) | 0.850 | 0.613 |
| v2 ckpt-60 test | 0.976 | 0.838 |
""")

code(r'''
import zipfile, glob
Z = f"{DRIVE_PROJ}/results_{TAG}.zip"
files = sorted({f for p in ("*.json", "*.log", "*.done", "*.lock") for f in glob.glob(f"{LOGS}/{p}")})
with zipfile.ZipFile(Z, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(f, os.path.relpath(f, DRIVE_PROJ))
print(len(files), "개 →", Z, f"({os.path.getsize(Z) / 1e6:.2f} MB)")
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("written", sys.argv[1], len(cells), "cells")
