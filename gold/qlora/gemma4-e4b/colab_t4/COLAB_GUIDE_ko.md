# Colab에서 같은 QLoRA 실험 돌리기 (맥 실험과 병렬)

맥(M2, MLX)에서 진행 중인 실험은 **그대로 두고**, 같은 실험을 Google Colab GPU에서 따로 돌리기 위한 안내입니다.
파일은 승인하신 Drive 폴더에 둡니다: https://drive.google.com/drive/folders/1NqrZmoIsWsLycBFNJLq6B7gfJZmZ2Pj2 (폴더 id `1NqrZmoIsWsLycBFNJLq6B7gfJZmZ2Pj2`)

## 0. 먼저 알아 둘 점

- **MLX는 Colab에서 돌아가지 않습니다.** MLX는 애플 칩 전용이라, Colab(리눅스 + NVIDIA GPU)에서는 같은 Gemma 4 E4B instruct 원본을
  `transformers` + `bitsandbytes`(4bit NF4) + `peft`(LoRA)로 학습합니다.
- 그래서 **데이터, fold, 하이퍼파라미터, 판정 토큰 손실, 점수 계산 방식은 맥과 똑같이** 맞췄지만, 계산 방식이 달라
  **숫자가 맥과 똑같지는 않습니다.** 같은 조건의 비교 실험으로 보시면 됩니다(8절).
- 맥에서 돌아가는 학습·채점은 건드리지 않습니다. Colab은 Drive의 자기 폴더에만 씁니다.

### 맥과 맞춘 설정

| 항목 | 맥 (MLX, V=31 + 새 레시피) | Colab |
|---|---|---|
| 모델 | `mlx-community/gemma-4-E4B-it-qat-4bit` | `google/gemma-4-E4B-it` (bf16 원본) → 4bit NF4, double quant |
| LoRA | rank 16, scale 2.0(= alpha 32), dropout 0, 모든 층, q/k/v/o + gate/up/down | r 16, alpha 32, dropout 0, 언어 모델 42개 층의 같은 모듈 |
| 학습 대상 파라미터 | 34.882M | 같은 모듈 258개 → 34.88M (KV 공유 층에는 k/v가 없어 맥과 같은 개수) |
| 길이 / 배치 | max seq 2048, batch 1, 누적 8 (유효 배치 8) | 같음 |
| 학습률 | 2e-5, warmup 뒤 cosine → 0 | 같음 (MLX 스케줄 식을 그대로 계산) |
| warmup | 전체 갱신의 5% (fold_0 3회, fold_1·fold_2 4회) | 같음 |
| 에폭 / 옵티마이저 | 2 에폭, AdamW (weight decay 0.01) | 같음 |
| 저장 / 검증 | 24 iters / 96 iters | 같음 (24 iters 마다 Drive에 저장) |
| 손실 | balanced 판정 손실, 가중 2, offset 4 (true=1847, false=2416) | 같은 식을 PyTorch로 구현 |
| 데이터 순서 | 길이순 정렬 후 에폭마다 시드로 섞음 | 같음 (같은 순서임을 확인) |
| 시드 / fold | seed 0, 1 / fold_0, fold_1, fold_2 | 같음 |
| 점수 | 생성 없이 판정 토큰 확률 p_weak, 마지막 위치 로짓 fp32 | 같음, 출력 파일 형식도 같음 |

iters: fold_0 544, fold_1 656, fold_2 680 (맥 로그와 같음).

## 1. Colab 런타임(GPU) 고르기

| GPU | 메모리 | 예상 시간 (fold 1개, 학습+점수화) | 메모 |
|---|---|---|---|
| T4 (무료) | 16GB | 약 6–12시간 (추정) | 들어갈 가능성은 있지만 빠듯함. 무료는 세션이 끊기기 쉬워 이어하기가 중요. bf16 미지원이라 fp16으로 계산 |
| L4 (Pro) | 24GB | 약 2.5–5시간 (추정) | **권장.** 메모리 여유 있음 |
| A100 (Pro) | 40GB | 약 1.5–3시간 (추정) | 가장 빠르지만 비용이 큼 |

- 이 시간들은 **추정**입니다. 실제 GPU에서 아직 돌려 보지 못했습니다. 노트북 6번 "짧은 시험 실행"(8 iters)의 `sec/iter`로 바로 다시 계산할 수 있습니다:
  학습 시간 ≈ `sec/iter` × iters(fold_0 544 / fold_1 656 / fold_2 680) + 검증 7회 × 검증 시간.
- 메모리 추정: 4bit 가중치 약 5–6GB + LoRA/옵티마이저 약 0.5GB + 활성값(gradient checkpointing 사용). 손실을 계산할 때 출력층(어휘 262,144개)은
  정답 토큰 위치에만 적용해서 메모리를 줄였습니다. 그래도 T4에서 메모리 부족이 나면 L4로 바꾸세요.
- 참고: 맥에서는 fold_0 한 번(학습+점수화)에 5시간 29분, 그중 점수화가 약 26분이었습니다.

## 2. Drive 폴더 구성

승인된 폴더를 **작업 폴더(DRIVE_ROOT)** 로 씁니다. 그 안을 이렇게 구성합니다.

```
<DRIVE_ROOT>/
  data/single_s2048_sample_v2_inf/fold_0/{train.jsonl, valid.jsonl, meta_valid.jsonl}
  data/single_s2048_sample_v2_inf/fold_1/...
  data/single_s2048_sample_v2_inf/fold_2/...
  code/{colab_qlora_lib.py, train_colab.py, score_colab.py, compare_colab.py}
  gemma4_e4b_qlora_colab.ipynb
  COLAB_GUIDE_ko.md
  adapters/   (Colab이 만듦: 체크포인트와 최종 어댑터)
  preds/      (Colab이 만듦: 점수 파일)
  logs/       (Colab이 만듦: 학습 로그, 요약표)
  mac_preds/  (선택: 맥 fp32 점수 파일을 올려 나란히 비교)
```

### 올릴 파일 (박스에 이미 준비된 사본)

데이터는 박스에도 맥과 같은 사본이 있어서, 맥에서 따로 올릴 필요가 없습니다.

| 박스 경로 | Drive 위치 |
|---|---|
| `/workspace/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/fold_0/` | `data/single_s2048_sample_v2_inf/fold_0/` |
| `.../single_s2048_sample_v2_inf/fold_1/` | `data/single_s2048_sample_v2_inf/fold_1/` |
| `.../single_s2048_sample_v2_inf/fold_2/` | `data/single_s2048_sample_v2_inf/fold_2/` |
| `/workspace/colab_qlora/colab_qlora_lib.py` | `code/` |
| `/workspace/colab_qlora/train_colab.py` | `code/` |
| `/workspace/colab_qlora/score_colab.py` | `code/` |
| `/workspace/colab_qlora/compare_colab.py` | `code/` |
| `/workspace/colab_qlora/gemma4_e4b_qlora_colab.ipynb` | 폴더 바로 아래 |
| `/workspace/colab_qlora/COLAB_GUIDE_ko.md` | 폴더 바로 아래 |
| (선택) `/workspace/cv_scores/fp32/*-fp32.jsonl` | `mac_preds/` |

- 각 fold 폴더에서는 `train.jsonl`, `valid.jsonl`, `meta_valid.jsonl` 만 있으면 됩니다(다른 파일이 같이 올라가도 상관없음).
- fold_3, all30, test 파일은 이번 실험에 필요 없습니다.
- 혹시 맥에서 직접 올리고 싶다면 원본 위치는 `/Users/kevin/Documents/gemma4-qlora/khnp-safety-culture/training/gold_bench/sft_data/single_s2048_sample_v2_inf/` 입니다.
  맥에서 복사만 하고, 파일을 바꾸거나 지우지 마세요.

### Colab에서 폴더 경로 찾기

1. 폴더가 **내 드라이브**에 있으면 `/content/drive/MyDrive/<폴더이름>` 입니다.
2. **공유받은 폴더**라면 Colab의 MyDrive에 바로 보이지 않습니다. Drive 웹에서 폴더 오른쪽 클릭 → **정리 → 바로가기 추가 → 내 드라이브**를 하면
   `/content/drive/MyDrive/<폴더이름>` 으로 보입니다.
3. 노트북 1번 셀이 `code/train_colab.py`와 `data/`가 있는 폴더를 자동으로 찾습니다. 못 찾으면 셀 안의 `DRIVE_ROOT = ""`에 경로를 직접 적으면 됩니다.
   (왼쪽 파일 창에서 `drive/MyDrive` 아래 폴더를 오른쪽 클릭 → "경로 복사"로 확인할 수 있습니다.)

## 3. 노트북 실행 순서

Colab에서 Drive 폴더의 `gemma4_e4b_qlora_colab.ipynb`를 엽니다 (Drive에서 파일 오른쪽 클릭 → 연결 앱 → Google Colaboratory).

1. **0. GPU 확인** — 런타임 → 런타임 유형 변경 → L4(또는 T4/A100).
2. **1. Drive 연결 + DRIVE_ROOT** — 권한 허용 창이 뜨면 허용.
3. **2. 데이터 확인** — fold별 줄 수가 기대값과 같은지 확인.
4. **3. HF 로그인** — `google/gemma-4-E4B-it`는 2026-12-16 기준 공개(gated 아님), 라이선스 Apache-2.0입니다. 토큰은 선택이며, 나중에 접근 제한이 생기면
   모델 페이지에서 라이선스 동의 후 토큰이 필요합니다.
5. **4. 패키지 설치** — `transformers==5.25.1`(맥 키트와 같은 버전), `peft==0.22.0`, `bitsandbytes==0.51.0`, `accelerate==1.16.0`.
6. **5. 코드 준비** — Drive의 `code/`를 `/content/colab_code`로 복사.
7. **6. 짧은 시험 실행** — 8 iters만 돌려 메모리와 `sec/iter` 확인. 결과는 별도 이름(`colab_smoketest_`)으로 저장됩니다.
8. **7. 본 학습** — `SEED`, `FOLD`를 정하고 실행.
9. **8. 점수화** — 같은 `SEED`, `FOLD`로 실행.
10. **9. 결과 요약** — AUC, F1@0.5 등을 표로 출력하고 `logs/compare_summary.md`에 저장.

## 4. 학습과 끊김 뒤 이어하기

- 학습 스크립트는 24 iters마다 `adapters/<이름>/ckpt_0000024/`, `ckpt_0000048/` … 에 어댑터와 옵티마이저 상태를 저장합니다.
  임시 폴더에 먼저 쓰고 이름을 바꾸므로, 저장 도중 끊겨도 반쯤 쓰인 체크포인트가 남지 않습니다.
- 옵티마이저 상태는 최근 2개 체크포인트에만 남기고, 이전 체크포인트는 어댑터 가중치만 남깁니다(중간 체크포인트 점수화용).
- **끊기면:** Colab을 다시 열고 1 → 3 → 4 → 5 셀을 실행한 뒤 **7번 학습 셀을 같은 SEED/FOLD로 다시 실행**하세요. 마지막 체크포인트에서 자동으로 이어집니다.
  최대 24 iters만 다시 계산합니다.
- Colab 무료 세션은 최대 약 12시간이고, 오래 조작하지 않으면 더 일찍 끊길 수 있습니다. Pro는 더 길게 쓸 수 있습니다.
- 학습이 끝나면 `adapters/<이름>/DONE`이 생기고, 최종 어댑터가 `adapters/<이름>/adapter_model.safetensors`에 저장됩니다. 다시 실행해도 재학습하지 않습니다.
- 맥과 같이 첫 갱신의 학습률은 0이라 첫 8 iters 동안은 가중치가 바뀌지 않습니다(맥 로그의 `lr=0.000e+00`과 같음).

## 5. 점수화

- fold의 `valid.jsonl`에서 system+user 부분을 프롬프트로 씁니다. 이 프롬프트가 맥 점수화 프롬프트와 같다는 것을 fold_0의 196개 전부에서
  토큰 수(`prompt_tokens`)가 일치하는 것으로 확인했습니다.
- 프롬프트 뒤에 `{"vulnerable": ` 에 해당하는 공통 4토큰을 붙이고, 마지막 위치의 로짓을 fp32로 계산해 true/false 두 토큰만으로 p_weak를 구합니다(맥 `--score-fp32`와 같음).
- 출력: `preds/single_s2048_sample_v2_inf_bal_colab_lr2e5e2s{SEED}-{FOLD}-score-{FOLD}-fp32.jsonl`. 맥 fp32 점수 파일과 같은 구조라 `cv_lib.py`로 바로 읽을 수 있습니다.
- 사건 하나가 끝날 때마다 저장하므로 끊기면 다시 실행할 때 남은 사건부터 합니다.
- `CHECKPOINT = 288`처럼 넣으면 중간 체크포인트로 점수화합니다(보정 확인용).

## 6. 결과 비교

요약표의 정의는 지금까지 보고한 값과 같습니다: AUC(동점 평균 순위), F1@0.5, 최적 임계(micro F1 최대), sd(logit p)(모집단 표준편차), p 범위.

| 비교 기준 | fold_0 | fold_1 | fold_2 |
|---|---|---|---|
| 이전 AUC | 0.8423 | 0.9354 | 0.9384 |
| 맥 seed 1 AUC | 0.8286 | 0.9214 | 0.9436 |
| 맥 seed 0 AUC | 0.8967 | (진행 중) | (예정) |

- 채택 기준도 같게 봅니다: fold마다 sd(logit p) ≥ 1 이고 AUC ≥ 이전 AUC.
- 맥 점수 파일을 `mac_preds/`에 올리면 요약 셀이 맥 결과도 같은 표에 넣습니다. 또는 점수 파일을 내려받아 박스의 `cv_lib.py`로 분석해도 됩니다.

## 7. 결과 파일 내려받기

Drive 웹에서 `preds/`의 jsonl 파일을 내려받거나, 노트북에서 바로 확인하면 됩니다. 파일 이름에 `colab_`이 들어 있어 맥 파일과 섞이지 않습니다.

## 8. 맥(MLX)과 달라서 숫자가 똑같지 않은 이유

1. **양자화 방식:** 맥은 QAT(양자화를 고려해 학습된) 4bit 가중치, Colab은 bf16 원본을 NF4로 양자화(double quant). 시작 가중치 자체가 조금 다릅니다.
2. **연산 정밀도:** 맥은 bf16 계산. Colab은 L4/A100이면 bf16, T4면 fp16(+GradScaler)입니다.
3. **옵티마이저:** MLX AdamW는 기본이 bias correction 없음, PyTorch AdamW는 bias correction 있음. 초반 갱신 크기가 조금 다릅니다.
4. **LoRA 초기값·난수:** 초기화 방식과 난수 생성기가 달라 같은 시드라도 같은 초기값이 아닙니다.
5. **커널 차이:** attention 구현, 누적 순서 등 수치 차이가 학습 내내 쌓입니다.
6. 점수화의 fp32 계산도 마지막 은닉 상태의 정밀도 차이만큼 조금 다를 수 있습니다.

따라서 "Colab에서도 순위(AUC)가 기준을 넘는가", "sd(logit p)가 1 이상인가"처럼 **경향**을 비교하는 용도로 쓰세요.

## 9. 맥 실험은 그대로

- 맥에서 돌고 있는 seed 0 fold_1 학습과 이후 일정은 바꾸지 않습니다.
- Colab 작업은 Drive의 승인된 폴더 안에서만 파일을 만들고, 맥 파일이나 GitHub에는 손대지 않습니다.

## 10. 아직 확인하지 못한 부분

- 실제 Colab GPU에서 모델 로드, 4bit 양자화, 학습 속도, 메모리는 아직 실행해 보지 못했습니다(박스에는 GPU가 없음). 6번 시험 실행으로 먼저 확인하세요.
- 박스에서는 CPU로 작은 무작위 Gemma 4 모델을 써서 손실 식, 데이터 순서, 학습률 스케줄, 체크포인트 저장/복원, 점수 계산, 요약 지표를 확인했습니다.
