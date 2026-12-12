# 실험 로그: EXAONE-Deep-7.8B 4-bit QLoRA (MLX, M4 Mac mini 16GB)

> 본 문서는 [exaone_deep_7.8b_mlx_qlora_plan.md](./exaone_deep_7.8b_mlx_qlora_plan.md)의 실행 현황을 추적하는 **살아있는 테스트 계획·결과 기록서(Living Experiment Log)**입니다. 각 테스트 단계(T0~T7) 완료 시 실측 지표, 메모리·속도, 오류 분석 및 다음 조정 사항을 누적 업데이트합니다.
>
> > [!WARNING]
> > **중대 감사 발견(2026-12-12, Phase B 실전 검증 중 포착):** T3 v3 / T5-b / T6에서 사용된 `v3` MLX 데이터셋(`prepare_mlx_data.py`)이 `prompt + assistant <= 2048` 기준으로 발췌를 절단하면서, **정답 길이가 긴 양성(`pos`) 프롬프트는 ~1,532~1,667토큰, 짧은 음성(`neg`, 특히 `--short-neg`) 프롬프트는 ~1,851~1,888토큰으로 절단되는 숨은 프롬프트 길이 누수(`-prompt_len AUC = train 0.9118 / valid_blind 0.9415 / test_blind 0.7902`)**가 발생했음을 실전 무누수 추론(`build_blind_eval_set.py`)에서 적발했습니다. 상세 원인 및 100% 무누수 수정(`v4`, `-prompt_len AUC = 0.5011 / 0.5032`)은 **4.8절**을 참조하세요. T3 v3 / T5-b / T6 수치는 이 누수의 영향을 포함하므로, **T7 (`v4` 무누수 재학습)**로 정식 교체 예정입니다.

---

## 1. 공통 실험 환경 및 고정 메타데이터

| 항목 | 값 |
| :--- | :--- |
| **하드웨어** | Apple M4 / 통합 메모리 16GB / macOS (Metal GPU) |
| **Python / 주요 패키지** | Python `3.12.13`, `mlx 0.32.5`, `mlx-lm 0.32.2`, `transformers 5.26.0`, `huggingface-hub 2.6.0` |
| **베이스 모델** | `mlx-community/EXAONE-Deep-7.8B-4bit` (`bits=4`, `group_size=64`, 4.41 GB) |
| **베이스 모델 리비전** | `548e742bab2a9a8ae3129192951bdd5dfe52e459` |
| **로컬 템플릿 패치** | `models/EXAONE-Deep-7.8B-4bit/tokenizer_config.json` (원본 `.orig` 백업; 첫 턴 `[|system|][|endofturn|]\n` 유지 + 마지막 `assistant` 턴 `</thought>` 절단 해제) |
| **데이터셋 저장소** | `worldinyj/opis-gold-benchmarks` (`main`, 커밋 `3de200d`, `approved: false`, `can_ship: false`) |
| **분할 기준** | `index/splits.json` 사건 단위 고정 분할 (`train` 23사건 / `valid=fold_2` 7사건 / `test` 8사건) |
| **라이선스** | `EXAONE AI Model License 1.1-NC` (모든 어댑터·파생물 명칭 `EXAONE` 접두어 준수, 외부 배포 금지) |

---

## 2. 테스트 실행 계획 매트릭스 (T0 ~ T6)

| 테스트 ID | 단계 | 목적 및 실행 내용 | 핵심 합격/판단 기준 | 상태 |
| :--- | :--- | :--- | :--- | :---: |
| **T0** | Phase 0~1 | 환경 구축, 4-bit 모델 다운로드, `chat_template` 패치, 전 행 prefix/토큰/무누수 검증, 골드 평가 드라이런 | prefix 일치 100%, 전체 시퀀스 ≤ 3,072, 사건 누수 0건, 골드 채점 F1=1.0 | **PASS (완료)** |
| **T1** | Phase 3 (사전) | **스모크 테스트 & 속도/메모리 벤치마크 (T1a / T1b / T1c + 2건 추론 검증)** — `configs/ta_smoke*.yaml` | OOM 없이 완주, loss 하강, `sec/iter`·메모리 실측, 어댑터 로드·추론·채점 연동 확인 | **PASS (최적 구성 확정)** |
| **T2-p** | Phase 2 (진단) | **`p_weak` 로그확률 진단 (`Base` vs `T3 ckpt 360 / 720`)** — `scripts/score_p_weak.py` (`valid` 169건, 단일 순전파) | 기본 모델 대비 파인튜닝의 판정 신호(`ROC-AUC`, `PR-AUC`, 캘리브레이션, `F1@0.5`) 변화 규명 | **완료 (`AUC 0.7497 → 0.7543`, `F1@0.5 0.2927 → 0.3721`)** |
| **T2** | Phase 2 | **0-Shot 생성 베이스라인 평가** — `valid` (`fold_2`, 169건), `preset=zero-shot` (`temp=0.6`, `top_p=0.95`, `seed=42`, `max_tokens=4096`), Oracle + Blind BM25 | 파인튜닝 전 생성 기준선 지표(JSON율, Pos F1, Quote Fidelity, 절단율) 확보 | 대기 |
| **T3** | Phase 3 (본학습) | **Exp 1 v2 (`ta_baseline_2048_v2`, 균형 46.8% 양성)** — `configs/ta_baseline_2048_v2.yaml` (`max_seq=2048`, `8L` Attn 4키, `lr=5e-5`, `iters=720` / 2.0 epochs, 0.5 epoch 간격 체크포인트 4개) + `valid` 생성 평가 | all-negative 붕괴 방지 + Positive F1·JSON 준수율·인용 일치율 확보 | **완료 (`Pos F1 0.3721`, `JSON 97.6%`)** |
| **T4** | Phase 4 | **Exp 2 v2 (`ta_cot_2048_v2`, 전략 A — Grounded CoT)** — `configs/ta_cot_2048_v2.yaml` (`data/mlx_2048_balanced/ta_cot`, T3와 동일 하이퍼파라미터 통제 A/B) | T3 대비 Positive F1 / Quote Fidelity / Hard Negative FPR 개선 여부 판정 | **완료 (`Pos F1 0.2353`, T3 열세)** |
| **T3 v3 (`W=16`)** | Phase 4 (돌파) | **Exp 3 v3 (`ta_v3_weighted`, `W=16` 판정 가중 + 비취약 단축 + `12L r=16`)** — `configs/ta_v3_weighted.yaml` (`720 iters`, 2.0 epochs) | **시나리오 A 달성:** `ROC-AUC ≥ 0.82`, `F1@0.5 ≥ 0.55` 돌파 여부 및 Blind BM25 일반화 검증 | **PASS (`JSON 100%`, `Pos F1 0.5714`, `Oracle AUC 0.9195` / `Blind AUC 0.8234`)** |
| **T5** | Phase 4 | **Exp 3b (`ta_v3_shuffled_weighted`, 발췌 셔플 + `W=16`) + Quote Snapper 검증** — `configs/ta_v3_shuffled_weighted.yaml`, `scripts/snap_quotes.py` | Quote Snapper 원문 일치율 100% 확보 + `Oracle` vs `Blind BM25` 격차 축소 확인 | **PASS (최종 승자: `Gen F1 0.6230`, `Blind AUC 0.8609`, `Quote 복구 74.7%`)** |
| **T6** | Phase 5 | **최종 Hold-out `test` 평가 (단 1회)** — 확정 최적 모델(`EXAONE-Deep-7.8B-OPIS-QLoRA`)로 `test` 8사건(204건) Oracle + Blind BM25 `p_weak`·생성·Quote Snapper 최종 채점 및 패키징 | 최종 일반화 성능 확정, `EXAONE-Deep-7.8B-OPIS-QLoRA` 패키징 완료 | **PASS (`Oracle AUC 0.9506 / Gen F1 0.7213`, `Blind AUC 0.8780 / 고정임계 F1 0.6667`)** |

---

## 3. 누적 정량 결과 비교표

### 3.1 학습·리소스 지표 (T1 / T3 / T4 / T5)

| 테스트 ID | 설정 파일 | `iters` (updates) | 피크 메모리 (GB) | 평균 속도 (`it/s` / `tok/s`) | 소요 시간 | Train Loss (초기 → 최종) | Valid Loss (최저) | 비고 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **T1a** | `configs/ta_smoke.yaml` (`16L`, 7키, 10.49M) | 16/80 중단 (2 upd) | Wired 10.3 GB (스왑 발생) | ~31~35s/it (`3→7 tok/s`) | 10m+ (조기 중단) | `2.752 → 1.978` | `2.198` (iter 1, 8건 `102.2s`) | 2,600 iters ≈ **22~25h** 예상 → 중단 |
| **T1b** | `configs/ta_smoke_t1b.yaml` (`8L`, Attn 4키, 1.70M, `3072`) | **16/16 완주** (2 upd) | 16GB 내 OOM 없음 | ~18~20s/it (`5→9 tok/s`) | ~7m 30s | `2.752 → 1.940` | `1.874 → 3.182` (4건 `50.4s`) | ~1.7x 가속, 어댑터 `6.5 MB`, 2,600 iters ≈ 13~14h |
| **T1c** | `configs/ta_smoke_t1c_2048.yaml` (`8L`, Attn 4키, 1.70M, **`2048`**) | **16/16 완주** (2 upd) | 16GB 내 OOM 없음 | **~14.4s/it** (`6→13 tok/s`) | **~5m 20s** | `2.766 → 1.975` | `1.894 → 3.260` (4건 `36.2s`, 소배치 분산) | **~2.3x 가속 vs T1a**, 1,944 iters(3 ep) ≈ **~8.2h** |
| **T3 (v2)** | `configs/ta_baseline_2048_v2.yaml` (`8L`, Attn 4키, `2048`, 양성 46.8%) | **720/720 (90)** | 16GB 내 OOM 없음 | `10~13 tok/s` (~14.5s/it) | **3h 33m** | `2.147 → 0.937~1.077` | **`0.853`** (`2.068→1.102→0.853`, 48건) | 4 ckpt (`180/360/540/720`) 완주 |
| **T4 (v2)** | `configs/ta_cot_2048_v2.yaml` (`8L`, Attn 4키, `2048`, CoT, 양성 46.8%) | **720/720 (90)** | 16GB 내 OOM 없음 | `20~25 tok/s` (~14.7s/it) | **3h 35m** | `2.007 → 0.601~0.708` | **`0.583`** (`2.129→0.748→0.583`, 48건) | 4 ckpt 완주; `val_loss` 최저이나 실제 F1은 T3 열세 |
| **T3 v3 (`W=16`)** | `configs/ta_v3_weighted.yaml` (`12L`, `r=16`, `5.11M`, `W=16`, 단축 비취약) | **720/720 (90)** | 16GB 내 OOM 없음 | `6~8 tok/s` (~18.7s/it) | **4h 00m** | `1.665 → 0.418~0.493` *(가중)* | **`1.016`** (`2.057→1.296→1.016`, 가중 48건) | 시나리오 A 돌파 (`AUC 0.9195`, `Gen F1 0.5714`) |
| **T5-b (Exp 3b, 셔플)** | `configs/ta_v3_shuffled_weighted.yaml` (`12L`, `r=16`, `W=16`, 발췌 셔플) | **720/720 (90)** | 16GB 내 OOM 없음 | `6~9 tok/s` (~18.9s/it) | **4h 03m** | `1.756 → 0.430~0.436` *(가중)* | **`1.023`** (`2.057→1.287→1.023`, 가중 48건) | **최종 승자 (`Blind AUC 0.8609`, `Gen F1 0.6230`)** |

### 3.2 `valid` (`fold_2`, 169건) 평가 지표 (T0 Dry-Run / T2 ~ T5)

| 테스트 ID | 모델 / 체크포인트 | 평가셋 | 디코딩 프리셋 | JSON 유효율 | 스키마 준수율 | 절단율 | Pos Precision | Pos Recall | **Pos F1** | **Macro F1** | **Quote Fidelity** | Hard Neg FPR | Rare FPR |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **T0 (Dry-Run)** | Gold 정답 자체 검증 | `ta_baseline/valid` | `direct` (gold) | 1.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | **1.0000** | **1.0000** | **1.0000** (65/65) | 0.0000 (0/145) | 0.0000 (0/33) |
| **T0 (Dry-Run)** | Gold 정답 자체 검증 | `ta_cot/valid` | `cot` (gold) | 1.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 | **1.0000** | **1.0000** | **1.0000** (65/65) | 0.0000 (0/145) | 0.0000 (0/33) |
| **T1b (2건 추론)** | `EXAONE-Deep-7.8B-ta-smoke-t1b` (2 upd) | `ta_baseline/valid` (2건) | `direct` (`max=768`) | 0.0000 | 0.0000 | 1.0000 (`</thought>` 미닫힘) | 0.0000 | 0.0000 | 0.0000 | 0.5000 | — | 0.0000 (0/2) | — |
| **T2 (0-Shot)** | Base 4-bit | `ta_baseline/valid` | `zero-shot` | — | — | — | — | — | — | — | — | — | — |
| **T3 (v2 ckpt 720)** | `EXAONE-Deep-7.8B-ta-baseline-2048-v2` | `ta_baseline/valid` (169건) | `direct` (`temp=0, max=768`) | **0.9763** (165/169) | **0.9704** (164/169) | **0.0237** (`</thought>` 100%) | 0.4211 | 0.3333 | **0.3721** | **0.6403** | **0.1875** (6/32) | **0.0759** (11/145) | 0.0909 (3/33) |
| **T4 (v2 ckpt 720)** | `EXAONE-Deep-7.8B-ta-cot-2048-v2` | `ta_cot/valid` (169건) | `cot` (`temp=0.6, max=1536`) | 0.9112 (154/169) | 0.8817 (149/169) | 0.0888 (`</thought>` 96.5%) | 0.4000 | 0.1667 | **0.2353** | **0.5749** | **0.1875** (3/16) | **0.0414** (6/145) | 0.0606 (2/33) |
| **T3 v3 (`W=16` ckpt 720)** | `EXAONE-Deep-7.8B-ta-v3-weighted` | `ta_baseline/valid` (169건) | `direct` (`temp=0, max=768`) | **1.0000** (169/169) | **1.0000** (169/169) | **0.0000** (`</thought>` 100%) | **0.5600** | **0.5833** | **0.5714** | **0.7494** | **0.2553** (12/47) | 0.0759 (11/145) | **0.0606** (2/33) |
| **T3 v3 (`W=16` + Quote Snapper)** | `EXAONE-Deep-7.8B-ta-v3-weighted` + `snap_quotes.py` (R1 게이트) | `ta_baseline/valid` (169건) | `direct` + `sim≥0.80` | **1.0000** | **1.0000** | **0.0000** | **0.5909** | 0.5417 | **0.5652** *(Raw `0.5714`)* | **0.7484** | **1.0000** (`33/33`, 복구 `70.2%`) | **0.0621** (9/145) | 0.0606 |
| **T5-b (Exp 3b, Raw)** | `EXAONE-Deep-7.8B-ta-v3-shuffled-weighted` | `ta_baseline/valid` (169건) | `direct` (`temp=0, max=768`) | **0.9941** (168/169) | **0.9941** (168/169) | **0.0059** (`</thought>` 100%) | 0.5135 | **0.7917** (`19/24`) | **0.6230** | **0.7700** | **0.3239** (23/71) | 0.1241 (18/145) | 0.0909 (3/33) |
| **T5-b (Exp 3b + Quote Snapper)** | `EXAONE-Deep-7.8B-ta-v3-shuffled-weighted` + `snap_quotes.py` (R1) | `ta_baseline/valid` (169건) | `direct` + `sim≥0.80` | **0.9941** | **0.9941** | **0.0059** | **0.5294** | **0.7500** (`18/24`) | **0.6207** | **0.7711** | **1.0000** (`53/53`, 복구 `74.7%`, 양성 91.9%) | 0.1103 (16/145) | 0.0909 |

### 3.3 `p_weak` 단일 순전파 진단 비교 (`valid` `fold_2`, 169건 — 양성 24 / 음성 145)

| 모델 / 체크포인트 | 소요 시간 | **`ROC-AUC`** | **`PR-AUC`** | `mean p_weak` (양성 / 음성) | `p50 / p90 / max` | **`F1 @ 0.5`** (`TP/FP/FN`) | 스윕 최적 F1 (`@ thr`, 낙관적) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Base (`EXAONE-Deep-7.8B-4bit`)** | 25m 53s | `0.7497` | `0.3234` | `0.9549 / 0.7770` | `0.936 / 0.996 / 1.000` | `0.2927` (`24 / 116 / 0`) | `0.3913 @ 0.9941` |
| **T3 v2 `ckpt 360` (1.0 ep)** | 26m 12s | `0.7474` | `0.3162` | `0.4305 / 0.2180` | `0.173 / 0.608 / 0.915` | `0.3529` (`9 / 18 / 15`) | `0.4000 @ 0.2689` |
| **T3 v2 `ckpt 720` (2.0 ep)** | 25m 44s | `0.7543` | `0.3201` | `0.3951 / 0.1970` | `0.165 / 0.547 / 0.881` | `0.3721` (`8 / 11 / 16`) | `0.4138 @ 0.2451` |
| **T3 v3 `ckpt 360` (1.0 ep, `W=16`)** | 26m 16s | **`0.8603`** | **`0.5778`** | `0.4239 / 0.1304` | `0.095 / 0.469 / 0.881` | **`0.4324`** (`8 / 5 / 16`) | **`0.5588 @ 0.2227`** |
| **T3 v3 `ckpt 720` (2.0 ep, `W=16`, Oracle)** | 26m 00s | **`0.9195`** | **`0.6484`** | **`0.5947 / 0.1175`** (5.1배) | `0.033 / 0.679 / 0.984` | **`0.5532`** (`13 / 10 / 11`) | **`0.6364 @ 0.2451`** |
| **T3 v3 `ckpt 720` (2.0 ep, `W=16`, Blind BM25)** | 26m 38s | `0.8234` | `0.4682` | `0.4117 / 0.1175` (3.5배) | `0.029 / 0.623 / 0.971` | `0.4186` (`9 / 10 / 15`) | `0.4941 @ 0.1067` |
| **T5-b Exp 3b `ckpt 720` (셔플, Oracle)** | 26m 39s | **`0.9151`** | `0.5787` | `0.6016 / 0.1826` (3.3배) | `0.119 / 0.679 / 0.818` | **`0.5614`** (`16 / 17 / 8`) | **`0.6462 @ 0.4688`** |
| **T5-b Exp 3b `ckpt 720` (셔플, Blind BM25)** | 27m 29s | **`0.8609`** | `0.4430` | `0.5057 / 0.1826` (2.8배) | `0.119 / 0.651 / 0.818` | **`0.4528`** (`12 / 17 / 12`) | **`0.5556 @ 0.3775`** |

### 3.4 최종 Hold-out `test` (8사건, 204건 — 양성 37 / 음성 167) 성적표 (`EXAONE-Deep-7.8B-OPIS-QLoRA`)

| 평가 조건 / 비교 기준선 | **`ROC-AUC`** | **`PR-AUC`** | **JSON 준수율** | **Precision** | **Recall** | **Positive F1** | **Macro F1** | **인용 일치율 (Post-Snap)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| *(참고)* `test` 빈도사전 | — | — | — | — | — | `0.4920` | — | — |
| *(참고)* `test` 임계 조정 빈도사전 | — | — | — | — | — | `0.5630` | — | — |
| *(참고)* Gemma 4 E4B Base 0-Shot (`test`) | `0.7790` | — | — | `0.5120` | `0.5530` | `0.5320` | — | `0.0%` |
| **EXAONE T6 Oracle `test` (`p_weak @ 0.50`)** | **`0.9506`** | **`0.8192`** | — | **0.9600** | 0.6486 | **`0.7742`** (`24/1/13`) | — | — |
| **EXAONE T6 Oracle `test` (`valid` 고정 임계 `0.4688`)** | **`0.9506`** | **`0.8192`** | — | **0.9333** | **0.7568** | **`0.8358`** (`28/2/9`) | — | — |
| **EXAONE T6 Oracle `test` (생성 Raw / R1 게이트)** | — | — | **97.55%** | **0.9167** / 0.9091 | **0.5946** / 0.5405 | **`0.7213`** / `0.6780` | **`0.8362`** / `0.8118` | **100.0%** (`32/32`, 복구 **86.8%**, 양성 **91.7%**) |
| **EXAONE T6 Blind BM25 `test` (`p_weak @ 0.50`)** | **`0.8780`** | **`0.6437`** | — | **0.9231** | 0.3243 | `0.4800` (`12/1/25`) | — | — |
| **EXAONE T6 Blind BM25 `test` (`valid` 고정 임계 `0.3775`)** | **`0.8780`** | **`0.6437`** | — | **0.7188** | **0.6216** | **`0.6667`** (`23/9/14`) | — | — |
| **EXAONE T6 Blind BM25 `test` (생성 Raw & R1 동일)** | — | — | **99.51%** | **0.8667** | 0.3514 | **`0.5000`** (`13/2/24`) | **`0.7135`** | **100.0%** (`24/24`, 복구 **92.3%**, 양성 **100.0%**) |

---

## 4. 단계별 상세 실행 기록

### T0: Phase 0~1 환경·모델·데이터 무결성 검증 — **PASS** (2026-12-07)
- **실행 명령:**
  - `scripts/inspect_model_and_tokens.py --patch-template`
  - `scripts/prepare_mlx_data.py --tokenizer-dir models/EXAONE-Deep-7.8B-4bit`
  - `scripts/evaluate_ta.py --dry-run-gold` (`ta_baseline/valid`, `ta_cot/valid`)
- **주요 실측 결과:**
  1. **아키텍처 실측 (32층):** Layer 0 `QuantizedLinear` 키 7종 확인 — `attn.attention.{q_proj,k_proj,v_proj,out_proj}`, `mlp.{c_fc_0,c_fc_1,c_proj}`.
  2. **템플릿 패치 검증:** 원본 템플릿의 첫 턴 `[|system|][|endofturn|]\n` 헤더 보존 + 마지막 `assistant` 턴 `</thought>` 유지 패치 적용 후, 전략 A·B 모두 `full_tokens[:len(prompt_tokens)] == prompt_tokens` 통과.
  3. **토큰 길이 실측 및 트리밍:** 원본 `gemini_t_a.jsonl` 935건 중 82건이 EXAONE 실측 3,072토큰을 초과(max 3,528)했으나, Phase 1에서 근거 문단과 정답 JSON을 보존한 채 발췌 하단 비근거 문단만 트리밍하여 **전 변형·전 행 ≤ 3,072** 달성 (`ta_baseline` max `3,071`, `ta_cot` max `3,072`).
  4. **Blind BM25 리콜 기준점:** 정답 문단 상단 고정 해제 시 순수 BM25의 양성 근거 회수율은 `valid` **70.83%**, `test` **54.05%**.
  5. **디스크 여유 공간:** 모델 다운로드(4.41 GB) 및 `.venv` 구축 후 잔여 여유 공간 **`37 GiB`**.

---

### T1: Phase 3 스모크 테스트 & 속도·메모리 벤치마크 — **PASS (병목 진단 및 연동 완료)** (2026-12-07)

#### T1a (`configs/ta_smoke.yaml` — `num_layers=16`, 전체 7 Linear 키, `10.486M` params, `max_seq=3072`)
- **실측 로그:**
  - `iter 1`: `val_loss = 2.198` (8 batches `102.18s` → 순전파 **12.8s/샘플**)
  - `iter 8`: `train_loss = 2.752` (`3 tok/s`), `iter 16`: `train_loss = 1.978` (`7 tok/s`)
- **시스템 메모리 진단 (`vm_stat`):** Wired 메모리 **10.27 GB**, 압축 메모리 4.19 GB, `Swapouts: 1,239,920`으로 16GB 통합 메모리 한계에 도달해 스왑 지연 발생.
- **판정:** `loss` 정상 하강은 확인했으나 `~31~35s/iter` (2,600 iters ≈ **22~25시간**)로 비효율적이어서 iter 16 확인 후 조기 중단하고 T1b로 전환.

#### T1b (`configs/ta_smoke_t1b.yaml` — `num_layers=8`, Attention 4키 `attn.attention.{q,k,v,out}_proj`, `1.704M` params, `max_seq=3072`)
- **실측 로그 (16/16 완주, Exit 0):**
  - `iter 1`: `val_loss = 1.874` (4 batches `50.42s` → 순전파 **12.6s/샘플**)
  - `iter 8`: `train_loss = 2.752` (`5 tok/s`)
  - `iter 16`: `val_loss = 3.182` (`51.74s`), `train_loss = 1.940` (`9 tok/s`)
  - 어댑터 저장 완료: `adapters/EXAONE-Deep-7.8B-ta-smoke-t1b/0000016_adapters.safetensors` (**6.5 MB**)
- **어댑터 추론·평가 파이프라인 연동 검증 (`results/t1b_smoke_infer_2.json`, 2건):**
  - 모델 + 어댑터 로드 → 패치된 `chat_template` 생성 → `evaluate_ta.py` 채점 전 과정 오류 없이 통과 (`last_gen=768 tok`, `46.96s/샘플`).
  - 단 2회 가중치 업데이트만으로는 `EXAONE-Deep-7.8B`의 장문 `<thought>` 생성 습관이 아직 바뀌지 않아 2건 모두 768토큰 내 `</thought>` 미도달(`truncated_before_json_rate=1.0`). 이는 **0-Shot 평가 시 `max_tokens=4096` 이상 필수**라는 계획서 6.1절 설계를 실측으로 재확인함.

#### T1c (`configs/ta_smoke_t1c_2048.yaml` — `max_seq=2048`, `num_layers=8`, Attention 4키, `lr=5e-5` + warmup, 16 iters)
- **데이터셋 재빌드 (`data/mlx_2048/`):** EXAONE 실제 토크나이저 기준 근거 문단·정답 JSON 무손실 유지, 하단 보조 문단만 트리밍 (`ta_baseline` train `p50=1,960 / max=2,047`, `ta_cot` `p50=1,972 / max=2,048`, 전 행 prefix 일치 통과, `eval_blind_bm25` 리콜 `valid 70.83% / test 54.05%` 유지).
- **실측 로그 (16/16 완주, Exit 0, 총 ~5분 20초):**
  - `iter 1`: `val_loss = 1.894` (4 batches `36.21s` → 순전파 **9.05s/샘플**, 3,072 대비 **~28% 단축**)
  - `iter 8`: `train_loss = 2.766` (`6 tok/s`)
  - `iter 16`: `val_loss = 3.260` (`39.43s`), `train_loss = 1.975` (`13 tok/s`) — 학습 순수 속도 **~14.4s/iter** (T1a 대비 **~2.3배 가속**).
  - 어댑터 저장 완료: `adapters/EXAONE-Deep-7.8B-ta-smoke-t1c/0000016_adapters.safetensors` (**6.5 MB**).

#### T1 핵심 교훈 및 본 학습(T3) 확정 설정 (`configs/ta_baseline_2048.yaml`)
1. **속도·메모리 최적점 확정:** `max_seq_length=2048` + `num_layers=8` + Attention 4키(`attn.attention.{q,k,v,out}_proj`) 조합으로 16GB M4에서 OOM 없이 **`~14.4s/iter`** 달성.
2. **`val_loss` 변동 원인 규명:** T1c에서 `warmup_init=1e-6` 1회 업데이트 직후에도 `val_loss`가 `1.894 → 3.260`으로 변동한 것은 학습률 불안정이 아니라 **`val_batches=4` 소표본 분산** 때문임. 본 학습에서는 `steps_per_eval: 648` (1 epoch 간격) + `val_batches: 64` (약 9.5분/회)로 안정성과 시간을 균형화하고, `save_every: 324` (0.5 epoch 간격, 체크포인트 6개) 저장 후 `evaluate_ta.py`로 실제 F1·인용 일치율을 직접 비교함.
3. **본 학습 스케줄 확정:** `3.0 epochs` (`iters=1944`, 243 updates, `warmup=24`, cosine decay `219`, `lr=1e-4`, `scale=2.0`) 기준 **총 약 8.2시간** 소요 예상.

---

### T3: Exp 1 v2 본 학습 (`configs/ta_baseline_2048_v2.yaml`) — **완료** (2026-12-07 21:11 ~ 2026-12-08 00:44, **3시간 33분**)
- **Gemma 4 M2 24GB 실험 로그(`gold/qlora/results_gemma4-e4b-it-qat4bit_mlx_m2-24gb.md`, R1~R7) 교훈 사전 반영:**
  - 원격 저장소의 R1~R3 결과에서 확인된 **all-negative 붕괴(Positive F1 = 0.000)**를 차단하기 위해 학습셋(`data/mlx_2048_balanced/ta_baseline`)을 **`pos × 2` + `neg × 0.4` (`loss_weight=1.0` 우선 유지) → `359건` (양성 168 / 음성 191, 양성 46.8%)**로 균형화하고 `lr=5e-5`, `2.0 epochs` (`720 iters` = 90 updates, `warmup=9`, cosine `81`) 적용.
- **학습 곡선 (OOM·발산 없이 전 구간 안정 수렴):**
  - `val_loss` (48건, 회당 ~7.5분): `iter 1: 2.068` → `iter 360 (1.0 ep): 1.102` → `iter 720 (2.0 ep): 0.853`
  - `train_loss`: `iter 40: 2.147` → `iter 120: 1.625` → `iter 360: 0.937` → `iter 720: 1.077` (`10~13 tok/s`)
  - 저장된 체크포인트 4종(`adapters/EXAONE-Deep-7.8B-ta-baseline-2048-v2/`): `0000180`, `0000360`, `0000540`, `0000720` (각 6.5 MB)
- **`ckpt 720` `valid` (`fold_2`, 169건) 전체 생성 평가 (`results/t3_v2_ckpt720_valid_full.json`, 소요 ~35분):**
  - **형식·안정성 달성:** `closed_thought_rate = 1.0000` (169/169), `json_valid_rate = 0.9763` (165/169), `schema_valid_rate = 0.9704` (164/169).
  - **판정 성능 (all-negative 붕괴 차단 확인):** `TP=8, FP=11, TN=134, FN=16` → **`Positive F1 = 0.3721`** (`P=0.4211`, `R=0.3333`), **`Macro F1 = 0.6403`**, `Hard Negative FPR = 0.0759`, `Rare Attribute FPR = 0.0909`.
  - **핵심 오류 분석 (다음 실험 T4 설계 근거):**
    1. **사건 편중 오탐:** 전체 `11 FP` 중 **`9 FP`가 단일 사건(`ROOT-024`: TP 5 / FP 9 / TN 9 / FN 0)**에 집중됨. 나머지 6개 사건(`ROOT-023, 026, 027, 028, 029, 030`)에서는 오탐이 단 2건(`FPR 1.5%`)이나 재현율이 낮음(`TP 3 / FN 16`).
    2. **인용 원문 일치율 저조 (`quote_fidelity_micro = 0.1875`, 6/32):** 전략 B(`</thought>\n{JSON}`)가 `EXAONE-Deep-7.8B`의 추론 단계를 생략하고 첫 토큰부터 바로 `vulnerable` 판정과 JSON을 직출력하도록 강제해, 원문 근거 탐색·검증 전에 판정이 먼저 확정되는 구조적 한계가 드러남 (`CO2`, `LA7` 등 근거 0건 `evidence: []` 양성 예측도 2건 발생).
    3. **비교 기준선(`fold_2` 빈도사전 F1 = `0.622`) 대비 미달:** 현재 `0.3721`은 1차 형식·균형 기준선이며, **`T4 (ta_cot`, 전략 A — `evidence → counter_evidence → decision` 순서의 Grounded `<thought>` CoT)** 및 **`ckpt 360`/`540` 비교 · `T2 (0-Shot)` 기준선 측정**으로 판정 F1과 인용 충실도를 함께 끌어올릴 필요가 있음.

---

### T4: Exp 2 v2 본 학습 (`configs/ta_cot_2048_v2.yaml`, Grounded CoT) — **완료 (T3 대비 열세 판정)** (2026-12-08 17:25 ~ 21:00, **3시간 35분** / 평가 **56분 3초**)
- **통제 A/B 설계:** T3 v2와 동일한 학습셋 분할(`359건`, 양성 46.8%) 및 하이퍼파라미터(`max_seq=2048`, `8L` Attn 4키, `lr=5e-5`, `720 iters` / 2.0 epochs)에서 출력 형식만 규칙 기반 Grounded `<thought>` (`1) 원문 취약 근거 → 2) 반증 확인 → 3) 종합 판정 → </thought>\n{JSON}`)으로 변경.
- **학습 곡선 (OOM·발산 없음):**
  - `val_loss` (48건): `iter 1: 2.129` → `iter 360 (1.0 ep): 0.748` → `iter 720 (2.0 ep): 0.583`
  - `train_loss`: `iter 40: 2.007` → `iter 160: 1.395` → `iter 360: 0.671` → `iter 720: 0.708` (`20~25 tok/s`, 총 `263.2k` 토큰)
- **`ckpt 720` `valid` (`fold_2`, 169건) 전체 생성 평가 (`results/t4_v2_ckpt720_valid_full.json`, `preset=cot`, `temp=0.6`, `top_p=0.95`, `max_tokens=1536`):**
  - **형식 지표:** `closed_thought_rate = 0.9645` (163/169), `json_valid_rate = 0.9112` (154/169), `schema_valid_rate = 0.8817` (149/169), 절단/파싱실패율 `8.88%`.
  - **판정 지표:** `TP=4, FP=6, TN=139, FN=20` → **`Positive F1 = 0.2353`** (`P=0.4000`, `R=0.1667`), **`Macro F1 = 0.5749`**, `Hard Negative FPR = 0.0414` (6/145), `Rare Attribute FPR = 0.0606` (2/33).
  - **인용 충실도:** `quote_fidelity_micro = 0.1875` (`3/16`), `pos_pred_all_quotes_valid_rate = 0.1000`.
  - **사건별 분포:** `ROOT-023(TN 24/FN 3)`, `ROOT-024(TP 1/FP 1/TN 17/FN 4)`, `ROOT-026(FP 1/TN 21/FN 2)`, `ROOT-027(TN 15/FN 3)`, `ROOT-028(TN 22/FN 6)`, `ROOT-029(TP 2/FP 1/TN 21)`, `ROOT-030(TP 1/FP 3/TN 19/FN 2)`.

#### T3 vs T4 통제 A/B 핵심 결론 및 원문 출력(`raw_output_preview`) 진단
1. **T3 (전략 B, Direct JSON)의 명확한 우세:** `Positive F1` (`0.3721` vs `0.2353`), `Macro F1` (`0.6403` vs `0.5749`), `JSON 유효율` (`97.6%` vs `91.1%`), 추론 속도(`35분` vs `56분`) 전 항목에서 T3가 T4를 앞섬. (단, T4는 `ROOT-024` 과잉 오탐 `9 FP → 1 FP` 억제에는 효과적.)
2. **`val_loss`와 실제 F1의 역상관 재확인:** T4의 `val_loss` (`0.583`)가 T3 (`0.853`)보다 훨씬 낮았으나, 실제 F1은 오히려 크게 하락함. 원문 출력 확인 결과, 음성 샘플의 반복적인 3줄 고정 `<thought>` 템플릿(`1) 원문 취약 근거: 해당 속성에 반하는 직접 인용 없음...`)을 LoRA가 강하게 암기하면서, **첫 토큰에서 곧바로 비취약 패턴으로 고착(Recall 33.3% → 16.7% 반감)**되고 `val_loss`만 인위적으로 낮아진 것이 원인임. 일부 양성(`TA-ROOT-026-CO4`, `TA-ROOT-024-DM2`)에서는 번호 반복 루프(`3)~10)`)도 발생.
3. **인용 원문 일치율(`18.75%`) 정밀 원인 규명 (`raw_output_preview` 실측):** 모델이 근거 문단을 완전히 지어내는 경우보다 **(a) 한글 1글자 오타(`원전운영자`→`원전원영자`, `작업허가서`→`작업허가조`), (b) 두 문단을 이어 붙여 단일 `quote`로 합침(`TA-ROOT-024-PA1`), (c) 인접 `span_id` 오지정** 때문에 엄격한 부분 문자열 검증에서 탈락하는 사례가 다수 확인됨.
4. **다음 개선 방향 (핵심 우선순위):**
   - **(1) 기준선 확보 (`T2` + `p_weak` AUC):** Base `EXAONE-Deep-7.8B-4bit` 0-Shot 및 T3 체크포인트(`180/360/540/720`)의 `p_weak`(판정 토큰 로그확률) AUC·F1을 먼저 측정해, 파인튜닝이 기본 모델의 판정 신호를 강화하는지 약화하는지(Gemma 4 R4~R6 패턴과 동일한지) 확인.
   - **(2) T3 v3 (짧은 비취약 답안 + 판정 토큰 가중 또는 1.0 epoch 조기종료):** T4의 합성 템플릿 CoT는 폐기하고, T3 Direct 포맷을 기반으로 `vulnerable=false`의 정형 `rationale`을 제거(`""`)해 판정 토큰 손실 비중을 높인 v3 실험으로 재현율·F1 개선.

---

### T2-p: `p_weak` 단일 순전파 진단 (`Base` vs `T3 ckpt 360 / 720`) — **완료** (2026-12-09, 각 ~26분)
- **실행 명령:** `scripts/score_p_weak.py` (`</thought>\n{"vulnerable":` 직후 EXAONE 토큰 `' true'`[`3424`]/`'true'`[`59676`] vs `' false'`[`5207`]/`'false'`[`88974`] 로그확률)
- **결과 파일:** `results/p_weak_base_valid.json`, `results/p_weak_t3_ckpt360_valid.json`, `results/p_weak_t3_ckpt720_valid.json`
- **핵심 해석:**
  1. **캘리브레이션 대폭 개선 & 신호 보존 확인:** 기본 모델은 추론 없이 직답 시 강한 `true` 편향(`mean pos 0.955 / neg 0.777`, `F1@0.5 = 0.2927`)을 보였으나, T3 v2 파인튜닝은 판정 순위 신호(`ROC-AUC: 0.7497 → 0.7543`)를 훼손하지 않으면서 확률 분포를 안정적으로 보정(`mean pos 0.395 / neg 0.197`, 양성:음성 2배 격차, `F1@0.5: 0.2927 → 0.3721`)함. `ckpt 720`의 `F1@0.5` 혼동행렬(`8/11/134/16`)은 실제 그리디 생성 평가(`results/t3_v2_ckpt720_valid_full.json`)와 1건 오차 없이 일치함.
  2. **판별력(`ROC-AUC ≈ 0.75`) 정체 원인 규명:** `F1@0.5`는 올라갔으나 **랭킹 자체(`ROC-AUC 0.7497 → 0.7543`, `PR-AUC 0.323 → 0.320`, 스윕 상한 `F1 0.4138`)는 거의 정체**되어 `fold_2` 빈도사전(`0.622`)에 크게 못 미침.
     - 원인 ① **판정 토큰 손실 희석 (~1%):** 균형 샘플링에도 불구하고 `rationale`+`evidence`가 손실의 ~99%를 차지해 LoRA가 전역 바이어스(캘리브레이션)와 JSON 형식만 학습하고 실질 판별 경계는 거의 움직이지 못함.
     - 원인 ② **협소한 학습 용량 (`0.022%` / 1.70M params, 상위 8층 Attention 전용):** 하위 24층과 MLP가 동결된 상태로는 복합 안전문화 속성 판별력 향상에 한계.
  3. **다음 돌파구 (T3 v3 설계):**
     - **비취약 단축 답안(`rationale: ""`, `evidence: []`) + 판정 토큰 손실 가중(`W=16`, 커스텀 MLX 로스 루프)**으로 판정 경계 자체(`ROC-AUC > 0.80`)를 끌어올리는 T3 v3 실험, 또는
     - **원본 `EXAONE-Deep-7.8B`의 본래 추론 능력(0-Shot 자유 `<thought>`, `max_tokens=4096`)**이 `ROC-AUC 0.75`를 얼마나 상회하는지 확인(T2 파일럿 30~50건).

---

### T3 v3: 판정 토큰 가중(`W=16`) + 비취약 단축 답안 + `12L rank=16` (`configs/ta_v3_weighted.yaml`) — **PASS (시나리오 A 돌파)** (2026-12-09 ~ 12-10, 학습 **4시간 0분**)
- **핵심 변경 (`scripts/train_weighted_lora.py` + `data/mlx_2048_v3/ta_baseline`):**
  - `offset+10`의 판정 토큰(`' true'`[`3424`] / `' false'`[`5207`])에 크로스엔트로피 가중치 **`W=16.0`** 직접 적용 (전 행 359 train + 169 valid 위치 100% 어설션 통과).
  - 비취약(`vulnerable=false`) 학습 답안을 `{"vulnerable": false, "rationale": "", "evidence": []}`로 단축, 양성 근거 `≤ 2` 제한.
  - LoRA 용량 3배 확장: `12 layers`, `rank=16`, `scale=2.0`, Attention 4키 (`5.112M` / `0.065%`).
- **학습 곡선 (OOM·발산 없음):**
  - 가중 `val_loss` (48건): `iter 1: 2.057` → `iter 360 (1.0 ep): 1.296` → `iter 720 (2.0 ep): 1.016`
  - 가중 `train_loss`: `1.665 → 0.538 (1.0 ep) → 0.418~0.493 (2.0 ep)` (`6~8 tok/s`)
- **`p_weak` 판별력 도약 (`results/p_weak_t3_v3_ckpt{360,720}_valid.json`):**
  - **Oracle `valid` (`fold_2`, 169건):** `ckpt 360` `ROC-AUC = 0.8603` (`PR-AUC 0.5778`, `F1@0.5 0.4324`) → **`ckpt 720` `ROC-AUC = 0.9195` (`PR-AUC 0.6484`, `mean pos 0.5947 / neg 0.1175` 5.1배 격차, `F1@0.5 0.5532`, 스윕 `0.6364 @ 0.2451`)**.
  - **Blind BM25 `valid` (`results/p_weak_t3_v3_ckpt720_blind_bm25_valid.json`, 정답 문단 상단 고정 해제 + BM25 자체 근거 회수율 70.8%):** **`ROC-AUC = 0.8234`** (`PR-AUC 0.4682`, `mean pos 0.4117 / neg 0.1175` 3.5배, `F1@0.5 0.4186`, 스윕 `0.4941 @ 0.1067`) — 정답 문단 힌트가 없고 양성 29.2%는 근거 문단 자체가 누락된 블라인드 조건에서도 Base Oracle(`0.7497`)·T3 v2 Oracle(`0.7543`)을 크게 상회해 **실질 일반화 성능 향상**을 입증함.
- **`ckpt 720` `valid` (`fold_2`, 169건) 전체 생성 평가 (`results/t3_v3_ckpt720_valid_full.json`, 소요 ~31분):**
  - **형식·안정성 100% 달성:** `json_valid_rate = 1.0000` (169/169), `schema_valid_rate = 1.0000` (169/169), `closed_thought_rate = 1.0000` (169/169), 절단율 **`0.0000`**.
  - **실제 생성 판정 성능:** `TP=14, FP=11, TN=134, FN=10` → **`Positive F1 = 0.5714`** (`P=0.5600`, `R=0.5833`), **`Macro F1 = 0.7494`**, `Hard Negative FPR = 7.59%`, `Rare Attribute FPR = 6.06%`. (T3 v2 `0.3721` 대비 **`+0.1993`**, T4 `0.2353` 대비 **`+0.3361`** 도약!)
  - **남은 2대 과제:**
    1. **인용 원문 일치율(`Quote Fidelity = 25.53%`, 12/47):** 1글자 오타·인접 `span_id` 오지정 보정을 위한 **결정적 원문 스냅 후처리기(Fuzzy Quote Snapper)** 구현 및 효과 실측.
    2. **Oracle vs Blind 격차(`ROC-AUC 0.9195 → 0.8234`) 축소:** 양성 발췌 순서를 셔플한 `ta_baseline_shuffled` + `W=16` 학습(Exp 3b) 후 최종 Hold-out `test` (204건) 단 1회 평가 진행.

---

### T5-a: 결정적 원문 인용 스냅 후처리기(`scripts/snap_quotes.py`) 검증 — **PASS** (2026-12-11)
- **설계 원칙:** 입력 발췌에 실제로 포함된 S0 문단 범위 내에서만 `Tier 0 (원본 일치)` → `Tier 1 (span_id 교정)` → `Tier 2 (유사도 ≥ 0.80 원문 연속 문자열 스냅, ≤ 200자)`를 적용하고, 임계 미달 인용은 전량 폐기(`dropped`, 할루시네이션 0%).
- **T3 v3 `ckpt 720` `valid` 47개 원시 인용 실측 (`results/t3_v3_ckpt720_valid_snapped.json`):**
  - 분해 결과: `exact 12` + `span_id_fixed 5` + `fuzzy_snapped 16` = **33개 복구 (복구율 `70.21%`, 기존 `25.53%` 대비 +44.7%p)**, `dropped 14`.
  - 후처리 후 **S0 원문 부분 문자열 일치율 `100.0%` (`33/33`)**, 양성 예측 25건 중 **22건(`88.0%`)**이 검증된 원문 인용 1건 이상 확보.
  - **Rule R1 근거 게이트** 적용(검증 인용 0건 양성 예측 3건 비취약 전환 → 중 2건이 실제 FP): `Precision: 0.5600 → 0.5909` (+3.1%p), `Hard Neg FPR: 7.59% → 6.21%`, `F1 = 0.5652` 유지.

### T5-b (Exp 3b): 발췌 셔플 + `W=16` 학습 (`configs/ta_v3_shuffled_weighted.yaml`) — **PASS (최종 승자 모델 확정)** (2026-12-11, 학습 **4시간 3분**)
- **학습 곡선 (OOM·발산 없음):**
  - 가중 `val_loss` (48건): `iter 1: 2.057` → `iter 360 (1.0 ep): 1.287` → `iter 720 (2.0 ep): 1.023` (`6~9 tok/s`)
- **Blind BM25 일반화 대폭 향상 (`results/p_weak_t5b_shuf_ckpt720_{valid,blind_bm25_valid}.json`):**
  - **Oracle `valid`:** `ROC-AUC = 0.9151`, `F1@0.5 = 0.5614`, 스윕 최적 `0.6462 @ 0.4688` (자연 임계 `0.5`와 거의 정렬).
  - **Blind BM25 `valid`:** **`ROC-AUC = 0.8609`** (T3 v3 `0.8234` 대비 **`+0.0375`**), **`F1@0.5 = 0.4528`** (`+0.0342`), 스윕 `0.5556 @ 0.3775` (`+0.0615`).
  - **`Oracle − Blind` AUC 격차 44% 축소 (`0.0961 → 0.0542`)**로 위치 편향 제거 효과 입증.
- **`valid` (`fold_2`, 169건) 전체 생성 + Quote Snapper 실측 (`results/t5b_shuf_ckpt720_valid_{full,snapped}.json`, 소요 33분):**
  - **Raw 생성:** `JSON/Schema 99.41%` (`168/169`), `</thought> 100%`, `TP=19 / FP=18 / TN=127 / FN=5` → **`Positive F1 = 0.6230`** (`P=0.5135`, `R=0.7917`, **`fold_2` 빈도사전 `0.622` 상회!**), **`Macro F1 = 0.7700`**, Raw Quote Fidelity `32.39%` (`23/71`).
  - **Quote Snapper + Rule R1 게이트 적용:** 원시 인용 **74.65% (`53/71`)** 복구 (`exact 23 + span_id_fixed 8 + fuzzy_snapped 22`, `dropped 18`), 후처리 **S0 원문 일치율 `100.0%` (`53/53`)**, 양성 예측 **91.89% (`34/37`)** 근거 확보, **`Positive F1 = 0.6207`**, **`Macro F1 = 0.7711`**.
- **최종 결정:** **`adapters/EXAONE-Deep-7.8B-ta-v3-shuffled-weighted` (`ckpt 720`) + `scripts/snap_quotes.py` (`min_similarity=0.80`)**를 최종 모델로 확정하고, 다음 단계인 **T6 Hold-out `test` (8사건, 204건) 단 1회 최종 평가**에 투입함.

---

### T6: 최종 Hold-out `test` (8사건, 204건) 단 1회 평가 및 어댑터 패키징 — **PASS (프로젝트 완료)** (2026-12-11 ~ 12-12)
- **최종 어댑터 패키지:** `adapters/EXAONE-Deep-7.8B-OPIS-QLoRA/` (`adapters.safetensors` 20 MB, `adapter_config.json`, `metadata.json` — `EXAONE AI Model License 1.1-NC`, `approved: false`, `can_ship: false`).
- **결과 파일:** `results/t6_test_oracle_{p_weak,gen,snapped}.json`, `results/t6_test_blind_bm25_{p_weak,gen,snapped}.json`.
- **핵심 성과:**
  1. **제로 드리프트 일반화 입증:** `valid` (`fold_2`)에서 사전에 고정한 임계값(`Oracle 0.4688`, `Blind 0.3775`)이 완전 미노출 `test`에서도 그대로 전역 최적점으로 전이됨 (`Oracle ROC-AUC = 0.9506`, `F1 = 0.8358`; `Blind BM25 ROC-AUC = 0.8780`, `F1 = 0.6667`).
  2. **기존 `test` 기준선 전면 상회 (Blind BM25 조건):** BM25 자체 근거 회수율이 `54.05%`(20/37)에 불과한 블라인드 실전 검색 조건에서도 **`Blind ROC-AUC = 0.8780`**, **`valid` 고정 임계 `F1 = 0.6667`**로 `test` 빈도사전(`0.492`), 임계 조정 빈도사전(`0.563`), Gemma 4 Base 0-Shot(`0.532` / `AUC 0.779`)을 모두 큰 폭으로 앞섬.
  3. **극도로 낮은 오탐률 & 100% 원문 근거 충실성:** 8개 미노출 사건 중 **7개 사건(`ROOT-004, 005, 013, 014, 020, 025, 037`)에서 오탐 `FP = 0`** (`Hard Negative FPR = 1.38%`, `Rare Attribute FPR = 2.63%`, `ROOT-037` 전수 비취약 25/25 정확 판정). Quote Snapper 적용 시 Blind `test` 원시 인용 **92.3% (`24/26`)** 복구, **S0 원문 일치율 100.0% (`24/24`)**, 양성 예측 **15/15 (100.0%)** 검증 근거 확보.
- **사건별 오류 분석 (`Oracle Gen` / `Blind Gen`):**
  - `ROOT-004`: `TP 6/FN 3/TN 17` (Blind: `TP 5/FN 4/TN 17`)
  - `ROOT-005`: `TP 3/FN 1/TN 19` (Blind: `TP 1/FN 3/TN 19`)
  - `ROOT-007`: `TP 2/FP 2/FN 3/TN 20` (Blind: `TP 1/FP 2/FN 4/TN 20` — 유일한 FP 2건: `LA8`, `WP4`)
  - `ROOT-013`: `TP 5/FN 3/TN 13` (Blind: `TP 3/FN 5/TN 13`)
  - `ROOT-014`: `TP 2/TN 27` (Blind: `FN 2/TN 27`)
  - `ROOT-020`: `TP 1/FN 2/TN 24` (Blind: `TP 1/FN 2/TN 24`)
  - `ROOT-025`: `TP 3/FN 3/TN 20` (Blind: `TP 2/FN 4/TN 20`)
  - `ROOT-037`: `TN 25` (Blind: `TN 25`, 0 FP)
- **실전 운용 권장 파이프라인 (2단계 추론):**
  - 1단계: `score_p_weak.py`로 `p_weak` 산출 후 `valid` 검증 임계값(`0.3775`) 이상을 취약 후보로 선별 (`Blind F1 = 0.6667`, `P = 71.9%`, `R = 62.2%`).
  - 2단계: 선별된 취약 후보에 대해서만 `</thought>\n{"vulnerable": true, ` 강제 프리픽스 생성 + `snap_quotes.py` (`min_similarity=0.80`)로 S0 원문 검증 인용(`100%` 일치) 부착.
  - 추가 성능 향상 여지: 현재 Blind BM25의 검색 회수율 상한(`54.05%`)이 최대 병목이므로, 추후 **하이브리드 검색(BM25 + 한국어 임베딩 리랭커)** 도입 시 Blind F1이 Oracle 수준(`0.77~0.84`)에 근접할 것으로 기대됨.

---

### 4.8 Phase A/B 실전 검증 및 중대 누수 감사 발견 (`v3` 길이 단축경로 적발 → `v4` 무누수 재설계)

#### (1) Phase A: 2단계 종단간 분석기(`scripts/analyze_case.py`) 검증 및 BPE 버그 수정
- 단일 사건 40속성 종단간 파이프라인(`Retrieval → Stage 1 p_weak → Stage 2 강제 생성 → Stage 3 Quote Snapper → JSON/Markdown 보고서`)을 `ROOT-029`로 실증.
- **버그 수정:** 1차 실행에서 강제 프리픽스 `</thought>\n{"vulnerable": true, `가 EXAONE BPE 병합 토큰 `738 (' "')`을 분할해 5/19건 `char 21` JSON 파싱 오류를 유발. 프리픽스를 `'</thought>\n{"vulnerable": true, "rationale": "'`로 교체 후 재검증(`ROOT-029_domain_bm25_analysis.md`, 12m46s)에서 **`char 21` 파싱 오류 0건**(19/20 정상 파싱, 1건 미종결은 Rule R1 게이트 차단), **S0 원문 100% 검증 인용 30건** 확보.

#### (2) Phase B: Blind 검색기 비교 및 도메인 특화 `domain_bm25` 개발 (`test` 미접촉, `cv_pool`/`valid` 검증)
- `intfloat/multilingual-e5-large` RRF 하이브리드 검색은 OPIS의 추상적 안전문화 정의와 구체적 사건조사 서술 간 간극 때문에 `valid` (`1984`토큰) 회수율이 기존 BM25(`58.33%`)보다 **오히려 하락(`50.00%`, 순수 dense `25.00%`)**하며 5분 이상 소요.
- 미검출 원인 분석 결과, 기존 BM25 상위권의 상당수를 **원안위 보고고시·법령, 표지, 80자 미만 단편, 그리고 Rule R4 금지 대상인 사후 개선조치/재발방지대책 문단**이 점유하여 실제 원인·미흡 근거 문단을 밀어냄을 확인.
- 이에 Rule R1(결함·원인·미흡 표현 가중) + Rule R4(법령·사후조치·단편 감점) + 길이 보정(`b=0.35`) 기반 **`domain_bm25`**를 `scripts/retrieval.py`에 구현(CPU 1.8초, 추가 메모리 0):

| 검색기 / 프롬프트 상한 | `cv_pool` (30사건, 108양성) Recall@any | `valid` (`fold_2`, 24양성) Recall@any | 비고 |
| :--- | :---: | :---: | :--- |
| `bm25` @ `1,984` tok (기존) | `49.07%` (53/108) | `58.33%` (14/24) | 사후조치·고시 문단 상위 점유 |
| `hybrid (e5-large 1:1)` @ `1,984` tok | — | `50.00%` (12/24) | 순수 dense `25.00%`, 316s 소요 → 폐기 |
| **`domain_bm25` @ `1,984` tok** | **`64.81%` (+15.74%p)** | **`70.83%` (+12.50%p)** | CPU 1.8초 |
| `bm25` @ `3,072` tok | `69.44%` (75/108) | `79.17%` (19/24) | — |
| **`domain_bm25` @ `3,072` tok** | **`80.56%` (+31.49%p)** | **`95.83%` (23/24, +37.50%p)** | 공식 `MAX_SEQ=3072` 추론 상한 |

#### (3) 중대 과학적 감사 발견: `v3` 프롬프트 길이 누수(Prompt-Length Shortcut) 적발
- `domain_bm25`를 라벨 무관 프롬프트 상한(`max_prompt_tokens=1984`, `scripts/build_blind_eval_set.py`)으로 생성해 기존 `EXAONE-Deep-7.8B-OPIS-QLoRA`(T5-b)의 Blind `valid` `p_weak`를 측정한 결과, 검색 회수율이 `58.3% → 70.8%`로 올랐는데도 **`ROC-AUC`가 `0.8609 → 0.5519`로 급락**하는 이상 현상을 포착.
- 즉각 전수 감사 결과, `scripts/prepare_mlx_data.py`의 `trim_user_excerpt_to_budget()`가 **`prompt + assistant <= 2048`**로 발췌를 절단하면서 치명적인 길이 단축경로가 유입되었음을 규명:
  - 양성(`pos`)은 정답 JSON(근거 인용 2건 포함)이 ~260~460토큰이므로 프롬프트가 ~1,530~1,670토큰으로 짧아짐.
  - 음성(`neg`, 특히 `--short-neg` 23토큰)은 프롬프트가 ~1,850~2,020토큰까지 길게 유지됨.
  - 그 결과 **모델 없이 `-len(prompt_tokens)`만 써도 아래의 비정상 AUC가 발생**하며, T5-b 모델이 `prompt < 1850 ⇒ 취약 / >= 1850 ⇒ 비취약` 지름길에 강하게 의존했음을 확인:

| 데이터셋 분할 | `POS` 평균 프롬프트 토큰 | `NEG` 평균 프롬프트 토큰 | `-prompt_len` 단독 AUC | 기존 T5-b `p_weak` AUC |
| :--- | :---: | :---: | :---: | :---: |
| `v3` Train (`ta_baseline_shuffled`) | `1,666.9` | `1,888.4` | **`0.9118` (누수)** | — |
| `v3` Valid Oracle | `1,532.4` | `1,851.4` | **`0.9687` (누수)** | `0.9151` |
| `v3` Valid Blind BM25 | `1,566.4` | `1,851.4` | **`0.9415` (누수)** | `0.8609` |
| `v3` Test Blind BM25 | `1,623.8` | `1,780.8` | **`0.7902` (누수)** | `0.8780` (동일 대역 `[1500..1820]`선 `0.6387`) |
| **진성 Blind `domain_bm25` (`1984` 고정)** | `1,813.8` | `1,825.5` | **`0.5254` (무누수)** | **`0.5519` (단축경로 붕괴 노출)** |

*(참고: 상류 `opis-gold-benchmarks/scripts/build_qlora_dataset.py`는 `EXCERPT_MAX_TOKENS=2048`로 정답과 무관하게 발췌를 자르므로 이 버그가 없으며, 당사 로컬 `prepare_mlx_data.py`에 `2048` 토큰 절단 로직을 추가하는 과정에서만 유입된 로컬 버그임. 또한 `TEST oracle` 동일 길이 대역 `[1500..1820]`에서는 T5-b가 `0.8637` vs 길이 단독 `0.6101`로 실제 의미 학습 신호도 존재함.)*

#### (4) 100% 무누수 `v4` 데이터셋 구축 및 자동 감사 게이트 통과 (`scripts/prepare_v4_leakfree.py`)
- **근본 수정:** `assistant_text`를 일절 참조하지 않고 모든 샘플의 프롬프트를 **동일 상한(`max_prompt_tokens=1664`)까지 타이트 패킹**하고, 학습·평가 모두 **`domain_bm25`**로 검색기 분포를 일치시켰으며, `train`/`valid_oracle`/`valid_blind`에 대해 **`0.40 <= -prompt_len AUC <= 0.60` 자동 실패 게이트**를 강제 적용.
- `data/mlx_2048_v4/manifest_v4.json` 검증 결과 (**전 분할 누수 완전 제거**):
  - `train` (359건): `pos_avg=1636.3` vs `neg_avg=1637.2`, **`-prompt_len AUC = 0.5011`**, `max_total = 2012 ≤ 2048`
  - `valid_oracle` (169건): `pos_avg=1645.9` vs `neg_avg=1649.2`, **`-prompt_len AUC = 0.5987`**
  - `valid_blind` (169건): `pos_avg=1649.8` vs `neg_avg=1649.2`, **`-prompt_len AUC = 0.5032`**, **`domain_bm25` 회수율 `70.83%` (17/24)**
- **다음 예정 단계 (T7):** `configs/ta_v4_leakfree.yaml`로 무누수 `v4` QLoRA 재학습(`720 iters`, 약 3.5시간) 수행 후, 진성 무누수 `valid` & Hold-out `test` 지표로 T5/T6 결과를 정식 대체 예정.
