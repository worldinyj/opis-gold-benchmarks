# QLoRA 실험 (`gold/qlora/`)

골드 벤치마크(KHNP 안전문화 10원칙·40속성)를 작은 언어모델(sLLM)에 **QLoRA**로 학습시키는 실험의 코드·기록·보고서를 모아 둔 곳입니다.
모델(그리고 실행 환경)마다 **형제 폴더**를 하나씩 두어, 서로 다른 모델의 코드와 결과가 섞이지 않게 합니다.

## 폴더 규칙

```
gold/qlora/
├── README.md                                   ← 이 문서 (모델별 안내)
├── results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md ← Mac MLX 실험 기록 R1~R28 (기존 위치 유지)
├── colab_parallel_gemma4-e4b.md                 ← Colab 병렬 실험 기록 (기존 위치 유지)
├── plan_m2_24gb_gemma4_qlora.md                 ← 실험 계획 (기존 위치 유지)
├── gemini_t_*.jsonl                             ← QLoRA 학습용 골드 샘플 (기존 위치 유지)
├── gemma4-e4b/                                  ← Gemma 4 E4B 실험 묶음
│   ├── mac_mlx/                                 · Mac M2 24GB, Apple MLX
│   ├── colab_t4/                                · Google Colab, Tesla T4 (CUDA)
│   └── reports/                                 · 결과보고서 (버전별 폴더)
├── qwen3-8b/                                    ← Qwen3-8B 실험 묶음
│   ├── colab_t4/                                · Colab T4 학습 + Windows 로컬 도구 (작업 저장소 사본)
│   └── reports/                                 · 결과보고서 (버전별 폴더, Word + 한글 HWPX)
└── exaone3.5-7.8b/                              ← EXAONE-3.5-7.8B-Instruct 실험 묶음
    └── colab_t4/                                · Colab T4 학습 (Drive: 02_Dev/sLLM/exaone-qlora)
```

| 폴더 | 모델 | 환경 | 상태 |
|---|---|---|---|
| [`gemma4-e4b/`](gemma4-e4b/README.md) | Gemma 4 E4B (QAT 4bit) | Mac M2 24GB (MLX) + Colab T4 16GB | 진행 중 |
| [`qwen3-8b/`](qwen3-8b/README.md) | Qwen3-8B (bnb 4bit) | Colab T4 16GB + Windows 로컬 | 진행 중 |
| [`exaone3.5-7.8b/`](exaone3.5-7.8b/colab_t4/README.md) | EXAONE-3.5-7.8B-Instruct (bnb NF4) | Colab T4 16GB + Mac 로컬(데이터·검사) | G5 완료 (test AUC 0.976·F1 0.838) |
| [`webapp/`](webapp/README.md) | 모델 공용 | 웹 시스템 v2(보고서 올리기 → 판정 → 검토 → 엑셀) | Gemma(MLX) 연결 완료, valid 점수 재현 |

### 이름 규칙
- **1단계 = 모델**: `<모델계열><버전>-<크기>` 형식. 예: `gemma4-e4b`, `qwen3-8b`, `exaone3.5-7.8b`처럼 실제 모델 이름을 씁니다. 새 모델은 이 형식의 폴더를 `gemma4-e4b/` 옆에 만듭니다.
- **2단계 = 실행 환경**: `<기기>_<프레임워크/가속기>` 형식. 예: `mac_mlx`, `colab_t4`, `windows_cuda`.
- **보고서**: `reports/v<버전>_<YYYYMMDD>/` 폴더에 Word(`.docx`)와 같은 이름의 마크다운(`.md`) 동반본, 그림(`assets/*.svg`), 생성 스크립트를 함께 둡니다.
- 실험 기록(`.md`)을 새로 만들 때도 파일 이름에 모델·환경을 넣습니다. 예: `results_qwen<모델명>_<환경>.md`.
- 기존 기록 두 개(`results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md`, `colab_parallel_gemma4-e4b.md`)는 이미 공유된 링크가 깨지지 않도록 **원래 자리에 그대로** 둡니다.

## 실험 기록 (계속 갱신)
- **[세 모델 최종 비교 보고서 (2026-12-20)](reports/final_comparison_20261220/최종비교보고서_Gemma_EXAONE_Qwen_20261220.md)**: 두 조건에서 Gemma·EXAONE·Qwen 비교. 같은 이름의 .docx 있음
- [Mac MLX 실험 기록 — Gemma 4 E4B QAT 4bit, M2 24GB](results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md) (R1~R28, 3-fold OOF 요약)
- [Colab 병렬 실험 기록 — Gemma 4 E4B](colab_parallel_gemma4-e4b.md)
- [실험 계획 — M2 24GB Gemma 4 QLoRA](plan_m2_24gb_gemma4_qlora.md)
- [Qwen3-8B 진행현황 및 결과기록](qwen3-8b/colab_t4/docs/진행현황_및_결과기록.md) (계획 대비 실행결과, 누적)
- [EXAONE-3.5-7.8B 작업계획서](exaone3.5-7.8b/colab_t4/docs/EXAONE_QLoRA_작업계획서.md) · [진행현황 및 결과기록](exaone3.5-7.8b/colab_t4/docs/진행현황_및_결과기록.md)

## 올리지 않는 것
어댑터·모델 가중치(`.safetensors`, `.bin`), 학습 데이터 사본(`sft_data/`, `gold_snapshot/`), 예측·로그·결과 폴더, 가상환경, 토큰·비밀 파일은 저장소에 올리지 않습니다.
