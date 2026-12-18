# Gemma 4 E4B QLoRA 실험

원전 사건보고서를 읽고 KHNP 안전문화 **40개 속성**의 취약 여부를 판정하도록 **Gemma 4 E4B**를 QLoRA로 학습시키는 실험입니다.
같은 데이터·같은 하이퍼파라미터로 **Mac(MLX)** 과 **Colab(T4)** 두 환경에서 돌립니다.

| 폴더 | 내용 |
|---|---|
| [`mac_mlx/`](mac_mlx/) | Mac M2 MacBook Pro 24GB, Apple MLX(`mlx-lm`) 학습·점수화·채점 키트 (`gold_bench`) |
| [`colab_t4/`](colab_t4/) | Google Colab 무료 Tesla T4 16GB, PyTorch + bitsandbytes NF4 병렬 실험 코드와 노트북 |
| [`reports/v1_20261217/`](reports/v1_20261217/) | 중간 결과보고서 v1.0 (Word + 마크다운 동반본 + 그림 + 생성 스크립트) |
| [`reports/v1.1_20261217/`](reports/v1.1_20261217/) | 중간 결과보고서 v1.1 (Mac R28 · 3-fold OOF · Colab QAT fold_0 반영, Word + 마크다운 동반본) |

## 실험 기록 (기존 위치 유지)
- [Mac MLX 실험 기록 R1~R28](../results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md)
- [Colab 병렬 실험 기록](../colab_parallel_gemma4-e4b.md)
- [실험 계획](../plan_m2_24gb_gemma4_qlora.md)

## mac_mlx — 재현 메모
- 기준 코드: 골드 키트 v3.3 + `./run.sh all`(names → train → infer(fp32 점수화) → eval) 추가본. 현행 레시피 실행(R23~R28)에 쓴 코드입니다.
- 기본 모델: `mlx-community/gemma-4-E4B-it-qat-4bit`. 골드 데이터 고정 커밋은 [`gold_pin.json`](mac_mlx/gold_pin.json) (`619ed32ee7`).
- 골드 데이터 사본(`gold_snapshot/`)과 토크나이저(`tokenizer/`, 약 31MB)는 올리지 않았습니다. 이 저장소를 clone한 뒤 키트 폴더에서 다음처럼 준비합니다.
  ```bash
  python gold_sync.py snapshot --repo <이 저장소 clone 경로>
  # 토크나이저: mlx-community/gemma-4-E4B-it-qat-4bit 의 tokenizer.json, tokenizer_config.json,
  #             chat_template.jinja, config.json 을 tokenizer/ 에 둡니다 (build_data.py 가 사용).
  ./run.sh build
  ```
- 패키지 버전: [`requirements.lock.txt`](mac_mlx/requirements.lock.txt). 사용법은 [`README_ko.md`](mac_mlx/README_ko.md).
- 현행 레시피 한 줄 실행 예:
  ```bash
  SEED=0 LR=2e-5 EPOCHS=2 RUN_TAG=lr2e5e2s0 SPLIT=fold_2 V=31 ./run.sh all
  ```
- 학습 결과물(`adapters/`, `preds/`, `logs/`, `results/`, `sft_data/`)은 올리지 않았습니다.

## colab_t4 — 재현 메모
- 노트북 [`gemma4_e4b_qlora_colab.ipynb`](colab_t4/gemma4_e4b_qlora_colab.ipynb) 과 스크립트 4개(`colab_qlora_lib.py`, `train_colab.py`, `score_colab.py`, `compare_colab.py`)를 Drive 작업 폴더의 `code/`에 두고 씁니다. 안내: [`COLAB_GUIDE_ko.md`](colab_t4/COLAB_GUIDE_ko.md).
- 스크립트의 기본 기반 모델은 맥과 같은 QAT 가중치인 `google/gemma-4-E4B-it-qat-q4_0-unquantized` 입니다(I5 스케줄러 수정도 반영). 노트북 첫 설명 셀에는 이전 기반 모델(`google/gemma-4-E4B-it`)이 적혀 있으니 스크립트 기본값을 기준으로 보세요.
- QAT 재실행은 이전 결과와 섞이지 않게 `--tag-prefix colab_qat_lr2e5e2` 를 씁니다.
- `selftest/` 는 CPU 모의 시험·결정성 점검 스크립트와 출력, 수정 전후 코드 사본입니다. 시험용 가짜 Drive 폴더(`fake_root/`, 어댑터 가중치 포함)는 제외했습니다.
- 노트북에는 HF 토큰이 들어 있지 않습니다. HF 로그인은 Colab 보안 비밀 `HF_TOKEN`을 읽는 선택 셀입니다.

## reports — 결과보고서
- [`reports/v1.1_20261217/`](reports/v1.1_20261217/) : **v1.1 (최신, 기준일 2026-12-17 KST, Mac R1~R28 · 3-fold OOF + Colab QAT fold_0)**.
  - Word: [`Gemma4_E4B_QLoRA_학습결과보고서_v1.1_20261217.docx`](reports/v1.1_20261217/Gemma4_E4B_QLoRA_학습결과보고서_v1.1_20261217.docx)
  - 마크다운 동반본: [`Gemma4_E4B_QLoRA_학습결과보고서_v1.1_20261217.md`](reports/v1.1_20261217/Gemma4_E4B_QLoRA_학습결과보고서_v1.1_20261217.md)
- [`reports/v1_20261217/`](reports/v1_20261217/) : v1.0 (기준일 2026-12-17 KST, Mac R1~R27 + Colab 구 베이스 fold_0).
  - Word: [`Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.docx`](reports/v1_20261217/Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.docx)
  - 마크다운 동반본: [`Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.md`](reports/v1_20261217/Gemma4_E4B_QLoRA_학습결과보고서_v1_20261217.md)
- 다음 버전(v1.1 등)은 `reports/v1.1_<날짜>/` 처럼 새 폴더를 만들어 이전 버전을 보존합니다.
