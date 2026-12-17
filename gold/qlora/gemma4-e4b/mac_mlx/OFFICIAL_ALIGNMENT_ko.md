# 공식 Gemma 4 튜닝 문서 대비 정렬표

확인한 공식 문서(2026-12-06 KST에 다시 읽음):
- 튜닝 개요 https://gemma.ai/tuning/
- QLoRA 가이드 https://gemma.ai/tuning/qlora/ (ai.google.dev 의 Hugging Face QLoRA 가이드도 같은 설정)
- 모범 사례 https://gemma.ai/tuning/best-practices/
- Gemma 4 프롬프트 형식(채팅 템플릿, ai.google.dev)과 모델 카드 `google/gemma-4-E4B-it`

확인한 도구 소스: `mlx-lm 0.32.2`(키트가 고정한 버전). 확인한 위치는 `tuner/datasets.py`(ChatDataset의 mask_prompt), `tuner/trainer.py`(손실·누적·평가), `tuner/utils.py`(스케줄), `models/gemma4.py`(비전·오디오 가중치 제외).

## 1. 이전 키트(mac_mlx)는 공식 문서를 따랐나

**부분적으로 따랐습니다.** 근거는 `mac_mlx/lora_config.yaml`의 주석입니다.

공식을 따른 항목:
- 답 토큰에만 손실을 거는 completion-only 학습
- r = 16, alpha = 32
- 7개 projection 전부
- lr 1e-4 ~ 2e-4 범위

공식과 달랐던 항목:
- 유효 배치 8 (공식 16~32)
- dropout 0.05 (공식 0.0)
- warmup: 고정 10 스텝, 즉 갱신 수의 약 10%~25% (공식 3~5%)
- cosine 종점 lr × 0.1 (공식 HF cosine은 0으로 감)
- 길이 3072 (공식 예시 2048)

M2 계획서(`m2_plan/PLAN_M2_24GB_ko.md`)가 인용한 공식 문서는 배포 문서 `gemma.ai/deployment/mlx`뿐이었습니다. 튜닝 가이드는 직접 인용하지 않았습니다.

## 2. 항목별 비교 (이 키트 `make_config_gold.py`의 값)

| 항목 | 공식 문서 | 이전 mac_mlx | gold_bench (지금) | 차이와 이유 |
|---|---|---|---|---|
| 시작 체크포인트 | -it(instruction-tuned) | E4B-it QAT 4bit | 같음 | 일치 |
| 채팅 형식 | `<\|turn>system/user/model … <turn\|>`. 토크나이저 채팅 템플릿 사용 | 템플릿 사용 | 템플릿 사용. 렌더링 확인함: `<bos><\|turn>system\n…<turn\|>\n<\|turn>user\n…<turn\|>\n<\|turn>model\n{답}<turn\|>\n` | 일치 |
| 정지 토큰 | `<turn\|>`(106)와 `<eos>`(1) | config의 eos_token_id [1,106]에 의존 | 위에 더해 추론에서 `add_eos_token('<turn\|>')`를 명시 | 일치(보강) |
| 생각(thinking) 모드 | 시스템에 `<\|think\|>`를 넣으면 켜짐. 생각을 유지하려면 추론 예시를 50% 이상 섞으라고 권장 | 끔 | 끔(JSON 판정 과제). 학습 답에 생각 채널 없음 | 의도한 차이: 생각 기능은 유지하지 않음 |
| 손실 | 답 토큰만 | mask_prompt: true | 같음. mlx-lm은 마지막 assistant 앞까지(`<\|turn>model\n` 포함)를 마스킹. 손실은 답과 `<turn\|>`에만 걸림 | 일치 |
| 양자화 | bitsandbytes NF4 + double quant, bf16 계산 | MLX QAT 4bit | 같음 | **허용된 차이**: Mac에는 bitsandbytes가 없음. 대신 구글 QAT 4bit를 MLX로 변환한 모델을 씀(4bit에서 품질 손실이 더 작도록 학습된 체크포인트) |
| LoRA r / alpha | r=16, alpha=32 (JSON·분류는 r16, alpha 16~32) | 16 / scale 2.0 | 같음 | 일치(mlx의 scale = alpha/r) |
| LoRA dropout | 0.0 | 0.05 | **0.0** | 공식에 맞춤 |
| 대상 모듈 | q,k,v,o,gate,up,down. 비전·오디오 타워 제외 | 7개 | 7개. mlx-lm `gemma4.py`가 로드할 때 vision/audio 가중치를 버리므로 텍스트 디코더에만 적용됨 | 일치 |
| 층 임베딩(per-layer embeddings) | 고정 | 고정(LoRA는 linear에만) | 같음 | 일치 |
| 학습률 | 1e-4~2e-4, 예시 2e-4 | 1e-4 | **2e-4** | 공식 예시에 맞춤. 데이터가 작아 갱신이 fold당 약 40회뿐이라 상단 값을 씀. 과적합이 보이면 `LR=1e-4` |
| 유효 배치 | 16~32 (예시 2×8) | 1×8 = 8 | **1×16 = 16** | 공식에 맞춤. 메모리는 배치 1과 같음 |
| 스케줄 | cosine, warmup 3~5% | cosine(→lr×0.1), warmup 약 10스텝 | **cosine(→0), warmup 갱신의 5%** | 공식에 맞춤 |
| 에폭 | 1~3 (예시 1, 형식 준수를 강화하려면 2) | 2 | 기본 2. fold CV의 검증 손실 최저 체크포인트로 정함 | 범위 안 |
| 옵티마이저 | paged AdamW 8bit, weight decay 0.01 | AdamW(fp32 상태), 0.01 | 같음 | **차이**: MLX에는 8bit AdamW가 없음. LoRA 파라미터가 수십 MB라 fp32 상태여도 메모리 영향이 작음 |
| 그래디언트 클리핑 | max_grad_norm 1.0 | 없음 | **없음** | **차이**: mlx-lm 0.32.2 `lora`에는 클리핑 옵션이 없음(소스 확인). 작은 lr과 warmup으로 대신함. 손실이 튀면 LR을 낮출 것 |
| 정밀도 | bf16 | 모델 dtype(QAT 변환본 bf16 스케일) | 같음 | 실질적으로 같음 |
| gradient checkpointing | 예시에 있음 | 켬 | 켬 | 일치 |
| 최대 길이 | 예시 max_length 2048 | 3072 | **기본 2048**. 3072 변형도 만듦 | 2048은 공식 예시와 같고 M2 시간이 짧음. 3072는 골드 저장소 `MAX_SEQ_TOKENS`와 같음. 아래 3절 참고 |
| 검증 | 5~10% 홀드아웃, 에폭마다 평가, eval_on_start, 검증 손실 최저 체크포인트 | fold 검증, 100 iter마다 | fold 검증. 에폭당 2회 평가·저장, 1번째 iter에도 평가(mlx 동작). `./run.sh best`로 최저 체크포인트 선택. all30은 예시 8%를 홀드아웃 | 일치(사건 단위 fold라 더 엄격) |
| 데이터 규모 | LoRA SFT 500~5,000 예시 | fold당 약 590 | fold당 334~367 (single 2048, sample 가중) | **차이**: 골드 확정 라벨이 962행뿐이라 하단보다 적음. `WEIGHTING=none`이면 약 560개 |
| 재생(replay) 데이터 | 일반 지시 데이터 5~15% 섞기 권장 | 없음 | 없음 | **차이**: 한 과제 전용 어댑터이고 일반 대화 능력은 필요 없음. 형식이 무너지면 추가 검토 |
| RAG 상투문 누수 | 주의하라고 함 | — | 발췌 형식은 학습과 추론이 같음. 정답 근거 문단을 BM25 순위 그대로 둠(골드 저장소 T-A는 근거 문단을 맨 앞에 둠 → '첫 문단 = 근거'라는 단서가 생기므로 쓰지 않음) | 대응함 |
| 예시별 손실 가중치 | (TRL에서도 기본 없음) | — | mlx-lm 손실은 토큰 평균이고 예시별 가중치가 없음(소스 확인). 그래서 `sample`: 가중치 0.5 예시를 확률 0.5로 포함(고정 seed). `dup`/`none`도 제공 | 문서화한 차이 |

## 3. 남은 결정 (사용자)
1. **길이**: 2048(권장)과 3072.
   - 2048은 공식 예시와 같고 에폭당 2.6~2.9시간입니다(59 tok/s 가정).
   - 대신 정답이 긴 양성 예시가 fold당 3~5건 빠집니다(CV 풀 양성 128건 중 5건).
   - 3072는 빠지는 예시가 거의 없지만 에폭당 3.5~4.0시간이 걸립니다.
2. **형식**: single(권장)과 group.
   - group 2048은 양성의 약 20%가 길이 초과로 빠져서 권장하지 않습니다.
   - group 3072는 시간이 single 2048과 비슷하고 추론 호출이 18회/사건입니다(single은 40회).
3. **가중치**: sample(권장, 가장 빠름), none(데이터 전부 사용, 약 1.6배 시간), dup(약 2배 시간).
