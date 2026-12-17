# Colab 병렬 실험 기록: Gemma 4 E4B QLoRA (계획 대비 결과, 누적)

맥(M2, MLX) 실험과 같은 QLoRA 실험을 Google Colab GPU에서 병렬로 돌리는 작업의 **계획 대비 결과를 누적으로** 적습니다. 단계가 끝날 때마다 3절 계획 표의 상태·결과를 고치고, 4절 누적 로그 끝에 새 항목을 덧붙입니다.

- 맥 실험 기록: [results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md](results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md)
- Colab 안내서: `COLAB_GUIDE_ko.md` (Drive 작업 폴더에 있음)
- Drive 작업 폴더: 내 드라이브/02_Dev/sLLM/gemma-qlora — https://drive.google.com/drive/folders/1NqrZmoIsWsLycBFNJLq6B7gfJZmZ2Pj2
- 표시: **[확인]** 파일·로그 / **[실측]** 실행 측정 / **[추정]** 어림 / **[미확인]** 아직 없음. 시각은 모두 KST.

## 1. 목적

- 맥에서 쓰는 설정을 Colab(CUDA)에서 다시 돌려, 결과가 같은 경향을 보이는지 확인합니다.
  - 설정: V=31 프로파일, `LR=2e-5`, 2에폭, balanced 판정 손실(가중 2, offset 4), LoRA r16(alpha 32) 모든 층, max seq 2048, 유효 배치 8, 저장 24 iters / 검증 96 iters.
  - 대상: seed 0, 1 × fold_0, fold_1, fold_2 (iters: fold_0 544, fold_1 656, fold_2 680).
- 비교 지표는 맥과 같습니다: AUC, F1@0.5, 최적 임계, sd(logit p). 채택 기준도 같습니다: fold마다 sd(logit p) ≥ 1 이고 AUC ≥ 사전 AUC.
- 사전 AUC: fold_0 **0.8423**, fold_1 **0.9354**, fold_2 **0.9384**.
- 맥 비교 기준(새 설정, fp32):

| 맥 | fold_0 | fold_1 | fold_2 |
|---|---|---|---|
| seed 1 AUC | 0.8286 | 0.9214 | 0.9436 |
| seed 1 F1@0.5 | 0.691 | 0.506 | 0.700 |
| seed 0 AUC | 0.8967 | (재실행 예정, 7절 참고) | (예정) |
| seed 0 F1@0.5 | 0.740 | (재실행 예정) | (예정) |

- 맥 실험은 그대로 둡니다. Colab은 Drive의 자기 폴더에만 씁니다.

## 2. 맥 대비 차이

데이터, fold, 하이퍼파라미터, 판정 토큰 손실, 점수 계산 방식은 맥과 같게 맞췄습니다. 아래 차이 때문에 **숫자가 맥과 똑같지는 않으므로**, 같은 조건의 비교 실험으로 보고 경향을 비교합니다.

| 항목 | 맥 (MLX) | Colab (CUDA) |
|---|---|---|
| 모델 / 양자화 | `mlx-community/gemma-4-E4B-it-qat-4bit` (QAT 4bit) | `google/gemma-4-E4B-it` (bf16 원본) → bitsandbytes 4bit NF4, double quant |
| 연산 정밀도 | bf16 | T4는 bf16 미지원 → **fp16** (+GradScaler). L4/A100이면 bf16 |
| 옵티마이저 | MLX AdamW, 기본 bias correction 없음 | PyTorch AdamW, bias correction 있음 (초반 갱신 크기가 조금 다름) |
| LoRA 초기값·난수 | MLX 초기화 | 초기화 방식과 난수 생성기가 달라 같은 시드라도 같은 초기값이 아님 |
| warmup | 전체 갱신의 5%: fold_0 3회, fold_1·fold_2 4회 | 같음 (MLX 스케줄 식을 그대로 계산) |
| 커널 | MLX | attention 구현, 누적 순서 등 수치 차이가 쌓임 |

## 3. 계획 대비 결과

| 단계 | 계획 | 상태 | 결과 | 일시 (KST) |
|---|---|---|---|---|
| S1 | Colab 키트 작성, 박스 CPU 검증 | 완료 | 손실 일치 ≤ 1.1e-5, 데이터 순서 정확히 일치, 학습률 스케줄 차이 ≤ 2e-12, LoRA 34.88M 파라미터 일치. 지표 재현: 맥 s0 fold_0 AUC 0.8967 | 2026-12-16 19:22 |
| S2 | Drive 업로드 | 완료 | 25개 파일. 내 드라이브/02_Dev/sLLM/gemma-qlora | 2026-12-16 19:24 |
| S3 | Colab 런타임(GPU) 준비 | 완료 | Tesla T4 15GB (무료). 권장한 L4가 아님 | 2026-12-16 19:30 |
| S4 | Drive 연결, 작업 폴더(DRIVE_ROOT) 지정 | 완료 | 자동 찾기가 실패해 `DRIVE_ROOT=/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 직접 지정 → 이슈 I1 | 2026-12-16 19:35 |
| S5 | 데이터 확인 | 완료 | train/valid/meta_valid: fold_0 269/196/196, fold_1 327/195/195, fold_2 340/172/172. gold·맥과 일치 | 2026-12-16 19:35 |
| S5b | 환경 준비 (HF 로그인, 패키지 설치) | 완료 | HF 로그인 완료(19:38). 패키지 설치 뒤 import 실패: `huggingface_hub` 버전 섞임 → 이슈 I3. 세션 다시 시작 후 설치 셀을 먼저 실행해 해결, 19:43 버전 출력 정상 | 2026-12-16 19:38–19:43 |
| S6 | 8-iter 시험 실행 (메모리, sec/iter) | 완료 | 1차: T4에서 CUDA OOM. `prepare_model_for_kbit_training`이 `embed_tokens_per_layer`(5.25GiB bf16)를 fp32 10.50GiB로 바꾸려다 실패(이미 9.95GiB 할당) → 이슈 I4. 20:12 메모리 절약 수정 적용, Drive `code/` 3개 파일 교체. **2차 성공**(20:12:56–20:19:36): 로드 후 GPU 3.16GiB, LoRA 후 3.29GiB, peak_mem 9.30GB, sec/iter 5.10, 학습 파라미터 34.882M / LoRA 258개. lr_scheduler 경고 → 이슈 I5 | 2026-12-16 19:43–20:20 |
| S7 | 본 학습 (seed × fold) | 진행 중 (구 베이스 seed 0 fold_0, QAT seed 0 fold_0 완료) | QAT 베이스 seed 0 fold_0 (colab_qat_lr2e5e2): T4에서 학습 약 85분(2026-12-17 19:19–20:44). val_loss iter0 4.7548 → 96 3.5642 → 192 3.4818 → **288 2.9062(최저)** → 384 3.0146 → 480 3.0397. 구 베이스 seed 0 fold_0: T4에서 학습 82분(2026-12-16 20:21–21:43). val_loss iter0 7.8689 → 96 4.5435 → 192 3.8331 → **288 3.3603(최저)** → 384 3.5679 → 480 3.6595. 나머지 seed × fold는 대기 | 2026-12-17 19:19–20:44 (구 베이스 2026-12-16 20:21–21:43) |
| S8 | 점수화 (fp32) | 진행 중 (구 베이스 seed 0 fold_0, QAT seed 0 fold_0 완료) | QAT seed 0 fold_0 최종 어댑터 점수화: 8사건 약 5.2분(사건당 31.5–45.2초), 196속성 모두 parse_ok, 0.5 이상 예측 49. 구 베이스 seed 0 fold_0 최종 어댑터 점수화: 8사건 약 5분(사건당 29.9–45.2초), 196속성 모두 parse_ok, prompt_tokens 196/196 맥과 일치 | 2026-12-17 20:44–20:46 (구 베이스 2026-12-16 21:43 이후, 약 5분) |
| S9 | 맥 결과와 비교 | 진행 중 (QAT seed 0 fold_0 비교) | **QAT Colab s0 fold_0: AUC 0.8606, F1@0.5 0.6667, sd 1.982 → 기준(AUC ≥ 이전 0.8423, sd ≥ 1) 통과.** 맥 s0(R26) AUC 0.8967, 맥 s1 AUC 0.8286. 구 베이스 Colab s0 fold_0: AUC 0.8410, F1@0.5 0.6275, sd 1.945 → 기준(AUC ≥ 이전 0.8423, sd ≥ 1) **미달**(AUC 0.0013 부족). 맥 s0(R26) AUC 0.8967 / F1 0.7395, 맥 s1 AUC 0.8286 / F1 0.6912 | 2026-12-17 21:57 (구 베이스 2026-12-16 22:05) |

## 4. 누적 로그

### 2026-12-16

- **19:22 S1 키트 작성·CPU 검증 완료.** 박스에는 GPU가 없어 CPU에서 작은 무작위 Gemma 4 모델로 확인했습니다. 손실 식 일치 ≤ 1.1e-5, 데이터 순서 정확히 일치, 학습률 스케줄 차이 ≤ 2e-12, LoRA 학습 파라미터 34.88M로 맥과 일치. 요약 지표도 맥 점수 파일에서 s0 fold_0 AUC 0.8967을 그대로 재현했습니다.
- **19:24 S2 Drive 업로드 완료.** 25개 파일을 승인된 폴더(내 드라이브/02_Dev/sLLM/gemma-qlora)에 올렸습니다.
- **19:30 S3 런타임 확인.** 배정된 GPU는 Tesla T4 15GB(무료)입니다. 안내서의 권장은 L4였습니다. T4는 fp16으로 계산하고, 무료 세션은 끊기기 쉬워 체크포인트에서 이어하기가 중요합니다.
- **19:35 S4 Drive 경로.** 노트북 1번 셀의 자동 찾기가 작업 폴더를 찾지 못해, `DRIVE_ROOT=/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 직접 넣었습니다(이슈 I1).
- **19:35 S5 데이터 확인 완료.** fold_0 269/196/196, fold_1 327/195/195, fold_2 340/172/172 (train/valid/meta_valid). gold와 맥 데이터와 일치합니다.
- **19:38 HF 로그인 셀 실행 완료.** Colab 보안 비밀(Secrets)의 `HF_TOKEN`을 사용했습니다. "env HF_TOKEN already active" 경고가 있었지만 문제없습니다. Colab Python은 3.13입니다.
- **19:40 패키지 설치 셀 실패.** `transformers==5.25.1`, `peft==0.22.0`, `bitsandbytes==0.51.0`, `accelerate==1.16.0`을 설치한 뒤 import에서 `ImportError: cannot import name 'EgressLimitError' from 'huggingface_hub.errors'`가 났습니다.
  - 원인: 설치 과정에서 `huggingface_hub`가 2.7.0으로 올라갔는데, 앞선 HF 로그인 셀이 이전 버전을 이미 커널에 불러와 둔 상태였습니다. 그래서 커널 안에 이전 버전과 새 버전이 섞였습니다.
  - pip 경고 `datasets 5.0.1 requires huggingface-hub<2.0`: datasets는 쓰지 않으므로 문제없습니다.
  - 우회 방법: 런타임 → 세션 다시 시작 → Drive 연결과 DRIVE_ROOT 셀 다시 실행 → HF 로그인 셀은 건너뛰고 → 설치 셀을 먼저 실행.
  - 이슈 I3으로 등록. 다음: 우회 방법으로 환경 준비를 마치고 S6 8-iter 시험 실행.
- **19:41 노트북 수정(박스에서만).** `make_nb.py`를 고쳐 `gemma4_e4b_qlora_colab.ipynb`를 다시 만들었습니다.
  - 패키지 설치 셀을 HF 로그인보다 앞으로 옮기고(3번 설치, 4번 로그인), 로그인 셀은 선택으로 바꿨습니다(보안 비밀이 없으면 입력창 없이 넘어감, 로그인 실패해도 계속).
  - DRIVE_ROOT는 기본 경로 `/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 먼저 확인하고, 없으면 `MyDrive` 아래 깊이 5까지 찾습니다.
  - JSON 검증과 코드 셀 문법 확인을 통과했습니다.
  - Drive에는 올리지 않았습니다. 사용자가 Colab에서 Drive 사본을 열어 두고 있어, 덮어쓰면 편집 내용이 사라질 수 있기 때문입니다.
- **19:43 S5b 해결.** 세션을 다시 시작한 뒤 설치 셀을 먼저 실행하자 import가 되고 버전 출력이 정상으로 나왔습니다(이슈 I3 우회 성공).
- **19:43–19:48 S6 8-iter 시험 실행 1차: 실패 (CUDA OOM).** T4(VRAM 14.6GiB)에서 모델을 받은 뒤 LoRA를 붙이는 단계에서 멈췄습니다.
  - 오류: `torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 10.50 GiB` (11,274,289,152 bytes). 이때 PyTorch가 9.95GiB를 이미 쓰고 있었습니다.
  - 위치: `peft`의 `prepare_model_for_kbit_training`이 `embed_tokens_per_layer`(5.25GiB bf16)를 fp32(10.50GiB)로 바꾸려 했습니다.
  - 이슈 I4로 등록.
- **20:12 메모리 절약 수정.**
  - `prepare_model_for_kbit_training`을 빼고, 기본 모델은 얼린 채 gradient checkpointing(`use_reentrant=False`)과 `enable_input_require_grads`를 쓰고, LoRA 가중치만 fp32로 둡니다.
  - 학습에 쓰지 않는 vision/audio tower와 `embed_vision`/`embed_audio`를 지웁니다(약 0.89GiB).
  - VRAM이 20GiB보다 작으면 `embed_tokens_per_layer`를 CPU에 두고 hook으로 조회합니다(5.25GiB 절약).
  - `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`를 설정하고, `[mem]` 메모리 분석 출력을 추가했습니다.
  - 점수화도 같은 모델 로더를 씁니다.
  - 박스 CPU 소형 모델 검증: 손실, LoRA 가중치, 점수 logits가 기존 경로와 차이 0. LoRA는 258개 모듈, 34.882M 파라미터로 그대로입니다.
  - Drive `code/`의 3개 파일을 제자리에서 바꿨습니다: `colab_qlora_lib.py` 19242 bytes, `train_colab.py` 10711 bytes, `score_colab.py` 6311 bytes.
  - 예상 T4 메모리 [추정, 미측정]: 로드 후 가중치 3.3–4.0GiB, 로드 중 최대 약 10GiB.
- **20:12:56–20:19:36 S6 8-iter 시험 실행 2차: 성공.** Colab 로그 시각 11:12:56–11:19:36 UTC를 KST로 바꿨습니다.
  - 텍스트 전용: `vision_tower`, `audio_tower`, `embed_vision`, `embed_audio`를 지웠습니다.
  - `embed_tokens_per_layer`를 CPU에 두었습니다(5.25GiB, fp16).
  - 메모리: 로드 후 GPU allocated 3.16GiB(파라미터 cuda 3.10GiB / cpu 5.25GiB), LoRA를 붙인 뒤 3.29GiB.
  - 학습 파라미터 34.882M, LoRA 모듈 258개, 계산 정밀도 fp16. 맥과 같은 개수입니다.
  - iter 0: val_loss 7.8689, val_time 267.8초(검증 196개), peak_mem 9.30GB.
  - iter 8: train_loss 5.6290, lr 6.667e-06, sec/iter 5.10, peak_mem 9.30GB.
  - 경고: `lr_scheduler.step()` before `optimizer.step()`. fp16 GradScaler가 첫 갱신을 overflow로 건너뛰었을 때 나옵니다. 로그의 lr 값은 계획과 같습니다. 이슈 I5(경미).
  - I4(OOM)는 해결로 표시합니다.
- **시간 추정 갱신 [추정]:** T4에서 fold 1개 ≈ 학습 544 × 5.1초 ≈ 46분 + 검증 약 5–6회 × 4.5분 ≈ 25분 + 점수화 약 10분 ≈ **1.5시간**. 처음 추정(6–12시간)보다 훨씬 짧습니다.
- 다음: S7 seed 0 fold_0 본 학습(사용자 실행 예정).

- **20:21–21:43 S7 seed 0 fold_0 본 학습 완료 (T4, 82분).**
  - val_loss: iter 0 7.8689, 96 4.5435, 192 3.8331, **288 3.3603(최저)**, 384 3.5679, 480 3.6595. 288 이후 검증 손실이 다시 올라갔습니다.
  - S6 측정값으로 잡은 추정(학습+검증 약 1.2시간)과 비슷합니다.
- **S8 seed 0 fold_0 점수화 완료 (최종 어댑터, fp32, 8사건 약 5분).**
  - 로드 후 메모리: `embed_tokens_per_layer` CPU 5.25GiB(fp16), GPU allocated 3.16GiB(cuda 파라미터 3.10GiB). 비전·오디오 부분 제거 확인.
  - 점수 파일: `preds/single_s2048_sample_v2_inf_bal_colab_lr2e5e2s0-fold_0-score-fold_0-fp32.jsonl` (8사건, 196속성).
- **S9 seed 0 fold_0 비교 (박스에서 `colab_qlora_lib.summarize` / `compare_colab.py`, 라벨은 fold_0 `meta_valid.jsonl`).**

| 실행 | 속성 | 취약 | AUC | F1@0.5 | P | R | 최적 F1 @ 임계 | sd logit p | p 범위 | 0.5 이상 예측 | 기준(AUC ≥ 0.8423, sd ≥ 1) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Colab s0 fold_0 | 196 | 62 | 0.8410 | 0.6275 | 0.800 | 0.516 | 0.7107 @ 0.348 | 1.945 | 0.0116–0.9975 | 40 | 미달 |
| 맥 s0 fold_0 (R26) | 196 | 62 | 0.8967 | 0.7395 | 0.772 | 0.710 | 0.7619 @ 0.078 | 8.147 | 0.0000–0.9998 | 57 | 통과 |
| 맥 s1 fold_0 | 196 | 62 | 0.8286 | 0.6912 | 0.635 | 0.758 | 0.6912 @ 0.502 | 1.184 | 0.0042–0.6631 | 74 | 미달 |

  - Colab s0는 이전 AUC 0.8423보다 0.0013 낮아 기준 미달입니다. sd는 1.945로 기준을 넘습니다. 맥 s0보다 AUC −0.056, F1@0.5 −0.112이고, 맥 s1보다는 AUC +0.012, F1@0.5 −0.064입니다.
  - 0.5 기준 예측: TP 32 / FP 8 / FN 30 (맥 s0: TP 44 / FP 13 / FN 18). 재현율(0.516)이 낮습니다.
  - 속성 단위 일치(같은 196개 속성, (case_id, attribute)로 맞춤):

| 비교 | Pearson(logit p) | Spearman(logit p) | 0.5 판정 일치율 | Pearson(p) |
|---|---|---|---|---|
| Colab s0 vs 맥 s0 | 0.801 | 0.815 | 0.852 (167/196) | 0.748 |
| Colab s0 vs 맥 s1 | 0.654 | 0.814 | 0.796 (156/196) | 0.713 |
| 맥 s0 vs 맥 s1 (참고) | 0.761 | 0.910 | 0.903 | — |

  - 해석: 같은 seed 0인데도 Colab과 맥의 순위 상관(Spearman 0.815)이 맥 seed끼리(0.910)보다 낮습니다. Colab 결과의 점수 퍼짐(sd 1.945)은 맥 s0(8.147)보다 훨씬 작고 맥 s1(1.184)에 가깝습니다. 원인 후보는 T4 fp16 계산, 기본 모델 차이(Colab `google/gemma-4-E4B-it` NF4 vs 맥 QAT 4bit), I5(첫 갱신 건너뜀), 검증 손실이 288 이후 오른 점입니다. 아직 원인을 가리지 않았습니다.
- 다음: 나머지 seed × fold 학습·점수화, 원인 확인.

- **23:20 I5 수정과 기반 모델 변경 (다음 fold 전에 맥과 더 맞추기, 사용자 승인).**
  - **I5 수정 (`train_colab.py`):** fp16 GradScaler가 overflow로 optimizer 갱신을 건너뛰면(갱신 전후로 `scaler.get_scale()`이 줄어듦) 학습률 스케줄러도 진행하지 않습니다. 단, 건너뛴 갱신의 lr이 0이면 스케줄러를 진행합니다.
    - 이유: 맥 스케줄은 첫 갱신(u=0)의 lr이 0입니다(warmup: lr × u/warm). lr 0 갱신은 맥에서도 가중치를 바꾸지 않으므로, 첫 갱신이 건너뛰어져도 스케줄러를 진행하는 편이 맥과 같습니다. 여기서 스케줄러를 멈추면 다음 갱신이 lr 0으로 한 번 더 낭비되고 이후 스케줄이 한 칸씩 밀립니다.
    - 건너뛴 갱신은 로그에 `[scaler] iter ... 갱신 건너뜀`으로 남고, 학습이 끝나면 `[scaler] 건너뛴 갱신 N회`를 남깁니다.
    - GradScaler `init_scale`은 기본값 65536을 그대로 둡니다. 첫 갱신이 건너뛰어져도 lr 0이라 결과가 같고, 낮출 근거가 없습니다.
    - 체크포인트 이어하기: `state.pt`에 optimizer, scheduler, scaler 상태와 RNG를 이미 저장·복원하고 있어 변경하지 않았습니다.
    - CPU 모의 시험(`selftest/scaler_sched_test.py`): 건너뜀이 없으면 이전과 같고, 중간의 건너뜀(5번째, 10·11번째)에서는 실제 적용된 lr이 맥 순서와 맞습니다. 이전 코드는 건너뛴 lr을 빠뜨렸습니다. 첫 갱신만 건너뛴 경우 적용 lr은 맥의 2번째 이후 lr과 같습니다(lr 0 제외).
  - **기반 모델 확인 (HF API와 파일 목록):**
    - [google/gemma-4-E4B-it-qat-q4_0-unquantized](https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-unquantized): transformers용 safetensors(bf16, 15.88GB), gated 아님, Apache-2.0. Google 모델 카드는 이것을 "QAT 파이프라인에서 추출한 양자화 전 가중치"라고 설명합니다.
    - [google/gemma-4-E4B-it-qat-q4_0-gguf](https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf): GGUF 전용.
    - [mlx-community/gemma-4-E4B-it-qat-4bit](https://huggingface.co/mlx-community/gemma-4-E4B-it-qat-4bit): 맥이 쓰는 모델.
    - [mlx-community/gemma-4-E4B-it-qat-bf16](https://huggingface.co/mlx-community/gemma-4-E4B-it-qat-bf16): MLX bf16.
    - 가중치 비교: Google QAT unquantized와 mlx qat-bf16의 텐서 6개(layers 0/5/10/20/30/41의 MLP, attention, norm)를 범위 요청으로 읽어 비교했고 최대 차이가 0.0이었습니다. 기존 `google/gemma-4-E4B-it`과는 최대 0.09–0.21 차이가 났습니다. 따라서 Google QAT unquantized가 맥 모델의 원본 가중치와 같습니다.
    - 구조: config는 기존 it와 transformers 버전 표기 등만 다르고, 크기도 비슷합니다(전체 14.79GiB bf16, PLE 5.25GiB, embed 1.25GiB). 기존 메모리 절약 경로를 그대로 쓸 수 있습니다.
    - 토크나이저: tokenizer.json이 맥 MLX 모델과 같고, 판정 토큰 id도 1847/2416으로 같습니다. chat template은 Google QAT가 키트 토크나이저와 같고, 학습 예시 20개의 인코딩도 MLX 템플릿과 같았습니다.
  - **변경:** `colab_qlora_lib.DEFAULT_BASE_MODEL = "google/gemma-4-E4B-it-qat-q4_0-unquantized"`. train/score에 `--base-model`(`--model`의 별칭)을 추가했고 기본값은 QAT입니다. 이전 기반 모델은 `--base-model google/gemma-4-E4B-it`로 쓸 수 있습니다.
  - Drive `code/`의 3개 파일을 같은 id로 교체했습니다: lib 19458, train 11894, score 6466 bytes. 받은 파일이 박스 파일과 바이트 단위로 같음을 확인했습니다. 노트북은 건드리지 않았습니다.
  - **검증:** 스크립트 4개 컴파일 통과. 체크포인트 이어하기 시험 max diff 0.0. 수동 로짓과 모델 로짓 차이 약 3e-7. 어댑터 저장 후 재로드 차이 0. 작은 무작위 모델의 이전 경로 대비 비교는 실행마다 값이 달랐는데, 새 경로끼리 반복해도 달랐으므로 작은 모델의 CPU 실행 간 비결정성으로 봅니다(T4 본 학습은 정상 완료).
  - **fold_0 재실행:** 기반 모델이 바뀌었으므로 seed 0 fold_0(이전 `google/gemma-4-E4B-it`로 학습)은 비교 대상에서 빠집니다. 새 기반 모델로 fold_0부터 다시 학습·점수화해야 합니다. 실행 이름이 같으면 이전 결과와 섞이므로 `--tag-prefix colab_qat_lr2e5e2`처럼 다른 접두어를 권합니다.

### 2026-12-17

- **19:19:12–20:44:07 QAT 베이스 seed 0 fold_0 본 학습 완료 (T4, 약 85분).** [확인] Colab 로그 시각 10:19:12–11:44:07 UTC를 KST로 바꿨습니다.
  - 실행 이름: `single_s2048_sample_v2_inf_bal_colab_qat_lr2e5e2s0-fold_0` (`--tag-prefix colab_qat_lr2e5e2`).
  - 기반 모델: `google/gemma-4-E4B-it-qat-q4_0-unquantized` (어댑터 `adapter_config.json`의 `base_model_name_or_path`로 확인). LoRA r16, alpha 32, 학습 파라미터 34.882M, LoRA 모듈 258개, 계산 정밀도 fp16.
  - 설정 [확인]: 예시 269 × 2.0에폭 → 544 iters, 갱신 68회(유효 배치 8), warmup 3, lr 2e-5, 저장 24 / 검증 96 iters, 검증 196개. balanced 판정 손실 가중 2, offset 4, true=1847, false=2416.
  - GPU: Tesla T4, VRAM 14.6 GiB. 메모리: 로드 후 GPU allocated 3.16 GiB, LoRA 뒤 3.29 GiB, 학습 중 peak_mem 9.30GB. `embed_tokens_per_layer`는 CPU(5.25 GiB, fp16).
  - val_loss: iter 0 4.7548, 96 3.5642, 192 3.4818, **288 2.9062(최저)**, 384 3.0146, 480 3.0397. 구 베이스(iter 0 7.8689, 최저 288 3.3603)와 최저 지점은 같은 288이고, 288 이후 검증 손실이 다시 조금 올랐습니다.
  - I5 수정 동작 [확인]: GradScaler가 overflow로 갱신을 5회 건너뛰었습니다(iter 8, 16, 24, 32, 184). iter 8은 lr 0이라 스케줄러가 진행했고, 나머지 4회는 스케줄러를 유지했습니다. 수정 의도대로 동작했습니다.
  - 체크포인트: `ckpt_0000024`부터 `ckpt_0000528`까지 24 간격, 마지막 `ckpt_0000544`. `DONE` 파일 내용 2026-12-17 11:44:07(UTC, 학습 종료 시각과 같음). 점수화는 최종 어댑터를 썼습니다.
- **QAT seed 0 fold_0 점수화 완료 (최종 어댑터, fp32).** [확인]
  - 점수 파일: `preds/single_s2048_sample_v2_inf_bal_colab_qat_lr2e5e2s0-fold_0-score-fold_0-fp32.jsonl` (Drive 수정 시각 20:45:53 KST). 8사건, 196속성, 모두 parse_ok, 맥 점수 파일과 (case_id, attribute) 196개 일치.
  - 사건별 0.5 이상 예측: ROOT-001 6/21, ROOT-002 2/26, ROOT-003 7/25, ROOT-006 4/28, ROOT-008 5/24, ROOT-009 5/26, ROOT-010 7/26, ROOT-011 13/20 (합 49). 사건당 31.5–45.2초, 합계 약 310초.
  - 점수화 로드 메모리: GPU allocated 3.16 GiB, reserved 3.23 GiB. 판정 토큰 로짓 fp32, offset 4, true=1847, false=2416.
- **QAT seed 0 fold_0 비교 (박스에서 `colab_qlora_lib.summarize`, 라벨은 fold_0 `meta_valid.jsonl`, gold 라벨과 일치 확인).** [실측]

| 실행 | 속성 | 취약 | AUC | F1@0.5 | P | R | 최적 F1 @ 임계 | 속성 macro F1 | sd logit p | p 범위 | 0.5 이상 예측 | 기준(AUC ≥ 0.8423, sd ≥ 1) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Colab QAT s0 fold_0** | 196 | 62 | **0.8606** | 0.6667 | 0.755 | 0.597 | 0.6923 @ 0.266 | 0.591 | 1.982 | 0.0338–0.9979 | 49 | **통과** |
| 사전(빈도) fold_0 | 196 | 62 | 0.8423 | 0.5000 | 0.846 | 0.355 | 0.7143 @ 0.084 | 0.163 | — | — | 26 | 기준 |
| Colab 구 베이스 s0 fold_0 | 196 | 62 | 0.8410 | 0.6275 | 0.800 | 0.516 | 0.7107 @ 0.348 | 0.506 | 1.945 | 0.0116–0.9975 | 40 | 미달 |
| 맥 s0 fold_0 (R26) | 196 | 62 | 0.8967 | 0.7395 | 0.772 | 0.710 | 0.7619 @ 0.078 | 0.644 | 8.147 | 0.0000–0.9998 | 57 | 통과 |
| 맥 s1 fold_0 | 196 | 62 | 0.8286 | 0.6912 | 0.635 | 0.758 | 0.6912 @ 0.502 | 0.634 | 1.184 | 0.0042–0.6631 | 74 | 미달 |

  - 속성 macro F1은 골드 양성이 있는 속성별 F1(0.5 기준)의 평균입니다(fold_0에서 22개 속성).
  - QAT Colab s0는 이전 AUC 0.8423보다 +0.0183 높고 sd 1.982로, 채택 기준을 통과합니다. 구 베이스(0.8410, 미달)보다 AUC +0.0196, F1@0.5 +0.0392입니다.
  - 맥 s0보다는 AUC −0.0361, F1@0.5 −0.0728이고, 맥 s1보다는 AUC +0.0320, F1@0.5 −0.0245입니다.
  - 0.5 기준 예측: TP 37 / FP 12 / FN 25. 구 베이스(TP 32 / FP 8 / FN 30)보다 재현율이 0.516 → 0.597로 올랐지만, 맥 s0(0.710)보다는 낮습니다.
  - 점수 퍼짐(sd 1.982)은 구 베이스(1.945)와 비슷하고, 맥 s0(8.147)보다 훨씬 작습니다. 기반 모델을 QAT로 바꿔도 Colab의 점수 퍼짐은 커지지 않았습니다.

  - 속성 단위 일치(같은 196개 속성):

| 비교 | Pearson(logit p) | Spearman(logit p) | 0.5 판정 일치율 | Pearson(p) |
|---|---|---|---|---|
| Colab QAT s0 vs 맥 s0 | 0.845 | 0.861 | 0.847 (166/196) | 0.776 |
| Colab QAT s0 vs 맥 s1 | 0.669 | 0.873 | 0.842 (165/196) | 0.775 |
| Colab QAT s0 vs Colab 구 베이스 s0 | 0.927 | 0.888 | 0.913 (179/196) | 0.932 |
| Colab 구 베이스 s0 vs 맥 s0 (이전 기록) | 0.801 | 0.815 | 0.852 (167/196) | 0.748 |
| 맥 s0 vs 맥 s1 (참고) | 0.761 | 0.910 | 0.903 (177/196) | 0.684 |

  - fold_0 앙상블(같은 196개 속성, 평균):

| 앙상블 | AUC (평균 p) | AUC (평균 logit) | F1@0.5 (평균 p) | 최적 F1 @ 임계 (평균 p) |
|---|---|---|---|---|
| 맥 s0 + 맥 s1 | 0.8568 | 0.8962 | 0.7395 | 0.7521 @ 0.626 |
| Colab QAT s0 + 맥 s0 | 0.8841 | **0.8983** | **0.7563** | 0.7667 @ 0.494 |
| Colab QAT s0 + 맥 s1 | 0.8568 | 0.8605 | 0.6842 | 0.7007 @ 0.430 |
| Colab QAT s0 + 맥 s0 + 맥 s1 | 0.8730 | 0.8965 | 0.7438 | 0.7541 @ 0.448 |
| Colab 구 베이스 s0 + 맥 s0 (참고) | 0.8736 | 0.8999 | 0.7304 | 0.7642 @ 0.308 |
| Colab 구 베이스 s0 + 맥 s0 + 맥 s1 (참고) | 0.8669 | 0.8985 | 0.7521 | 0.7521 @ 0.501 |

  - 해석: QAT 베이스로 바꾼 뒤 Colab s0 fold_0는 기준을 통과했고, 맥 s0와의 순위 상관(Spearman 0.861)도 구 베이스(0.815)보다 높아졌습니다. 다만 맥 s0 단독(0.8967)에는 아직 못 미치고, 맥 seed끼리의 순위 상관(0.910)보다는 낮습니다. Colab QAT s0를 맥 s0와 평균 logit으로 묶으면 fold_0 AUC 0.8983으로 맥 s0 단독과 비슷하고, F1@0.5는 0.7563으로 맥 s0 단독(0.7395)보다 높습니다. fold_0 하나의 결과이므로 앙상블 이득은 fold_1·fold_2에서도 확인해야 합니다.
- 다음: 나머지 seed × fold를 QAT 베이스로 학습·점수화할지 결정, 보고서 v1.1에 QAT fold_0 결과 반영.

## 5. 이슈

| ID | 일시 (KST) | 내용 | 조치 | 상태 |
|---|---|---|---|---|
| I1 | 2026-12-16 19:35 | 노트북 1번 셀의 DRIVE_ROOT 자동 찾기가 작업 폴더를 찾지 못함. 폴더가 `MyDrive/02_Dev/sLLM/` 아래 두 단계 깊이에 있어, 자동 찾기의 탐색 깊이가 부족했을 가능성 | `DRIVE_ROOT=/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 직접 지정해 진행 | 우회함. 박스 노트북은 깊이 5 탐색 + 기본 경로로 수정함(19:41, Drive 미반영) |
| I2 | 2026-12-16 19:30 | 권장 L4 대신 무료 T4(15GB) 배정. 메모리 여유가 적고 세션이 끊길 수 있음 | S6에서 최대 메모리 확인. 끊기면 같은 SEED/FOLD로 다시 실행해 마지막 체크포인트에서 이어감 | 관찰 중 |
| I3 | 2026-12-16 19:40 | 패키지 설치 뒤 `ImportError: cannot import name 'EgressLimitError' from 'huggingface_hub.errors'`. 설치로 `huggingface_hub`가 2.7.0이 되었는데, 먼저 실행한 HF 로그인 셀이 이전 버전을 이미 불러와 커널에 버전이 섞임. `datasets 5.0.1 requires huggingface-hub<2.0` 경고는 무해 | 우회: 세션 다시 시작 → Drive 연결·DRIVE_ROOT 셀 → HF 로그인 건너뛰기 → 설치 셀 먼저. 박스 노트북은 설치 셀을 로그인보다 앞으로 옮기고 로그인을 선택으로 바꿈(Drive 미반영) | 우회 확인 (19:43 버전 출력 정상). Drive 노트북 반영은 아직 |
| I4 | 2026-12-16 19:48 | S6 1차에서 T4 CUDA OOM. `prepare_model_for_kbit_training`이 `embed_tokens_per_layer`(5.25GiB bf16)를 fp32 10.50GiB(11,274,289,152 bytes)로 바꾸려 함. 이때 9.95GiB가 이미 할당되어 있었음 | 20:12 수정: kbit 준비 제거, 기본 모델 동결 + gradient checkpointing + `enable_input_require_grads`, LoRA만 fp32. vision/audio 부분 제거, 작은 GPU에서는 `embed_tokens_per_layer`를 CPU에 둠. Drive `code/` 교체 | **해결** (S6 2차 성공, 20:19) |
| I5 | 2026-12-16 20:19 | S6 2차에서 `UserWarning: Detected call of lr_scheduler.step() before optimizer.step()`. fp16 GradScaler가 overflow로 첫 optimizer 갱신을 건너뛰면 나옵니다. 로그의 lr 값은 계획과 같음 | 없음. 첫 갱신 1회를 건너뛸 수 있으나 맥과의 비교성 영향은 경미 | 수정함 (23:20). 건너뛴 갱신에서는 lr이 0일 때만 스케줄러 진행. 아래 기록 참고 |
