# qwen-qlora

Qwen3(8B / 4B) 4-bit QLoRA로 **KHNP 원자력안전문화 40속성 취약 판정(T-A)** 을 학습합니다.
장비는 Windows 11 + AMD RX 6600M 8GB(ROCm nightly)입니다. 정답셋은 [opis-gold-benchmarks](https://github.com/worldinyj/opis-gold-benchmarks)를 씁니다.

계획·근거·게이트·리스크는 [docs/Qwen_QLoRA_파인튜닝_작업계획서.md](docs/Qwen_QLoRA_파인튜닝_작업계획서.md)를 보세요.
진행 기록: [진행현황 및 결과기록](docs/진행현황_및_결과기록.md) · 다음 개선: [다음 개선 계획](docs/다음_개선_계획.md) · [모델 카드](docs/모델카드.md)

## 최종 모델 (2026-12-16)

| 항목 | 값 |
|---|---|
| 어댑터 | `C:\ft\runs\qwen3-8b-ta-4096-full-ep2\final_adapter` (Qwen3-8B 4bit + LoRA r16, train+valid 2에폭, Colab T4) |
| 판정 | p_weak ≥ 0.5 → 취약 |
| 성능(test, 1회) | F1 0.816 (CI 0.64–0.91), AUC 0.973 — 같은 레시피를 train만으로 학습한 v2 ckpt-92 기준, 보수적 추정 |
| 기본 모델 대비 | test F1 0.427 → 0.816, 오탐 92 → 8건 |
| 알려진 약점 | PI 속성 취약 놓침(test 9건 중 4건) — 학습 데이터 부족 |

## 구성

| 파일 | 역할 | 계획서 |
|---|---|---|
| `scripts/verify_env.py` | GPU 인식·fp16/bf16 행렬곱·SDPA·bnb 4-bit forward/backward·8-bit 옵티마이저 확인 | Phase 1 (G1a/G1b) |
| `scripts/bench_qlora.py` | 학습과 같은 경로로 seq별 피크 VRAM·tok/s, 연속 안정성 | Phase 2 (G2) |
| `scripts/build_dataset.py` | 정답셋 → `data/{train,valid,test}.jsonl` + `build_report.json` | Phase 3 (G3) |
| `scripts/train_qlora.py` | 판정 토큰 가중 + completion 위치만 로짓 계산 QLoRA 학습 | Phase 4 (G4) |
| `scripts/eval_pweak.py` | p_weak AUC / F1 채점(기준선·체크포인트 선택·최종 test) | Phase 5 (G5) |
| `scripts/predict.py` | 최종 모델 추론(정답 불필요): p_weak·판정, 선택적으로 사유·근거 생성 | Phase 6 |
| `colab/` | 무료 Colab T4 노트북(생성기 `make_notebook.py`) — 실제 학습·평가는 여기서 수행 | — |
| `scripts/common.py` | 모델 로드(fp16 compute 강제, 임베딩 CPU 이동), 렌더링·토큰화, 손실 | — |
| `scripts/metrics.py` | AUC, P/R/F1, 사건 단위 bootstrap | — |
| `tests/test_pure.py` | torch 없이 도는 단위 테스트 | — |

## 실행 순서 (PowerShell, 저장소 루트에서)

```powershell
# 0) 환경 (계획서 Phase 1) — C:\ft\.venv 에 ROCm nightly torch + bitsandbytes 설치 후
uv pip install transformers peft accelerate datasets tensorboard
python scripts/verify_env.py

# 1) 정답셋 (GPU 불필요, 병행 가능)
git clone https://github.com/worldinyj/opis-gold-benchmarks C:\ft\opis-gold-benchmarks
python scripts/build_dataset.py --gold-dir C:\ft\opis-gold-benchmarks

# 2) 벤치마크 → 모델·MAX_LEN·EMBED_ON_CPU 결정
python scripts/bench_qlora.py
$env:EMBED_ON_CPU="1"; python scripts/bench_qlora.py

# 3) 기준선 → 학습 → 체크포인트 채점
python scripts/eval_pweak.py --base-only
$env:OUT_DIR="C:\ft\runs\qwen3-8b-ta-v1"; python scripts/train_qlora.py *>&1 | Tee-Object train.log
python scripts/eval_pweak.py --checkpoints-dir C:\ft\runs\qwen3-8b-ta-v1

# 4) 최종 1회
python scripts/eval_pweak.py --adapter C:\ft\runs\qwen3-8b-ta-v1\checkpoint-NN --data data/test.jsonl --final
```

4B로 가려면 모든 단계에서 `$env:BASE_MODEL`(그리고 `build_dataset.py --base-model`)을 같은 모델로 지정합니다.

## 추론 (최종 모델)

입력은 학습 데이터와 같은 형식의 JSONL입니다. 한 줄에 `{"example_id": ..., "messages": [{"role": "system", ...}, {"role": "user", ...}]}`.
`user`에는 `[사건]`, `[평가 속성] 코드 (이름): 정의`, `[보고서 발췌]`(문단 ID 포함), `[과제]` 순서의 본문이 들어갑니다(`data/*.jsonl` 참고).

```powershell
cd C:\projects\qwen-qlora
C:\ft\.venv\Scripts\Activate.ps1
# 1) GPU 없이 입력 형식·토큰 길이 점검
python scripts/predict.py --input my_cases.jsonl --dry-run
# 2) 판정(p_weak). 로컬 8GB GPU는 --embed-on-cpu 권장
python scripts/predict.py --input my_cases.jsonl --out preds.jsonl --embed-on-cpu
# 3) 사유·근거 인용까지 생성(느림, 생성문은 평가하지 않은 참고용)
python scripts/predict.py --input my_cases.jsonl --out preds.jsonl --embed-on-cpu --generate
```

- 출력: `{"example_id", "p_weak", "vulnerable", "decision_mass", ["generated"]}`. `decision_mass` 0.9 미만은 형식 이탈 경고.
- 로컬 GPU(RX 6600M 8GB)에서 8B 추론은 아직 실행해 보지 않았습니다. 학습 때 seq 2560 이상에서 PC가 두 번 멈춘 이력이 있어, 처음에는 `--limit 1`로 시험하세요. 안 되면 Colab 노트북에서 같은 명령을 실행합니다(`ATTN=sdpa`).
- 4096토큰을 넘는 입력은 학습 분포 밖이라 경고합니다.

## 테스트

```powershell
python -m unittest discover -s tests
```

## 주의

- `data/`, `runs/`는 git에 넣지 않습니다. 정답셋 커밋으로 다시 만들 수 있습니다(`data/build_report.json`).
- `test.jsonl`은 최종 1회만 채점합니다(`eval_pweak.py`가 `--final` 없이는 거부).
- 학습·채점은 Colab T4(`ATTN=sdpa`)에서 검증했습니다. 로컬 GPU는 4B·seq 2048 이하만 실행해 봤습니다.
- 정답셋 라벨은 전문가 승인 전(`approved:false`)입니다.
