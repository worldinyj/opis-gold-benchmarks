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
| S6 | 8-iter 시험 실행 (메모리, sec/iter) | 대기 | — (최대 메모리, sec/iter 기록 예정. 이 값으로 fold별 소요 시간을 다시 계산) | — |
| S7 | 본 학습 (seed × fold) | 대기 | — T4에서 fold 1개 약 6–12시간 [추정] | — |
| S8 | 점수화 (fp32) | 대기 | — | — |
| S9 | 맥 결과와 비교 | 대기 | — | — |

## 4. 누적 로그

### 2026-12-16

- **19:22 S1 키트 작성·CPU 검증 완료.** 박스에는 GPU가 없어 CPU에서 작은 무작위 Gemma 4 모델로 확인했습니다. 손실 식 일치 ≤ 1.1e-5, 데이터 순서 정확히 일치, 학습률 스케줄 차이 ≤ 2e-12, LoRA 학습 파라미터 34.88M로 맥과 일치. 요약 지표도 맥 점수 파일에서 s0 fold_0 AUC 0.8967을 그대로 재현했습니다.
- **19:24 S2 Drive 업로드 완료.** 25개 파일을 승인된 폴더(내 드라이브/02_Dev/sLLM/gemma-qlora)에 올렸습니다.
- **19:30 S3 런타임 확인.** 배정된 GPU는 Tesla T4 15GB(무료)입니다. 안내서의 권장은 L4였습니다. T4는 fp16으로 계산하고, 무료 세션은 끊기기 쉬워 체크포인트에서 이어하기가 중요합니다.
- **19:35 S4 Drive 경로.** 노트북 1번 셀의 자동 찾기가 작업 폴더를 찾지 못해, `DRIVE_ROOT=/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 직접 넣었습니다(이슈 I1).
- **19:35 S5 데이터 확인 완료.** fold_0 269/196/196, fold_1 327/195/195, fold_2 340/172/172 (train/valid/meta_valid). gold와 맥 데이터와 일치합니다.
- 다음: S6 8-iter 시험 실행.

## 5. 이슈

| ID | 일시 (KST) | 내용 | 조치 | 상태 |
|---|---|---|---|---|
| I1 | 2026-12-16 19:35 | 노트북 1번 셀의 DRIVE_ROOT 자동 찾기가 작업 폴더를 찾지 못함. 폴더가 `MyDrive/02_Dev/sLLM/` 아래 두 단계 깊이에 있어, 자동 찾기의 탐색 깊이가 부족했을 가능성 | `DRIVE_ROOT=/content/drive/MyDrive/02_Dev/sLLM/gemma-qlora`를 직접 지정해 진행 | 우회함. 자동 찾기 깊이 점검은 미처리 |
| I2 | 2026-12-16 19:30 | 권장 L4 대신 무료 T4(15GB) 배정. 메모리 여유가 적고 세션이 끊길 수 있음 | S6에서 최대 메모리 확인. 끊기면 같은 SEED/FOLD로 다시 실행해 마지막 체크포인트에서 이어감 | 관찰 중 |
