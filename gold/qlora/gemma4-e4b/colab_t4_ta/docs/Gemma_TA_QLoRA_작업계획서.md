# Gemma 4 E4B QLoRA 작업계획서 — Qwen·EXAONE과 같은 조건(1단계)

| 항목 | 내용 |
|---|---|
| 버전 | v1.0 (2026-12-18) |
| 목적 | Gemma 4 E4B를 Qwen3-8B·EXAONE-3.5-7.8B와 **같은 데이터·레시피·채점**으로 학습해 세 모델을 직접 비교 |
| 다음 단계 | 2단계: Qwen·EXAONE을 Gemma 기존 조건(BM25 발췌, 정답 근거를 앞에 넣지 않음)으로 다시 학습 |
| 코드 | `gold/qlora/gemma4-e4b/colab_t4_ta/` (EXAONE 파이프라인에서 모델 부분만 교체) |
| Drive | `내 드라이브/02_Dev/sLLM/gemma-ta-qlora` (기존 `gemma-qlora`와 별도) |

## 1. 배경
- 기존 Gemma 실험(맥 MLX R1~R28, Colab 병렬)은 BM25 발췌·2048토큰·3-fold 교차검증 조건이었다. Qwen·EXAONE은 원래 T-A 발췌·4096토큰·valid 183건·test 204건이다. 그래서 숫자를 바로 비교할 수 없었다.
- 정답셋 커밋 차이(619ed32ee7 vs 1921921a)는 문서만 다르고 라벨과 분할은 같다. 핵심 차이는 발췌 구성이다. T-A는 취약 예제의 정답 근거 문단을 맨 앞에 둔다(EXAONE 진행현황 §3-10).
- 같은 183건을 BM25 발췌로 채점해 Colab 결과끼리 비교하면 세 모델의 점수는 비슷하다. Gemma QAT는 AUC 0.863·F1 0.659, Qwen은 0.841·0.651, EXAONE은 0.850·0.613이다. Mac MLX 시드 0의 0.899·0.735는 시드 한 번에서 나온 결과다. 학습 조건이 아직 달라 결론을 낼 수 없다.
- 사용자 결정(2026-12-18):
  - 1단계: Gemma를 Qwen·EXAONE 조건에 맞춰 학습한다.
  - 2단계: Qwen·EXAONE을 Gemma 조건으로 다시 학습한다.
  - 기본 모델은 기존 실험과 같은 QAT 가중치를 쓴다.

## 2. 같게 맞춘 것

| 항목 | 값 | Qwen·EXAONE과 |
|---|---|---|
| 정답셋 | opis-gold-benchmarks 1921921a | 같음 |
| 데이터 | train 361(취약 116) / valid 183(50) / test 204(37), T-A 원래 발췌 | **같음**(EXAONE 데이터와 ID·메시지·라벨·가중치 일치 확인) |
| 운영 조건 세트 | valid BM25만 183건 | 같음(토큰 수 기록 외 동일) |
| 최대 길이 | 4096 (Gemma 최대 3,602, 절단 0) | 같음 |
| 레시피 v2 | LR 5e-5, LoRA r16/α32, 7개 projection, 판정 가중 16, 유효 배치 8, 2에폭 92스텝, 20스텝마다 저장, seed 42, fp16, adamw 8bit | 같음 |
| 채점 | p_weak = P(true)/(P(true)+P(false)), 임계 0.5, AUC·F1·사건 단위 bootstrap CI | 같음 |
| 선택 규칙 | valid F1@0.5 최고 → AUC → 나중 스텝, test 1회 | 같음 |
| 패키지 | transformers 5.26.0, peft 0.22.0, accelerate 1.16.0, datasets 5.2.0, bitsandbytes 0.50.2 | Qwen과 같음(EXAONE은 원격 코드 때문에 5.1.0) |

## 3. Gemma라서 다른 것
| 항목 | 내용 | 이유 |
|---|---|---|
| 기본 모델 | `google/gemma-4-E4B-it-qat-q4_0-unquantized` (리비전 476025a0) | 기존 맥·Colab Gemma 실험과 같은 QAT 가중치. Apache-2.0, 접근 승인 불필요 |
| 로드 | `AutoModelForImageTextToText`로 불러와 비전·오디오 타워 제거. attention은 텍스트 SDPA, 오디오 eager | Gemma 4는 멀티모달 모델이다. 오디오 모델이 SDPA를 지원하지 않는다(로컬 검사에서 발견) |
| 메모리 | 층별 임베딩(PLE, fp16 5.25GB)을 CPU에 두고 조회 결과만 GPU로 보냄 | 기존 Gemma Colab I4 해결책. T4 VRAM 확보 |
| kbit 준비 | `prepare_model_for_kbit_training` 사용 안 함 | PLE가 fp32 10.5GB로 바뀌어 OOM(기존 I4) |
| LoRA 대상 | `language_model.layers.N` 아래 q/k/v/o, gate/up/down만(정규식) | 비전·오디오 타워에 같은 이름의 모듈이 있음 |
| 4bit 사본 | 저장하지 않음. 매 세션 허브에서 받아 즉석 양자화 | PLE 때문에 사본도 약 10GB여서 무료 Drive에 부담 |
| 판정 토큰 | ` true`=1847, ` false`=2416, 종료 `<turn|>` | 토크나이저 |
| 조각 세트 | 2,640조각(EXAONE 2,444) | 조각을 실제 토큰 수로 나누므로 토크나이저마다 다름(선택 단계) |

## 4. 단계와 통과 기준
| 게이트 | 내용 | 통과 기준 |
|---|---|---|
| G0 (로컬) | 데이터 빌드, 순수 함수 테스트, 소형 Gemma 4 모델 검사 | 데이터가 EXAONE과 일치, 절단 0, `TINY CHECK OK` |
| G1 | verify_env, check_load | `G1b PASS`, `LOAD OK`, 로짓 NaN 없음 |
| G2 | seq 4096 벤치, 스모크 학습·채점 | OOM 없음, 손실 유한 |
| 기준선 | 기본 모델 valid, BM25만 valid | 기록 |
| G3 | 학습 v2 92스텝 | 완주, 손실 하강, NaN이 계속되지 않음 |
| G4 | 체크포인트 채점 → 규칙대로 선택 | 기본 모델보다 나음 |
| 운영 | 선택 체크포인트 × BM25만(필수), 조각(선택) | 기록 |
| G5 | test 1회 | 기록, Qwen·EXAONE과 비교 |

## 5. 위험과 대응
- **fp16 넘침**: Gemma는 활성값이 커서 fp16에서 넘칠 수 있다. 기존 Colab Gemma 학습은 fp16으로 완주했고, GradScaler가 넘친 스텝을 건너뛴다. 로드 점검에서 로짓에 NaN이 나오면 중단하고 점검한다.
- **세션마다 16GB 다운로드**: 익명 다운로드는 속도가 제한될 수 있다. 느리면 Colab 보안 비밀에 `HF_TOKEN`을 추가한다.
- **PLE CPU 조회 속도**: 기존 실험은 2048토큰에서 5.1초/iter였다. 4096토큰에서는 느려질 수 있어 G2 벤치로 확인한다.
- **Gemma test 열람 이력**: 이전 레시피(lr3e5, BM25 발췌)로 test를 채점한 적이 있다. 이번 1단계는 데이터 조건이 다르며, 보고서에 그 사실을 함께 적는다.
