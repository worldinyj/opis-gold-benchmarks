# gold_bench: opis-gold-benchmarks 골드로 Gemma 4 E4B QLoRA (M2 Mac용)

이 키트가 하는 일: 골드 저장소 데이터 → 학습 데이터 → MLX QLoRA 학습 → 추론 → 채점.

- 골드 저장소: `worldinyj/opis-gold-benchmarks`, 커밋 `619ed32e`로 고정(`gold_pin.json`). 필요한 파일만 `gold_snapshot/`에 들어 있어 인터넷 없이도 데이터를 다시 만들 수 있습니다.
- 공식 문서와 맞춘 설정, 그리고 차이: `OFFICIAL_ALIGNMENT_ko.md`
- 데이터와 기준선 수치: `sft_data/*/manifest.json`, `results/baselines/baselines.md`

## 준비물
- Apple Silicon Mac (M2 24GB 기준), macOS 14 이상, 전원 연결
- **디스크 여유 약 25GB**. 대략의 내역:
  - 기반 모델 약 7GB (`mlx-community/gemma-4-E4B-it-qat-4bit`, 처음 학습할 때 자동으로 받음)
  - 가상환경 약 2GB
  - 어댑터 체크포인트: 학습 1회에 수백 MB, fold 4개와 최종을 합치면 수 GB
  - 데이터·로그 약 0.5GB
  - 나머지는 여유분
- `uv` (`brew install uv`). 없으면 python3.12의 venv를 씁니다.

## 지켜 주세요
- 모든 명령은 **터미널(Terminal.app) 창에서 직접, 앞에서(foreground)** 실행합니다.
  - `nohup`, `&` 같은 백그라운드 실행은 쓰지 않습니다.
  - 중단은 `Ctrl+C`로 합니다.
  - 학습 중 잠자기는 스크립트가 `caffeinate -i`로 막습니다. 덮개는 열어 둡니다.
- **시스템 설정(`sysctl iogpu.wired_limit_mb` 등)은 바꾸지 않습니다.** 메모리가 부족하면 아래 "문제 해결"의 순서대로 줄입니다.
- 브라우저, Docker 등 메모리를 많이 쓰는 앱은 닫습니다.

## 순서 (정확한 명령)
```bash
# 0) 풀기  (khnp-gold-kit-m2.tgz 를 받은 위치가 ~/Downloads 라고 가정)
mkdir -p ~/Documents/gemma4-qlora
cd ~/Documents/gemma4-qlora
tar xzf ~/Downloads/khnp-gold-kit-m2.tgz
cd gold_bench

# 1) 환경 (5~10분, 한 번만)
./run.sh setup

# 2) 오프라인 점검 (약 1분, MLX 없이 데이터·채점·가짜 모델 경로 확인) → 마지막 줄 OK
./run.sh test

# 3) (선택) 골드 저장소에 새 커밋이 있는지 확인. 있으면 ./run.sh pull 후 ./run.sh build
./run.sh status

# 4) 데이터·기준선 다시 만들기 (동봉된 sft_data 를 그대로 써도 됨, 약 1분)
./run.sh build

# 5) 스모크: 32 iter(갱신 2회, warmup 0) 학습 → 시험 1건·3속성 추론 → 채점 (모델이 이미 있으면 대략 20~40분)
./run.sh smoke
#    로그에서 확인할 것: [mem] peak_mem 이 약 14GB 이하, [mem] tok/s (정답 토큰만 — 아래 시간 공식에 이 값을 넣음), lr 이 0이 아님, 오류 없이 끝남

# 6) fold_0 본 학습 (single, 2048, 2에폭: 약 5~8시간 — 스모크의 Tokens/sec 로 다시 어림)
SPLIT=fold_0 ./run.sh train
SPLIT=fold_0 ./run.sh best                     # 검증 손실 최저 체크포인트 번호(CKPT) 확인
SPLIT=fold_0 CKPT=<번호> ./run.sh infer         # fold_0 검증 8건 추론(사건당 40회 호출). 중단해도 다시 실행하면 이어서 함
SPLIT=fold_0 CKPT=<번호> ./run.sh eval          # results/…/metrics.md: 모델 점수와 기준선이 한 표에 나옴

# 7) (선택) 나머지 fold: SPLIT=fold_1 … 같은 순서. 한 번에 전부 돌리려면 ./run.sh cv (매우 오래 걸림, 하루 이상)

# 8) 최종: cv 30건 전부로 학습 → 고정 시험 8건 한 번만 채점
SPLIT=all30 EPOCHS=2 ./run.sh train
SPLIT=all30 ./run.sh best
SPLIT=all30 CKPT=<번호> ./run.sh infer          # CASES 기본값 = test
SPLIT=all30 CKPT=<번호> ./run.sh eval
```
설정을 바꾸려면 앞에 변수를 붙입니다. 예시는 아래와 같습니다. 학습 때 붙인 변수는 infer와 eval 때도 **똑같이** 붙여야 합니다.
- `MAX_SEQ=3072`
- `FORMAT=group`
- `WEIGHTING=none`
- `LR=1e-4`
- `EPOCHS=1`
- `ONLY_LABELED=1`: 추론 시간을 줄이려고 확정 라벨이 있는 속성만 판정합니다.

## 시간 어림 (로그 tok/s 는 정답 토큰만 셉니다)

mlx-lm 0.32 로그의 `tok/s`는 **정답(마스킹되지 않은) 토큰만** 센 값입니다. 정답 토큰은 전체 시퀀스의 약 6~8%라서, 전체 토큰 수로 나누면 시간이 약 12~16배 크게 나옵니다.

권장 설정(single, 2048, sample) **fold_0 2에폭**의 정답 토큰 합은 34,202 × 2 = **68,404** (흔히 68,400으로 반올림)입니다.

```text
학습 시간(시간) = 68,404 ÷ (로그 tok/s) ÷ 3600
```

예: 로그가 15 tok/s 이면 68,404 / 15 / 3600 ≈ 1.27시간. 스모크를 끝낸 뒤 같은 폴더에서 `./run.sh status` 또는 `python estimate_time.py --data sft_data/single_s2048_sample/fold_0 --epochs 2 --log <그 로그>` 로 계산하면 됩니다.

메모리는 이 버전 TrainUI에 Peak mem이 없습니다. `./run.sh smoke`·`train`은 `train_gold.py`가 로그에 `[mem] peak_mem=…GB` 줄을 남깁니다. 활성 상태 보기의 메모리 탭으로도 확인할 수 있습니다.

검증은 매번 검증 집합 전체(fold_0은 194개)를 씁니다. 무작위 40개면 체크포인트 사이 손실 비교가 시끄럽습니다. 평가 횟수는 본 학습에서 약 6회라, 40개일 때보다 검증에 시간이 더 들어갑니다(대략 5배).

## 파일
| 파일 | 내용 |
|---|---|
| `run.sh` | 한 줄 실행 (setup/build/baseline/smoke/train/best/infer/eval/cv/test/status/pull) |
| `gold_source.py` | 골드 읽기, 커밋 고정 확인, 확정 라벨 규칙, 전문가 덮어쓰기 훅, BM25(골드 저장소와 동일) |
| `gold_sync.py` | 스냅샷, 커밋 고정, 새 커밋 받기(`pull`: `./gold_repo`에 clone. GitHub에 쓰지 않음) |
| `build_data.py` | MLX 채팅 형식 train/valid/test.jsonl을 fold별로, 그리고 all30으로 생성 |
| `prompts.py` | 학습과 추론이 같이 쓰는 프롬프트, 발췌 규칙, 답 파서 |
| `make_config_gold.py` | 공식 가이드에 맞춘 mlx_lm.lora 설정 |
| `infer_gold.py` | MLX 추론, 그리고 가짜 모델(`--mock`) |
| `eval_gold.py` | 새 골드로 채점하고 기준선을 계산 |
| `best_ckpt_gold.py` | 검증 손실이 가장 낮은 체크포인트 선택 |
| `tests/` | 오프라인 테스트 |
| `expert_overrides.example.jsonl` | 전문가(A) 기록 예시. `expert_overrides.jsonl`로 저장하면 build와 eval에 자동 반영 |

## 라벨 규칙 (요약)
- **사용하는 행**: 합의 매트릭스에서 `CONFIRMED_WEAK`와 `CONFIRMED_NOT_WEAK`이면서 등급 A/B인 행입니다. 양성 166, 음성 796입니다.
- **제외하는 행**: `MASKED_INSUFFICIENT`(X)와 `EXPERT_REVIEW`(C)는 학습과 채점에서 모두 뺍니다.
- **가중치**: B 1.0, 모두 not_covered인 음성은 0.5. 가중치 값은 T-A 파일이 아니라 합의 매트릭스의 값을 씁니다(32행이 다름).
- **정답 문장**: 기본은 Gemini T-A 문장입니다.
  - T-A에 없는 확정 행 27개(양성 21, 음성 6)는 합의와 같은 판정을 낸 ChatGPT 문장으로 채웁니다.
  - 이때 인용은 문단과 다시 대조해 확인하고, 내부 ID(C2, B3 등)가 든 문장은 지웁니다.
- **전문가 기록**: `expert_overrides.jsonl`의 행이 해당 칸을 등급 A, 가중치 1.0으로 덮어씁니다.
  - 기록에 사유와 근거가 없으면 학습 문장은 같은 판정을 낸 모델의 문장을 씁니다.
  - 그런 모델이 없으면 그 행은 채점에만 쓰입니다.

## 판정 확률(p_weak)과 임계값
모델이 모든 속성을 "비취약"으로 답할 때(ckpt 640 fold_0 진단 참고), 생성 대신 판정 자리의 true/false 확률만 쓰면 임계값으로 재현율을 되살릴 수 있는지 볼 수 있습니다.
- 추론: `SCORE=1 ONLY_LABELED=1 SPLIT=fold_0 CKPT=640 ./run.sh infer` (생성 없이 속성당 순전파 1회, 결과 파일명에 `-score`)
- 채점+스윕: `SCORE=1 SPLIT=fold_0 CKPT=640 ./run.sh eval` (AUC와 임계별 P/R/F1 표가 `results/…-score-fold_0/metrics.md`에 나옵니다)
- 임계 고정 후 재채점: `THRESHOLD=0.05 SCORE=1 SPLIT=fold_0 CKPT=640 ./run.sh eval`
- 같은 fold에서 고른 임계는 낙관적입니다. fold_0에서 임계를 고르고 다른 fold나 test에 고정해 적용하세요.
- 어댑터 없이 기본 모델만 보려면 `ADAPTER=none-dir`처럼 존재하지 않는 경로 대신 `python infer_gold.py --score-only --cases fold_0 --only-labeled --out preds/base-score-fold_0.jsonl` 처럼 `--adapter` 를 빼고 직접 실행합니다.

## v2 재학습 (판정 신호 보존 + 근거 형식 학습)
v1(ckpt 640)은 판정을 배우지 못했습니다. 판정 토큰이 답 손실의 약 1%여서, 처음 몇 번의 갱신에서 p(약함)이 0.03 근처로 눌린 채 입력과 무관해졌습니다. v2는 같은 프롬프트에서 아래를 바꿉니다.
- 답을 짧게(`--answer short`): 판정 + 한 문장 사유(≤80자) + 근거 ≤2개(인용 ≤80자). 비취약은 사유·근거 없이 `{"vulnerable": false, "rationale": "", "evidence": []}`. 약한 답 평균 324 → 약 195토큰, 비약한 답 51 → 18토큰.
- 학습 분포: 취약 예시 2부(`--weak-copies 2`), 비취약 50%만(`--neg-keep 0.5`). 학습 예시 269개(취약 66×2 + 비취약 137), 취약 비율 약 49%. 검증·시험 데이터는 그대로.
- 판정 토큰 손실에 가중 16(`decision_loss.py`, `DECISION_WEIGHT`). 판정 토큰의 손실 비중이 v1의 약 0.3%에서 약 13%가 됩니다(가중 8이면 약 7%). 기본 손실과 W=1에서 같고 W=16이면 판정 토큰만 16배임을 테스트로 확인했습니다. 불안정하면 `DECISION_WEIGHT=8`, 판정이 여전히 안 배우면 32. 로그의 train/val loss 도 이 가중 손실이라 v1 값과 비교하지 마세요.
- lr 5e-5, 유효배치 8(옵티마이저 갱신 34회), 1에폭, 48 iter마다 저장, 96 iter마다 검증 40배치.
- 체크포인트는 검증 손실이 아니라 `ckscore`(p_weak AUC/F1)로 고릅니다. 목표: fold_0 AUC ≥ 기본 모델(0.769) 그리고 임계 0.5 F1 > 0.569.
- 실패하면 `hybrid`: 판정은 기본 모델 p_weak를 검증에서 고른 고정 임계(예: 0.9603)로, 사유·근거는 어댑터가 `{"vulnerable": true, `로 시작하는 답을 이어 생성합니다.

순서(모두 Terminal 앞에서 그대로, nohup 금지):
```
V=2 ./run.sh build                      # sft_data/single_s2048_sample_v2/
V=2 ./run.sh smoke                      # 선택: 32 iter 로 메모리·속도 확인(약 20분)
V=2 ./run.sh train                      # 약 2.5시간, 예상 peak_mem ≈ 11GB
V=2 ./run.sh ckscore                    # 체크포인트별 판정 품질 표 → results/ckscore/…-table.md (체크포인트당 약 18분)
V=2 CKPT=<고른 번호> ONLY_LABELED=1 ./run.sh infer && V=2 CKPT=<고른 번호> ./run.sh eval   # 고른 체크포인트로 fold_0 전체(약 35분)
DECIDE_THR=0.9603 V=2 CKPT=<번호> ./run.sh hybrid   # 하이브리드(필요할 때)
```
- 마지막 저장본(final)을 고르면 `CKPT=` 를 비우고 `ckscore` 표의 `final` 행을 쓰세요. 추론은 `CKPT` 없이 `ADAPTER` 폴더를 그대로 씁니다.
- 문맥을 늘리려면 `V=2 MAX_SEQ=3072 BODY_CAP=3072 ./run.sh build/smoke/train/...` (같은 변수를 모든 단계에 줍니다). 정답 근거가 발췌에 들어가는 비율이 37%(2048) → 52%(3072)로 오릅니다. 시간은 약 1.7배(≈ 4.4시간), peak_mem 은 14~16GB 로 예상합니다(실측 아님, smoke 로 확인).
- `CKPTS="96 192 final"` 로 점수화할 체크포인트를 줄일 수 있고, `SCORE_NEG=1` 이면 비취약 전부(체크포인트당 약 30분).

## v2b: 학습·검증 발췌를 추론과 맞추기 (정답 근거 문단 강제 삽입 제거)
진단(2026-12-08): `build_data.py` 는 정답의 근거 문단을 발췌에 강제로 넣습니다(`required=req`, 약한 항목에만 해당). 이 때문에 **약한 항목의 학습·검증 프롬프트가 추론 프롬프트와 다릅니다.**
- fold_0 학습: 약한 66개 중 54개, 검증: 약한 62개 중 60개가 추론 프롬프트와 다름. 비취약은 0개.
- 모델은 "근거 문단이 발췌에 끼워져 있음"이라는 누출 신호로 약함을 맞힐 수 있고, 추론 때는 그 신호가 없습니다. 그래서 생성은 항상 비취약, p_weak 는 0.05 근처로 눌립니다. 검증 손실(0.585)은 누출이 있는 검증 데이터로 잰 값이라 추론 성능을 말해 주지 않습니다.
- v2 의 ckfinal AUC 0.820 은 순위 능력은 남아 있다는 뜻이고, F1@0.5=0 은 확률 눈금이 0.5 아래로 눌린 탓입니다(최적 임계 0.0504).

수정: `V=2` 프로필은 이제 기본으로 `--excerpt infer`(추론과 같은 BM25 발췌)를 씁니다. 데이터 폴더는 `sft_data/single_s2048_sample_v2_inf/`, 어댑터는 `adapters/single_s2048_sample_v2_inf-fold_0/` 라서 기존 v2 결과를 덮어쓰지 않습니다. 옛 방식은 `V=2 EXCERPT=inject`.
- 대가: 추론과 같은 발췌에서는 정답 근거 문단이 약한 항목의 학습 32/66, 검증 13/62 에만 들어 있습니다(주입 방식은 전부). 근거 인용 학습은 약해질 수 있습니다.

## v3: p_weak 가 0.1 아래로 눌린 원인(길이 편향)과 처방

원인: mlx-lm 은 예시(배치 1)마다 손실을 그 예시의 정답 토큰 수로 나눈다(`trainer.py` default_loss: `ce.sum()/ntoks`). 그래서 판정 토큰의 실효 가중은 `가중치/답 길이`.
v2 학습 데이터에서 비취약 답은 18토큰(가중 16/18=0.89), 취약 답은 195토큰(16/195=0.085) → 판정 기울기가 비취약 쪽으로 약 10배.
행 수는 132:137 로 균형이어도 "정보 없는 항목"의 p_weak 는 0.085/(0.085+0.889)=0.084 로 눌린다(v1 은 0.04). 관측된 최적 임계 0.07~0.09 와 일치.
`python calibrate_gold.py implied --data sft_data/<variant>/fold_0 --weight 16` 이 이 값을 학습 데이터만으로 계산한다.

재학습 없이: `THRESHOLD=0.084` 를 사전 임계로 쓰거나 `./run.sh calib`(Platt 보정)을 쓴다.
재학습: `V=3 ./run.sh train` — v2 데이터 그대로, 손실 = (판정 외 정답 토큰 평균 CE) + 2×(판정 토큰 CE). 어댑터는 `adapters/<variant>_bal-<fold>` 로 따로 저장.
v3 로 학습한 뒤에는 모든 명령에 `V=3` 을 붙인다(ckscore/infer/eval/hybrid). p_weak 가 0.5 근처로 나오므로 THRESHOLD 기본 0.5 를 시작점으로 하되 fold 에서 한 번 확인.

## v3.1: 안정화 재학습(V=31)과 검색 진단(diag)

- 검색 진단(모델 없이 수 초): `PRED_FILE=preds/<하이브리드 예측>.jsonl ./run.sh diag` → 골드 근거 문단이 발췌에 있었는지(any/all, TP·FN), TP 의 골드 인용률, 발췌 크기·BM25 순위, MAX_SEQ 3072/4096 에서 골드가 보이는 비율. 결과 `results/diag_retrieval-<이름>.md`.
  기본 예측 파일 = `preds/<NAME>-hybrid-test.jsonl`(`DIAG_CASES`, `SIZES=3072,4096`). 발췌에 골드가 없던 TP 는 인용 적중이 불가능 → 적중률의 상한은 (a)의 TP 비율.
- `V=31` = V=3 + `LR=3e-5`, `SAVE_EVERY=24`, `EVAL_EVERY=96`(별칭 `VAL_EVERY`). 어댑터 `adapters/single_s2048_sample_v2_inf_bal_lr3e5-fold_0` — V=3 어댑터·예측은 건드리지 않음. 데이터는 v2 와 공유(재빌드 없음).
  개별 변수(LR, SAVE_EVERY, EVAL_EVERY, SEED, RUN_TAG=어댑터 이름 꼬리표)가 우선. 이미 어댑터가 있으면 `train` 이 덮어쓰지 않고 멈춤(FORCE=1 로만). `./run.sh names` 로 이름 확인.
- ckscore(V=31 기본 `SCORE_NEG=0.3`, `CK_EVERY=2`): 거친 1단계 = 저장된 체크포인트의 2번째마다 + final(6개, 개당 약 16분). 이어서 `CKPTS="…"` 로 유망한 주변만. 점수 파일이 있으면 건너뜀(중단 후 이어하기, 다시 계산 = RESCORE=1).

## v3.2: 추론 전용 발췌 크기 (INFER_MAX_SEQ)

- `INFER_MAX_SEQ=4096` (선택 `INFER_BODY_CAP=`) 는 infer·hybrid·ckscore·diag 의 프롬프트 발췌만 키운다. `INFER_MAX_SEQ` 만 주면 body_cap 도 같은 값. NAME/ADAPTER/DATA 는 MAX_SEQ 로 정해지므로 그대로다.
- 출력 파일 이름에 `-x<max_seq>`(body_cap 이 다르면 `-x<max_seq>b<body_cap>`)가 붙어 기존 preds 를 재사용·덮어쓰지 않는다. 예: `preds/<NAME>-ck96-score-test-x4096.jsonl`, `...-hybrid-test-x4096.jsonl`.
- 선택: `EXCERPT_FILL=greedy` — 예산에 안 들어가는 문단을 건너뛰고 뒤의 작은 문단으로 채움(기본 stop = 기존 규칙, 꼬리표 `-greedy`).
- diag 는 예측 파일의 config(max_seq/body_cap/excerpt_fill)를 읽어 "현재" 발췌를 판단한다.
- 생성 max_tokens = max_seq − prompt_tokens 이고 발췌는 답 예약(320토큰)을 남기므로 여유가 있다.

## 문제 해결
- **메모리 부족, 스왑 증가**: 아래 순서대로 줄입니다. 시스템 설정은 건드리지 않습니다.
  1. `MAX_SEQ=2048` 확인 (기본값)
  2. `RANK=8`
  3. 다른 앱 종료
- **너무 느림**: 다음 중 하나를 씁니다.
  - `EPOCHS=1`
  - `WEIGHTING=sample` 유지
  - `ONLY_LABELED=1`로 추론
- **`골드 커밋 불일치` 오류**: 스냅샷과 `gold_pin.json`이 다를 때 납니다. `python gold_sync.py status`로 확인합니다.

## v3.3: SCORE_FP32=1 (판정 로짓 float32 점수화, 선택) 과 combine

- 배경: 기본 점수화는 mlx_lm Gemma 4 가 bf16 으로 만든 로짓을 씁니다. 판정 토큰 로짓이 [16, 32) 구간이면 bf16 간격이 0.125 라서 d = logit(true) − logit(false) 가 0.125 격자에 떨어지고, p_weak 가 몇 개 값만 가집니다(fold_2 는 8개).
- `SCORE_FP32=1` 을 주면 마지막 위치의 은닉 상태만 출력 투영에 넣고, 투영과 softcap 을 float32 로 계산합니다. 기본(끄면)은 기존과 완전히 같습니다.
- 점수 파일 이름 끝에 `-fp32` 가 붙어 기존 점수 파일을 덮어쓰지 않습니다. eval · ckscore · calib · hybrid(DECIDE_FROM 기본값) · diag 도 같은 꼬리표를 씁니다. `./run.sh names` 에 표시됩니다.
- SCORE=1 없이 SCORE_FP32=1 로 생성 추론을 하면 멈춥니다(생성 경로에는 적용하지 않음).
- 남는 한계: 마지막 은닉 상태 자체는 bf16 이라 약간의 잡음은 남습니다. 0.125 격자와 동점은 사라지지만, 어댑터가 사전확률로 붕괴한 문제 자체를 고치지는 않습니다.
- 메모리: 출력 로짓은 1 × 262144 float32(약 1 MB)만 만듭니다. 기본 경로는 모든 위치의 로짓(약 1600 × 262144 × 2바이트 ≈ 0.8 GB)을 만들므로 오히려 조금 줄어듭니다.

```
SPLIT=fold_1 V=31 SCORE_FP32=1 ./run.sh names
SCORE=1 ONLY_LABELED=1 SPLIT=fold_1 V=31 SCORE_FP32=1 ./run.sh infer
SCORE=1 SPLIT=fold_1 V=31 SCORE_FP32=1 ./run.sh eval
```

### combine (모델 실행 없음)
`V=31 ./run.sh combine` 은 preds 에 있는 OOF 점수 파일(`<variant>-fold_k-score-fold_k.jsonl`)로 LR[logit p_weak, logit 빈도 사전확률] 을 다른 fold 에서 적합하고, fold 별 F1 을 freq_prior · freq_prior_tuned · 모델(p>=0.5) 과 비교합니다. `SCORE_FP32=1` 을 같이 주면 `-fp32` 파일을 씁니다. `COMBINE_TEST=1` 이면 fold_0 어댑터의 test 점수 파일도 평가합니다. 결과는 results/combine*/combine.md.
