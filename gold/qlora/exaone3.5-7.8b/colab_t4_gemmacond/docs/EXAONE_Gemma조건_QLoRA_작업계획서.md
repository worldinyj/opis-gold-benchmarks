# EXAONE-3.5-7.8B QLoRA 작업계획서 — Gemma 학습 조건(2단계, EXAONE 편)

| 항목 | 내용 |
|---|---|
| 버전 | v1.2 (2026-12-20): 세 모델 test 채점 규칙 추가(마지막 장) |
| 목적 | EXAONE-3.5-7.8B를 Gemma 4 E4B와 **같은 데이터·레시피·채점**(BM25 발췌, 실사용 조건)으로 학습해 Gemma·Qwen과 직접 비교 |
| 순서 | 1단계: Gemma를 Qwen·EXAONE 조건으로(PR #3, **완료**). 2단계: Qwen(PR #4, **완료**) → **EXAONE(이 문서)을 Gemma 조건으로** |
| 코드 | `gold/qlora/exaone3.5-7.8b/colab_t4_gemmacond/` |
| 실행 | **Kaggle 무료 T4**(`kaggle/`, 비공개 Dataset `exaone-gemmacond-bundle`). Colab판(`colab/`)은 예비로 남김 |

## 1. Gemma 조건이란
Gemma Colab QAT 실행(`gemma4-e4b/colab_t4`, 결과보고서 v1.1)에 쓴 조건이다. 아래 값을 그대로 쓴다.

| 항목 | 값 |
|---|---|
| 정답셋 | 619ed32ee7 (1921921a와 라벨·분할 동일, 문서만 다름) |
| 데이터 | gold_bench `single_s2048_sample_v2_inf`: 추론 때와 같은 BM25 발췌(정답 근거를 일부러 넣지 않음), 취약 예제 2배 복제, 비취약 0.5 표집 |
| 분할 | fold_0: train 269(고유 203) · valid 196(취약 62, 사건 8개) · test 207(취약 38) |
| LoRA | r16, α32, dropout 0, q/k/v/o + gate/up/down |
| 학습 | LR 2e-5, warmup 5%(3회) → cosine 0, 2에폭 544 iters = 갱신 68회, 배치 1 × 누적 8, AdamW wd 0.01, fp16 + GradScaler |
| 손실 | balanced: 판정 외 정답 토큰 평균 CE + 2 × 판정 토큰 CE |
| 데이터 순서 | 길이순 정렬 후 에폭마다 seed 0으로 섞음(MLX iterate_batches와 같음) |
| 채점 | 최종 어댑터, 프롬프트 + 공통 접두(`{"vulnerable":`), 마지막 로짓 fp32, p_weak = P(true)/(P(true)+P(false)), 임계 0.5 |
| 비교 기준 | Gemma QAT s0 Colab: valid 196 AUC 0.861 · F1 0.667(37/12/25). Qwen s0: AUC 0.731 · F1 0.543(44/56/18) |

## 2. 구현 방식
- Gemma Colab 코드(`colab_qlora_lib.py`, `train_colab.py`, `score_colab.py`)를 복사하고, 모델마다 다른 부분만 프로필(`GC_PROFILE`)로 뺐다. 학습 루프·손실·스케줄·순서·점수 계산은 원본 그대로다.
- 소형 검사가 원본 함수와 새 함수의 출력(데이터 순서, 학습률 68회, 손실)이 같은지 직접 비교한다.
- Qwen 편(`qwen3-8b/colab_t4_gemmacond`)의 코드에 `exaone3.5-7.8b` 프로필과 4bit 사본 준비(`prequantize.py`)를 더했다. 학습 루프는 같다.

## 3. EXAONE이라서 다른 것
| 항목 | 값 | 이유 |
|---|---|---|
| 기반 모델 | `LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct` 리비전 553ea250의 NF4 4bit 사본 | EXAONE T-A 실험과 같은 원본·양자화. Drive `exaone-qlora/models/`의 기존 사본을 검사 후 재사용하고, 없으면 새로 만듦 |
| 토큰화 | 프롬프트와 정답을 따로 토큰화해 이음 | 한 번에 토큰화하면 `[|assistant|]`의 `]`와 정답의 `{`가 한 토큰으로 붙어 추론 프롬프트와 달라짐. T-A 실험도 같은 방식. 정답 뒤 종료 표시는 템플릿 그대로(`[|endofturn|]`과 줄바꿈) |
| 판정 토큰 | 공통 접두 6토큰, true=3424, false=5207 | 토크나이저. Gemma·Qwen은 접두 4토큰 |
| 글자 정규화 | NFKC(토크나이저 기본 동작) | 전각 문자 등이 통일됨. 입력 텍스트 파일은 Gemma와 같음 |
| 최대 길이 | 2048 (Gemma와 같음) | 같은 텍스트가 EXAONE 토큰으로 최대 1,816. 잘림 없음 |
| LoRA 대상 | q/k/v/out_proj + c_fc_0/c_fc_1/c_proj | Gemma의 7종과 같은 역할, 이름만 다름. trainable 약 41.9M |
| 패키지 | **transformers 5.1.0**, peft 0.22.0, bitsandbytes 0.50.2, kernels 제거 | 원격 코드가 5.1.0 API 기준. Qwen·Gemma 노트북(5.26.0)과 런타임을 섞지 않음 |
| 라이선스 | 1.1-NC | 어댑터·4bit 사본은 저장소에 올리거나 공유하지 않음 |

### 3-1. Kaggle에서 실행하는 방식
| 항목 | 내용 |
|---|---|
| 실행 | Save & Run All 한 번으로 4bit 변환 → 스모크 → 기준선 → 학습 → 채점·비교까지 백그라운드 실행 |
| GPU | T4 x2를 고르고 한 장만 사용(Gemma·Qwen의 Colab T4와 같은 GPU). P100이면 1번 셀이 멈춤 |
| 모델 | 세션마다 허브 원본(리비전 553ea250)을 받아 같은 설정(NF4, double quant)으로 변환. 임시 디스크에만 둠 |
| 중단 대비 | 단계 실패 시 예외로 끝내지 않고 남은 단계를 건너뜀. 이전 버전의 Output을 Input으로 붙이면 마지막 체크포인트부터 이어감 |
| Colab과 다른 점 | torch 등 기본 설치 버전이 다를 수 있음. 설치 목록(`requirements-kaggle.lock`)을 결과에 남겨 대조 |
| 공개 범위 | 노트북·Dataset 모두 비공개 유지(보고서 발췌, EXAONE 어댑터 포함) |

## 4. 단계와 통과 기준
| 게이트 | 내용 | 통과 기준 |
|---|---|---|
| G0 (로컬) | 데이터 해시, 소형 EXAONE 검사 | Gemma 데이터와 해시 일치, `TINY CHECK OK` |
| G1 | 스모크 8 iters | OOM 없음, `PREQUANT OK`, LoRA 7종, trainable 약 41.9M, sec/iter 기록 |
| 기준선 | 기본 모델 valid 196 | 기록 |
| G2 | 학습 fold_0 seed 0, 544 iters | 완주, 손실 하강, 갱신 건너뜀이 계속되지 않음 |
| G3 | 최종 어댑터 valid 196 채점, Gemma·Qwen과 비교 | 기록(사건 단위 bootstrap 95% 구간 포함) |
| 선택 | seed 1, fold_1·fold_2 | 시간이 되면. Gemma Colab은 fold_0 seed 0만 있음 |

## 5. 해석할 때 주의
- valid 196건, 사건 8개라 차이가 작으면 구분이 안 된다. bootstrap 구간이 0을 포함하면 "차이 없음"으로 적는다.
- Gemma 맥(MLX) s0 결과(AUC 0.899)는 다른 계산 환경이다. 같은 Colab 환경끼리만 비교한다.
- 레시피는 Gemma에 맞춘 값이다. 이 결과는 '같은 조건에서의 비교'이지 각 모델의 최고 성능 비교가 아니다.
- 이전 T-A 학습 EXAONE의 BM25 점수(0.850/0.613)는 발췌가 달라 이 결과와 나란히 비교하지 않는다.
- test(207)는 이번 단계에서 채점하지 않는다. 세 모델을 모두 학습한 뒤 한 번에 결정한다.

## 부록. 2단계 세 모델 test 채점 규칙 (채점 전에 확정)
| 항목 | 규칙 |
|---|---|
| 대상 | Gemma4-E4B QAT s0, EXAONE-3.5-7.8B s0, Qwen3-8B s0의 최종 어댑터(fold_0) |
| 데이터 | `single_s2048_sample_v2_inf` test 207건(취약 38, 사건 8). 학습·valid 사건과 겹치지 않음 |
| 판정 | p_weak 0.5 이상. test로 임계값이나 체크포인트를 고르지 않으며 최적 임계값 F1도 계산하지 않음 |
| 지표 | AUC, F1, 정밀도, 재현율, 세 모델 간 차이의 사건 단위 bootstrap 95% 구간(2,000회, seed 0) |
| 시작 조건 | valid 사건 2건(ROOT-001·011, 41속성)을 다시 채점해 기록값과 확률 차이가 평균 0.02·최대 0.10 이하. 한 모델이라도 넘으면 test를 열지 않음 |
| 승인 | 노트북의 `CONFIRM_TEST`를 사용자가 True로 바꿔야 채점 |
| 1회 원칙 | 어댑터·test 데이터 해시를 `protocol.json`에 기록. 이어서 실행할 때 다르면 멈추고, 끝난 채점은 다시 하지 않음 |
| 환경 | Kaggle T4. 모델별로 학습 때의 transformers·bitsandbytes 버전(Gemma 5.25.1·0.51.0, Qwen 5.26.0·0.50.2, EXAONE 5.1.0·0.50.2). torch는 Kaggle 기본 |

**test의 한계**: 완전히 처음 보는 시험지는 아니다.
- 같은 test 207건을 이전 맥(MLX) Gemma 실험에서 여러 번 채점했다(예: lr 3e-5 F1 0.675 / AUC 0.914). 이번 레시피(lr 2e-5)는 그 뒤에 정한 것이라, 공통 레시피 자체가 test의 영향을 간접적으로 받았을 수 있다. 영향이 있었다면 Gemma에 유리한 쪽이다.
- 1단계 test 204건도 같은 사건 8건이다(발췌는 다름).
- 이번에 쓰는 세 어댑터는 아직 test로 채점한 적이 없다.
