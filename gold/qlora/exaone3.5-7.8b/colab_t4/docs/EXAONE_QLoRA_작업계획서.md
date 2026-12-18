# EXAONE-3.5-7.8B-Instruct QLoRA 작업계획서 (Colab T4)

| 항목 | 내용 |
|---|---|
| 문서 판 | v1.0 (2026-12-18) |
| 대상 작업 | KHNP 안전문화 40속성 취약 판정(T-A)을 EXAONE-3.5-7.8B-Instruct에 QLoRA로 학습 |
| 목적 | Qwen3-8B·Gemma 4 E4B와 **같은 조건**에서 비교할 세 번째 sLLM 결과 확보 |
| 실행 환경 | Google Colab 무료 T4 16GB(학습·채점) + Mac M2 24GB(데이터 빌드·검사·문서) |
| Drive 위치 | `내 드라이브/02_Dev/sLLM/exaone-qlora` (노트북 `exaone_qlora_colab.ipynb`를 Drive에서 Colab으로 열어 실행) |
| 정답셋 | `opis-gold-benchmarks` 커밋 **`1921921a`** (Qwen 실험과 같음) |
| 진행 기록 | [진행현황_및_결과기록.md](진행현황_및_결과기록.md) |

## 1. 결정 사항 (2026-12-18 사용자 결정)

1. **모델: EXAONE-3.5-7.8B-Instruct** (7.82B, 비추론형).
   - 후보 비교: EXAONE-Deep-7.8B(추론형, `</thought>` 템플릿 처리 부담, MLX 실험 있음), EXAONE-4.0-1.2B(너무 작음), EXAONE-4.5-33B(T4에 안 들어감). 2026년 LG 공개 모델은 33B 이상뿐이라 7~8B급은 3.5와 Deep뿐이다.
   - 비추론형이라 `{"vulnerable":` 다음 토큰으로 p_weak를 재는 Qwen 방식에 그대로 맞는다.
2. **정답셋 커밋: `1921921a`**. Qwen3-8B와 분할·라벨·발췌가 같아 수치를 직접 비교할 수 있다. Gemma(`619ed32ee7`)·EXAONE-Deep MLX(`3de200d`)와는 커밋이 달라 참고 비교만 한다.

## 2. 비교 조건 (Qwen3-8B와 같게 유지하는 것 / 다른 것)

| 항목 | Qwen3-8B (기준) | EXAONE-3.5-7.8B (이 실험) |
|---|---|---|
| 정답셋·분할 | 1921921a, train 361(균형화 후) / valid 183(fold_0) / test 204 | **같음** (로컬 빌드 확인) |
| 정답 형식 | short(판정 + 한 문장 + 근거 ≤2) | 같음 |
| 최대 길이 | 4096, 절단 0건 | 4096, 절단 0건 (EXAONE 토큰 중앙값 2,716, 최대 3,413 — Qwen보다 약 15% 짧음) |
| 레시피 | LR 5e-5, LoRA r16/α32, 7개 projection, 판정 가중 16, 유효 배치 8, 2에폭(92스텝) | 같음. projection 이름만 EXAONE식(`q/k/v/out_proj`, `c_fc_0/c_fc_1/c_proj`) |
| 양자화 | unsloth 사전 양자화 bnb 4bit | 허브 fp32 원본 → NF4(double quant) 사본을 Colab에서 1회 생성 |
| 채점 | p_weak = P(true)/(P(true)+P(false)), 임계 0.5, 사건 단위 bootstrap CI | 같음 (`eval_pweak.py` 동일) |
| 운영 조건 채점 | test 이후에 추가(BM25만, 조각) | **처음부터 포함** (valid만) |
| transformers | 5.26.0 | **5.1.0** (아래 §4-1) |

## 3. 진행 게이트

| 게이트 | 내용 | 통과 기준 | 실패 시 |
|---|---|---|---|
| **G0** 데이터(로컬) | 정답셋 1921921a로 `build_dataset.py`, `build_bm25only.py`, `build_windows.py` 빌드, 소형 모델 검사 | 분할 건수 Qwen과 같음, 절단 0, 판정 토큰 위치 실패 0, `TINY CHECK OK` | — |
| **G1** 환경·모델 | `verify_env.py`, `prequantize.py`(4bit 사본 Drive 저장 + 재로드 점검) | `G1b PASS`, `PREQUANT OK`, 로짓 NaN 없음 | transformers 버전·원격 코드 리비전 확인 |
| **G2** 벤치·스모크 | seq 4096 벤치, 8건 학습→저장→채점 | OOM 없음, 손실 유한, 어댑터 로드 채점 | `EMBED_ON_CPU=1` 또는 `MAX_LEN=3584`(최대 3,413이라 절단 없음) |
| 기준선 | 기본 모델 valid / valid-BM25 채점 | 기록만(판정 토큰 확률 합 확인) | 확률 합이 매우 낮으면 프롬프트·템플릿 재점검 |
| **G3** 학습 | v2 레시피 2에폭, 20스텝마다 Drive 저장 | 완주, 손실 하강, nan 지속 없음(초반 1~2스텝 GradScaler 건너뜀은 정상) | 끊기면 같은 셀 재실행(자동 재개) |
| **G4** 선택 | 체크포인트별 valid 채점 | 규칙: F1@0.5 최고 → AUC → 나중 스텝. 기본 모델보다 AUC·F1 모두 높을 것 | 판정 붕괴(예측 0건)면 판정 가중·LR 재검토 |
| 운영 조건 | 선택 체크포인트 × valid-BM25(필수), × 조각(선택) | 기록(Qwen: F1 0.895 → 0.651) | — |
| **G5** test | 선택 체크포인트·임계 0.5로 test **1회**, 기본 모델 test | 기록(Qwen: AUC 0.973, F1 0.816) | 다시 고르지 않음 |

## 4. 위험과 대응

### 4-1. 원격 모델 코드와 transformers 버전 (G0에서 발견·해결)
- EXAONE 3.5는 모델 코드가 허브에 있어 `trust_remote_code=True`가 필요하다. 실행되는 코드를 리비전 **`553ea250`**(2026-02-06, "Transformers v5" 대응판)으로 고정했고, 네트워크·셸·파일 쓰기 호출이 없는 것을 확인했다.
- 이 코드는 transformers **5.1.0** API에 맞춰져 있다. 로컬 소형 모델 검사 결과:
  - 5.26.0(Qwen 버전): `use_kernel_func_from_hub` import 실패(5.25부터 이름 변경).
  - 5.24.1: `create_causal_mask(input_embeds=…)` 인자 오류(5.2부터 이름 변경).
  - **5.1.0: 통과.** peft 0.22.0은 "5.6 미만 지원 예정 종료" 경고만 낸다.
- `kernels` 패키지 최신판이 있으면 5.1.0 import가 실패한다 → 노트북에서 제거한다.
- 원격 코드에 `get_input_embeddings`가 없어(임베딩 이름 `wte`) `enable_input_require_grads()`가 실패한다 → `common.patch_exaone_classes()`가 transformers의 `_input_embed_layer` 속성으로 `wte`를 가리키게 한다(가중치·연산 변화 없음).

### 4-2. 원본 31GB와 무료 Colab 끊김
- 허브 원본은 fp32 7개 샤드(각 5GB 이하, Colab RAM 12.7GB에서 즉석 양자화 가능). 세션마다 받지 않도록 G1에서 NF4 사본(약 5~6GB)을 Drive `models/`에 만든다.
- Qwen 실험에서 학습 중 세 번 끊겼다. 20스텝마다 Drive 저장, `run_config.json` 일치 시 자동 재개, 단계별 `.done` 표시로 대응한다.
- Drive 무료 15GB: 4bit 사본 약 6GB + 체크포인트 5개(개당 약 0.3GB 추정) + 로그. 다른 실험 폴더와 합산해 확인한다.

### 4-3. 학습·운영 불일치 (Qwen에서 확인된 문제)
- 정답셋 발췌는 취약 예제에만 정답 근거 문단을 맨 앞에 넣었다. BM25만 쓰면 valid 취약 50건 중 21건만 근거가 발췌에 들어간다(EXAONE 빌드에서도 같음).
- 그래서 공식 점수(valid/test)와 함께 **valid-BM25 점수를 같은 표에 보고**한다. 개선(조각 형식 재학습 등)은 이 실험의 범위 밖이며 Qwen 방안 B 결과를 보고 정한다.

### 4-4. 라이선스
- EXAONE AI Model License 1.1-NC: 연구 목적 사용, 외부 배포 금지, 파생물 이름에 `EXAONE` 포함. 어댑터·4bit 사본은 저장소에 올리지 않는다(결과 JSON은 점수만).

## 5. 일정 추정 (T4, Qwen 실측에서 환산)

| 단계 | 추정 |
|---|---|
| G1 다운로드 31GB + 양자화 + 저장 | 30~40분 |
| G2 벤치 + 스모크 | 약 15분 |
| 기준선 2회 | 약 25분 |
| G3 학습 92스텝 | 약 2.5~3시간 (Qwen 2시간 53분, EXAONE 입력이 약 15% 짧음) |
| G4 체크포인트 5개 채점 | 약 1시간 |
| BM25 채점 / 조각 채점(선택) | 12분 / 약 2시간 |
| G5 test 2회 | 약 25분 |

무료 Colab 하루 사용량으로는 G1~기준선(1일차), G3~G4(2일차), 운영 조건·G5(3일차)로 나누는 것이 안전하다.

## 6. 산출물
- `results/colab/exaone35-7.8b-ta-4096/`: 채점 JSON(점수만)·`requirements-colab.lock`
- `docs/진행현황_및_결과기록.md`: 게이트별 실측, Qwen·Gemma와의 비교표
- 결과보고서(선택): Qwen 보고서 형식(`reports/v1_YYYYMMDD/`)을 따른다.
