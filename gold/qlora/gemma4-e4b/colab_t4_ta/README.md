# gemma-ta-qlora (Colab T4) — Gemma 4 E4B, Qwen·EXAONE과 같은 조건

Gemma 4 E4B(QAT 가중치 `google/gemma-4-E4B-it-qat-q4_0-unquantized`) 4-bit QLoRA로 **KHNP 원자력안전문화 40속성 취약 판정(T-A)** 을 학습합니다.
Qwen3-8B([`../../qwen3-8b/colab_t4/`](../../qwen3-8b/colab_t4/))·EXAONE-3.5-7.8B([`../../exaone3.5-7.8b/colab_t4/`](../../exaone3.5-7.8b/colab_t4/))와 **정답셋 커밋·데이터·레시피·채점이 같아** 세 모델을 직접 비교할 수 있습니다(1단계).
기존 Gemma 실험(`../reports/`, BM25 발췌·2048토큰·3-fold)과는 조건이 다릅니다.

- 계획: [docs/Gemma_TA_QLoRA_작업계획서.md](docs/Gemma_TA_QLoRA_작업계획서.md)
- 진행 기록: [docs/진행현황_및_결과기록.md](docs/진행현황_및_결과기록.md)
- Word판: 같은 이름의 `.docx`. md가 원본이며 `cd docs && npm install && node build_docx.js`로 다시 만듭니다.

## EXAONE판에서 바꾼 것

| 항목 | 내용 |
|---|---|
| `scripts/common.py` | 종료 토큰 `<turn|>`, 허브 리비전 고정(476025a0), `AutoModelForImageTextToText` 로드 후 비전·오디오 제거(`drop_multimodal`), 층별 임베딩 CPU 배치(`offload_ple_to_cpu`, VRAM<20GB면 자동), LoRA 대상 정규식(`lora_target_spec`: language_model 층만), attention 텍스트 SDPA·오디오 eager |
| `scripts/check_load.py` (신규) | G1 로드 점검. EXAONE의 `prequantize.py`(4bit 사본 Drive 저장)를 대신함 — PLE 때문에 사본도 약 10GB |
| `scripts/train_qlora.py`, `bench_qlora.py`, `eval_*.py` | LoRA 정규식, `EMBED_ON_CPU` 기본 자동 |
| `colab/make_notebook.py` | Drive `02_Dev/sLLM/gemma-ta-qlora`, transformers 5.26.0(Qwen과 같음), 기준값에 Qwen·EXAONE |
| `tests/tiny_model_check.py` | 소형 무작위 Gemma 4(허브 config 축소)로 학습·채점·PLE 훅 경로 CPU 검사 |

## 실행 순서

```bash
cd gold/qlora/gemma4-e4b/colab_t4_ta
python3.12 -m venv .venv
.venv/bin/pip install torch transformers==5.26.0 peft==0.22.0 accelerate==1.16.0 datasets==5.2.0 jinja2

# 0) 정답셋 고정 커밋 (저장소 루트의 형제 폴더)
git -C ../../../.. worktree add --detach ../opis-gold-1921921a 1921921a
G=../../../../../opis-gold-1921921a

# 1) 데이터 (GPU 불필요, 토크나이저는 허브에서 받음)
.venv/bin/python scripts/build_dataset.py --gold-dir $G --max-len 4096 --expected-commit 1921921a3e3401b43cd290db08dff348c8ae975a
.venv/bin/python scripts/build_bm25only.py --input data/valid.jsonl --preprocessed $G/data/preprocessed --out data_bm25/valid_bm25only.jsonl
.venv/bin/python scripts/build_windows.py --input data/valid.jsonl --preprocessed $G/data/preprocessed \
    --out data_windows/valid_windows.jsonl --budget 3000 --tokenizer google/gemma-4-E4B-it-qat-q4_0-unquantized

# 2) 검사
.venv/bin/python -m unittest discover -s tests
.venv/bin/python tests/tiny_model_check.py "$PWD/scripts"      # TINY CHECK OK

# 3) Drive 번들 → 내 드라이브/02_Dev/sLLM/ 에 gemma-ta-qlora 폴더째 업로드
.venv/bin/python colab/make_bundle.py ../../../../../colab_bundle
```

그다음 Drive에서 `gemma-ta-qlora/gemma_ta_qlora_colab.ipynb`를 Colab으로 열어 T4 GPU로 위에서부터 실행합니다.

## 올리지 않는 것
`data*/`, `runs/`, `.venv/`, 어댑터(`*.safetensors`). Gemma 4는 Apache-2.0이지만 용량 때문에 저장소에 두지 않습니다.
