import nbformat as nbf
nb = nbf.v4.new_notebook()
C = []
def md(s): C.append(nbf.v4.new_markdown_cell(s.strip("\n")))
def code(s): C.append(nbf.v4.new_code_cell(s.strip("\n")))

md(r"""
# Gemma 4 E4B QLoRA — Colab 병렬 실험 (맥 MLX 실험과 같은 설정)

맥에서 돌리는 §SEED=… LR=2e-5 EPOCHS=2 RUN_TAG=lr2e5e2s… SPLIT=fold_k V=31 ./run.sh all§ 과 **같은 데이터·같은 하이퍼파라미터·같은 판정 손실**로
Colab GPU에서 QLoRA 학습 → 점수화(fp32) → 요약을 합니다. 맥 실험은 전혀 건드리지 않습니다.

- 모델: §google/gemma-4-E4B-it§ 를 bitsandbytes 4bit NF4 로 읽고 PEFT LoRA(r=16, alpha=32, dropout 0)를 언어 모델 42개 층의 q/k/v/o·gate/up/down 에 붙입니다.
- 결과 이름: §single_s2048_sample_v2_inf_bal_colab_lr2e5e2s{SEED}-{FOLD}§
- 점수 파일: §preds/single_s2048_sample_v2_inf_bal_colab_lr2e5e2s{SEED}-{FOLD}-score-{FOLD}-fp32.jsonl§ (맥 fp32 점수 파일과 같은 형식)

**사용법:** 위에서부터 셀을 하나씩 실행하세요. 학습 셀은 끊기면 다시 실행하면 마지막 체크포인트(24 iters 마다 Drive 저장)에서 이어집니다.
""")

md("## 0. GPU 확인\n런타임 → 런타임 유형 변경 → GPU(T4 / L4 / A100) 선택 후 실행.")
code(r"""
!nvidia-smi
""")

md(r"""
## 1. Google Drive 연결 + 작업 폴더(DRIVE_ROOT) 찾기

승인된 Drive 폴더: https://drive.google.com/drive/folders/1NqrZmoIsWsLycBFNJLq6B7gfJZmZ2Pj2 (폴더 id §1NqrZmoIsWsLycBFNJLq6B7gfJZmZ2Pj2§)

- 이 폴더가 **내 드라이브**에 있으면 보통 §/content/drive/MyDrive/<폴더이름>§ 에 보입니다.
- 다른 사람이 공유해 준 폴더라면 Colab 의 §MyDrive§ 에는 바로 안 보입니다. Drive 웹에서 그 폴더를 오른쪽 클릭 → **정리 → 바로가기 추가 → 내 드라이브** 를 하면 §/content/drive/MyDrive/<폴더이름>§ 으로 보입니다.
- 아래 셀은 먼저 기본 경로 §/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora§ 를 확인하고, 없으면 §MyDrive§ 아래에서 깊이 5까지 §code/train_colab.py§ 와 §data/single_s2048_sample_v2_inf/§ 가 들어 있는 폴더를 자동으로 찾습니다. 못 찾으면 §DRIVE_ROOT = "/content/drive/MyDrive/<폴더 경로>"§ 처럼 직접 적어 다시 실행하세요.
""")
code(r"""
from google.colab import drive
drive.mount('/content/drive')

DRIVE_ROOT = ""   # 자동으로 못 찾으면 여기에 경로를 적으세요. 예: "/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora"
KNOWN_ROOT = "/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora"   # 승인된 작업 폴더 (기본값)
MAX_DEPTH = 5     # MyDrive 아래로 찾을 깊이

from pathlib import Path

def _looks_like_root(p: Path) -> bool:
    return (p / "code" / "train_colab.py").exists() and (p / "data" / "single_s2048_sample_v2_inf").exists()

def _search(base: Path, max_depth: int):
    # base 아래 max_depth 단계까지 작업 폴더 후보를 찾습니다(찾은 폴더 안으로는 더 들어가지 않음).
    found = []
    stack = [(base, 0)]
    while stack:
        d, depth = stack.pop()
        if _looks_like_root(d):
            found.append(d)
            continue
        if depth >= max_depth:
            continue
        try:
            kids = sorted(x for x in d.iterdir() if x.is_dir() and not x.is_symlink() and not x.name.startswith("."))
        except OSError:
            continue
        stack.extend((k, depth + 1) for k in reversed(kids))
    return found

if not DRIVE_ROOT:
    if _looks_like_root(Path(KNOWN_ROOT)):
        DRIVE_ROOT = KNOWN_ROOT
        print("기본 경로 사용:", DRIVE_ROOT)
    else:
        cands = []
        for base in [Path("/content/drive/MyDrive"), Path("/content/drive/Shareddrives")]:
            if base.exists():
                cands.extend(_search(base, MAX_DEPTH))
        cands = list(dict.fromkeys(cands))
        print("찾은 후보:", [str(c) for c in cands])
        if len(cands) == 1:
            DRIVE_ROOT = str(cands[0])
        elif len(cands) > 1:
            DRIVE_ROOT = str(cands[0]); print("후보가 여러 개라 첫 번째를 씁니다. 다르면 DRIVE_ROOT 를 직접 적으세요.")

assert DRIVE_ROOT and _looks_like_root(Path(DRIVE_ROOT)), "DRIVE_ROOT 를 찾지 못했습니다. 위 설명대로 바로가기를 추가하거나 경로를 직접 적으세요."
print("DRIVE_ROOT =", DRIVE_ROOT)
for sub in ["data", "code", "adapters", "preds", "logs"]:
    print(f"  {sub:9s}", "있음" if (Path(DRIVE_ROOT) / sub).exists() else "없음")
for sub in ["adapters", "preds", "logs"]:
    (Path(DRIVE_ROOT) / sub).mkdir(exist_ok=True)
""")

md(r"""
## 2. 데이터 확인
§data/single_s2048_sample_v2_inf/fold_0|fold_1|fold_2§ 안에 §train.jsonl§, §valid.jsonl§, §meta_valid.jsonl§ 이 있어야 합니다.
기대 줄 수: fold_0 train 269 / valid 196, fold_1 327 / 195, fold_2 340 / 172.
""")
code(r"""
from pathlib import Path
exp = {"fold_0": (269, 196), "fold_1": (327, 195), "fold_2": (340, 172)}
ok = True
for f, (nt, nv) in exp.items():
    d = Path(DRIVE_ROOT) / "data" / "single_s2048_sample_v2_inf" / f
    cnt = {}
    for fn in ["train.jsonl", "valid.jsonl", "meta_valid.jsonl"]:
        p = d / fn
        cnt[fn] = sum(1 for l in open(p, encoding="utf-8") if l.strip()) if p.exists() else None
    good = cnt["train.jsonl"] == nt and cnt["valid.jsonl"] == nv and cnt["meta_valid.jsonl"] == nv
    ok &= good
    print(f, cnt, "OK" if good else "확인 필요")
print("데이터 OK" if ok else "데이터가 빠졌거나 줄 수가 다릅니다. 업로드를 다시 확인하세요.")
""")

md(r"""
## 3. 패키지 설치 (버전 고정)
Colab 의 torch 는 그대로 두고 transformers / peft / bitsandbytes / accelerate 만 고정 버전으로 설치합니다.

- **이 셀은 huggingface_hub / transformers 를 불러오는 다른 셀(HF 로그인 등)보다 먼저 실행하세요.** 먼저 불러온 뒤 설치하면 커널에 이전 버전과 새 버전이 섞여 `ImportError: cannot import name 'EgressLimitError' from 'huggingface_hub.errors'` 같은 오류가 날 수 있습니다.
- `datasets ... requires huggingface-hub<2.0` pip 경고는 무시해도 됩니다(datasets 는 쓰지 않음).
- import 오류가 나면 런타임 → 세션 다시 시작 후, 이 셀을 HF 로그인보다 먼저 실행하세요.
""")
code(r"""
%pip install -q "transformers==5.25.1" "peft==0.22.0" "bitsandbytes==0.51.0" "accelerate==1.16.0"
import torch, transformers, peft, bitsandbytes, accelerate
print("torch", torch.__version__, "| transformers", transformers.__version__, "| peft", peft.__version__,
      "| bitsandbytes", bitsandbytes.__version__, "| accelerate", accelerate.__version__)
""")

md(r"""
## 4. Hugging Face 로그인 (선택)
§google/gemma-4-E4B-it§ 는 2026-12-16 기준 공개(gated 아님) 저장소이고 라이선스는 Apache-2.0 입니다.
그래도 토큰을 넣어 두면 다운로드 제한에 덜 걸립니다. 나중에 gated 로 바뀌면 모델 페이지에서 라이선스 동의 후 토큰이 꼭 필요합니다.
이 셀은 **3번 패키지 설치 뒤에** 실행합니다. 건너뛰어도 됩니다.

1. https://huggingface.co/settings/tokens 에서 **Read** 토큰을 만듭니다.
2. Colab 왼쪽 열쇠(보안 비밀) 아이콘 → 새 보안 비밀 이름 §HF_TOKEN§, 값에 토큰 → **노트북 액세스** 켜기.
3. 아래 셀 실행. 보안 비밀이 없으면 입력창이 뜨고, 비워 두고 Enter 해도 공개 모델이면 진행됩니다.
""")
code(r"""
import os
tok = None
try:
    from google.colab import userdata
    tok = userdata.get("HF_TOKEN")
except Exception:
    tok = None
# 선택 셀: 보안 비밀이 없어도 입력창을 띄우지 않고 넘어갑니다.
if tok:
    os.environ["HF_TOKEN"] = tok
    try:
        from huggingface_hub import login
        login(token=tok, add_to_git_credential=False)
        print("HF 로그인 완료")
    except Exception as e:
        print("HF 로그인 실패(토큰은 환경 변수에 넣음, 공개 모델이면 계속 진행):", repr(e))
else:
    print("HF_TOKEN 보안 비밀이 없어 토큰 없이 진행합니다(선택 셀).")
""")

md(r"""
## 5. 코드 준비
Drive 의 §code/§ 폴더에 있는 스크립트를 Colab 로컬 디스크(§/content/colab_code§)로 복사해 실행합니다.
""")
code(r"""
import shutil
from pathlib import Path
SRC = Path(DRIVE_ROOT) / "code"
DST = Path("/content/colab_code")
DST.mkdir(exist_ok=True)
for fn in ["colab_qlora_lib.py", "train_colab.py", "score_colab.py", "compare_colab.py"]:
    shutil.copy(SRC / fn, DST / fn)
    print("복사:", fn)
%cd /content/colab_code
""")

md(r"""
## 6. 짧은 시험 실행 (권장, 몇 분)
seed 0 / fold_0 으로 8 iters 만 학습해 메모리·속도를 확인합니다. 결과는 §adapters/…colab_smoketest_s0-fold_0§ 에 따로 저장되어 본 실험과 섞이지 않습니다.
로그의 §sec/iter§ 와 §peak_mem§ 을 보세요. **메모리 부족(CUDA out of memory)** 이 나면 더 큰 GPU(L4/A100)로 바꾸세요.
""")
code(r"""
!python train_colab.py --root "{DRIVE_ROOT}" --fold fold_0 --seed 0 --tag-prefix colab_smoketest_ --max-iters 8
""")

md(r"""
## 7. 본 학습
§SEED§ 와 §FOLD§ 를 바꿔 실행합니다. 순서는 맥과 같게 seed 0 의 fold_0 → fold_1 → fold_2, 그다음 seed 1 을 권장합니다(원하는 조합만 해도 됨).

- 24 iters 마다 §adapters/<이름>/ckpt_0000024/§ … 에 어댑터 + 옵티마이저 상태를 Drive 에 저장합니다.
- 96 iters 마다 검증 손실을 계산합니다(맥 로그의 §val_loss§ 와 같은 정의).
- **끊겼을 때:** 런타임을 다시 연결하고 1 → 3(패키지 설치) → 4(HF 로그인, 선택) → 5 셀을 실행한 뒤 **같은 학습 셀을 다시 실행**하면 마지막 체크포인트에서 이어집니다.
- 이미 끝난 실행은 §DONE§ 표시가 있어 다시 실행해도 다시 학습하지 않습니다.
""")
code(r"""
SEED = 0
FOLD = "fold_0"   # fold_0 | fold_1 | fold_2
!python train_colab.py --root "{DRIVE_ROOT}" --fold {FOLD} --seed {SEED}
""")

md("## 8. 점수화 (fp32)\n학습이 끝난 같은 §SEED§/§FOLD§ 로 실행합니다. 사건 단위로 저장되므로 끊기면 다시 실행하면 남은 사건부터 합니다. §CHECKPOINT§ 에 288 같은 값을 넣으면 중간 체크포인트로 점수화합니다.")
code(r"""
CHECKPOINT = 0   # 0 = 최종 어댑터
ck = f"--checkpoint {CHECKPOINT}" if CHECKPOINT else ""
!python score_colab.py --root "{DRIVE_ROOT}" --fold {FOLD} --seed {SEED} {ck}
""")

md(r"""
## 9. 결과 요약
Drive §preds/§ 에 있는 Colab 점수 파일을 모두 모아 AUC, F1@0.5, 최적 임계, sd(logit p) 를 계산합니다.
맥 점수 파일을 §mac_preds/§ 에 올려 두면 나란히 비교합니다(선택).
기준: fold 마다 sd(logit p) ≥ 1 이고 AUC ≥ 이전 AUC (fold_0 0.8423 / fold_1 0.9354 / fold_2 0.9384).
""")
code(r"""
from pathlib import Path
mac = Path(DRIVE_ROOT) / "mac_preds"
extra = f'--mac-preds "{mac}"' if mac.exists() else ""
!python compare_colab.py --root "{DRIVE_ROOT}" {extra}
""")

md("## 10. 진행 상황 보기\n학습 로그는 §logs/train_<이름>.log§ 에 계속 추가됩니다.")
code(r"""
!ls -la "{DRIVE_ROOT}/adapters" "{DRIVE_ROOT}/preds"
!tail -n 15 "{DRIVE_ROOT}/logs/train_single_s2048_sample_v2_inf_bal_colab_lr2e5e2s{SEED}-{FOLD}.log"
""")

nb["cells"] = C
for c in nb["cells"]:
    if c["cell_type"] == "markdown":
        c["source"] = c["source"].replace("§", chr(96))
nb["metadata"] = {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "L4"},
                  "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}}
nbf.validate(nb)
nbf.write(nb, "/workspace/colab_qlora/gemma4_e4b_qlora_colab.ipynb")
print("cells", len(C))
