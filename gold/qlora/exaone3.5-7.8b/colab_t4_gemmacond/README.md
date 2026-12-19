# exaone-gemmacond-qlora (Colab T4) — EXAONE-3.5-7.8B, Gemma 학습 조건

EXAONE-3.5-7.8B를 **Gemma 4 E4B를 학습한 조건 그대로** 학습해 Gemma·Qwen과 같은 valid 196건으로 비교합니다(2단계, EXAONE 편).

- 계획: [docs/EXAONE_Gemma조건_QLoRA_작업계획서.md](docs/EXAONE_Gemma조건_QLoRA_작업계획서.md) · 진행: [docs/진행현황_및_결과기록.md](docs/진행현황_및_결과기록.md) (같은 이름의 .docx 있음)
- 코드 출처: `gold/qlora/qwen3-8b/colab_t4_gemmacond/`(PR #4). 모델별 부분은 `scripts/gc_lib.py`의 `PROFILES`(`GC_PROFILE`).

| 파일 | 내용 |
|---|---|
| `scripts/gc_lib.py` | 공통 함수 + 모델 프로필. EXAONE: 프롬프트·정답 분리 토큰화, 원격 코드 리비전 고정 |
| `scripts/prequantize.py` | 기존 4bit 사본을 검사해 로컬로 복사, 없으면 허브 원본으로 생성 |
| `scripts/train_gc.py` / `score_gc.py` / `summarize_gc.py` | 학습 / 채점 / Gemma·Qwen과 비교 |
| `refs/` | 같은 조건의 Gemma QAT s0, Qwen3-8B s0 점수 |
| `data_manifest.json` | Gemma 데이터 SHA-256. 데이터 자체는 올리지 않음 |
| `tests/tiny_model_check.py` | 계산 동일성, 전 예제 토큰 점검, 소형 EXAONE 학습·점수·로컬 로드 경로 |

## 실행
```bash
cd gold/qlora/exaone3.5-7.8b/colab_t4_gemmacond
# 데이터: gold_bench sft_data/single_s2048_sample_v2_inf 의 fold_0~2 를 data/ 아래에 복사
GC_PROFILE=exaone3.5-7.8b <venv>/bin/python tests/tiny_model_check.py   # TINY CHECK OK (transformers 5.1.0, peft 0.22.0)
<venv>/bin/python colab/make_bundle.py ../../../../../colab_bundle       # exaone-gemmacond-qlora 번들
```
번들을 Drive `내 드라이브/02_Dev/sLLM/`에 올리고 `exaone_gemmacond_qlora_colab.ipynb`를 Colab(T4)으로 열어 실행합니다.

**라이선스**: EXAONE 1.1-NC. 어댑터와 4bit 사본은 저장소에 올리거나 공유하지 않습니다.
