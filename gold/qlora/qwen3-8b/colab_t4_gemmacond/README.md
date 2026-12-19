# qwen-gemmacond-qlora (Colab T4) — Qwen3-8B, Gemma 학습 조건

Qwen3-8B를 **Gemma 4 E4B를 학습한 조건 그대로** 학습합니다. 조건은 BM25 발췌(실사용과 같음), fold_0, lr 2e-5, 2에폭, balanced 판정 손실입니다. 그런 다음 Gemma Colab QAT 결과와 같은 valid 196건으로 비교합니다(2단계, Qwen 편).

- 계획: [docs/Qwen_Gemma조건_QLoRA_작업계획서.md](docs/Qwen_Gemma조건_QLoRA_작업계획서.md) · 진행: [docs/진행현황_및_결과기록.md](docs/진행현황_및_결과기록.md) (같은 이름의 .docx 있음)
- 코드 출처: [`../../gemma4-e4b/colab_t4/`](../../gemma4-e4b/colab_t4/)의 학습·점수 코드. 모델별 부분만 `scripts/gc_lib.py`의 `PROFILES`로 뺐습니다(`GC_PROFILE`).

| 파일 | 내용 |
|---|---|
| `scripts/gc_lib.py` | 원본 `colab_qlora_lib.py` + 모델 프로필(gemma4-e4b, qwen3-8b), 사전 양자화 모델 로드, 길이 초과 시 중단 |
| `scripts/train_gc.py` / `score_gc.py` | 원본 `train_colab.py` / `score_colab.py`(점수에 `--base-only`, `--split test` 추가) |
| `scripts/summarize_gc.py` | valid 196·183건 요약, Gemma와 사건 단위 bootstrap 비교 |
| `refs/` | Gemma QAT s0 점수(보고서 v1.1과 같은 파일), 이전 T-A 학습 Qwen·EXAONE의 BM25 점수(183건) |
| `data_manifest.json` | Gemma 데이터(gold_bench `single_s2048_sample_v2_inf`) SHA-256. 데이터 자체는 올리지 않음 |
| `tests/tiny_model_check.py` | 원본과 계산 동일성, 전 예제 토큰 점검, 소형 Qwen3 학습·점수 경로 |

## 실행
```bash
cd gold/qlora/qwen3-8b/colab_t4_gemmacond
# 데이터: Gemma 키트(gemma4-e4b/mac_mlx, ./run.sh build)가 만든 sft_data/single_s2048_sample_v2_inf 의 fold_0~2 를 data/ 아래에 복사
GC_PROFILE=qwen3-8b <venv>/bin/python tests/tiny_model_check.py      # TINY CHECK OK (torch, transformers 5.26.0, peft 0.22.0)
<venv>/bin/python colab/make_bundle.py ../../../../../colab_bundle   # 해시 대조 후 qwen-gemmacond-qlora 번들
```
그다음 번들 폴더를 Drive `내 드라이브/02_Dev/sLLM/`에 올리고, `qwen_gemmacond_qlora_colab.ipynb`를 Colab(T4)으로 열어 위에서부터 실행합니다.
