#!/usr/bin/env bash
# 골드 키트 한 줄 실행:  ./run.sh setup|build|baseline|smoke|train|best|ckscore|infer|calib|combine|hybrid|diag|eval|cv|names|test|status|pull|all
#
# 변수(기본값):
#   MAX_SEQ=2048        2048(권장, M2 메모리·시간) | 3072(골드 저장소와 같은 길이)
#   FORMAT=single       single(속성 1개/호출, 권장) | group(원칙 안 속성 최대 3개/호출)
#   WEIGHTING=sample    sample(0.5 가중 예시를 확률 0.5로 포함, 권장) | dup(1.0→2부) | none
#   SPLIT=fold_0        fold_0..fold_3 (교차검증) | all30 (최종: cv 30건 전부 학습)
#   EPOCHS=2  LR=  RANK=  CKPT=(체크포인트 iter, best 가 알려줌)  MODEL=mlx-community/gemma-4-E4B-it-qat-4bit
#   V=2  v2 재학습 프로필(짧은 답·취약 2배·비취약 50%·lr 5e-5·유효배치 8·검증 40배치·판정 토큰 가중 16·1에폭). 개별 변수로 덮어쓸 수 있음
#        ANSWER WEAK_COPIES NEG_KEEP LR GRAD_ACCUM VAL_BATCHES EPOCHS DECISION_WEIGHT SAVE_EVERY EVAL_EVERY BODY_CAP TAG
#   V=3  v2 데이터 + 판정 손실 길이 균형(DECISION_MODE=balanced, 가중 V3_DECISION_WEIGHT=2). 어댑터 adapters/<variant>_bal-<split>
#   V=31 V=3 + 안정화 재학습 프로필: LR=3e-5, SAVE_EVERY=24, EVAL_EVERY=96, 어댑터 adapters/<variant>_bal_lr3e5-<split> (V=3 결과를 덮어쓰지 않음),
#        ckscore 기본 SCORE_NEG=0.3 · CK_EVERY=2. 개별 변수로 덮어쓰기 가능: LR SAVE_EVERY EVAL_EVERY(=VAL_EVERY) SEED RUN_TAG(어댑터 이름 꼬리표)
#   v3.2 INFER_MAX_SEQ= / INFER_BODY_CAP=  추론(infer/hybrid/ckscore/diag)에서만 발췌 크기를 바꿈. 출력 파일에 -x<크기> 꼬리표. EXCERPT_FILL=greedy (선택)
#   v3.3 SCORE_FP32=1  점수화(SCORE=1 infer / ckscore)에서 판정 토큰 로짓을 마지막 위치만 float32 로 계산(기본 꺼짐 = 기존과 같음). 출력 파일 이름 끝에 -fp32
#   v3.3 combine: 점수 파일들로 LR[logit p, logit prior] 를 다른 fold 에서 적합해 fold 별 F1 을 빈도 기준선과 비교(모델 실행 없음)
#   diag:    검색 진단(모델 없이 수 초): ./run.sh diag  (PRED_FILE=, DIAG_CASES=test, SIZES=3072,4096)
#   calib:   fold 점수 파일에서 Platt 보정(a,b) 적합 → 보정된 점수 파일 생성(아래 README '판정 보정')
#   ckscore: 저장된 체크포인트마다 p_weak(생성 없음) AUC/F1 을 fold 검증에서 계산(SCORE_NEG=0.5 부분집합, CKPTS="96 192 final" 로 일부만)
#   MOCK=oracle  (테스트용: 모델 대신 모의 생성기)
#   hybrid:  판정 = 기본 모델 p_weak(DECIDE_THR 고정, DECIDE_FROM=preds/base-score-<CASES>.jsonl), 사유·근거 = 어댑터 생성
#   SCORE=1  (infer: 생성 없이 판정 토큰 확률 p_weak 만 계산, 약 1/2 시간. 결과 파일 이름에 -score 가 붙음)
#   THRESHOLD=0.1  (SCORE 로 만든 예측에 임계 적용: infer 의 판정 / eval 의 재채점)
#   CASES=  (infer/eval 대상; 기본: foldN → 그 fold, all30 → test)   ONLY_LABELED=1 (확정 라벨 속성만 추론해 시간 절약)
# 오래 걸리는 단계(train/infer/cv)는 Terminal 앞에서 그대로 실행하세요(nohup·백그라운드 금지). 중단은 Ctrl+C.
#   all:     names → train → infer(SCORE=1 SCORE_FP32=1 ONLY_LABELED=1) → eval(SCORE=1 SCORE_FP32=1) 을 한 번에. 실패한 단계에서 멈춤.
#            전체 출력은 화면과 logs/all_<NAME>_<날짜_시각>.log 에 저장. SKIP_TRAIN=1 이면 train 을 건너뛰고 infer·eval 만 다시 실행
set -euo pipefail
RUN_SH="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"   # all 이 자기 자신을 자식 프로세스로 부를 때 쓰는 절대 경로
cd "$(dirname "$0")"

MAX_SEQ="${MAX_SEQ:-2048}"; FORMAT="${FORMAT:-single}"; WEIGHTING="${WEIGHTING:-sample}"
VP="${V:-1}"
if [[ "$VP" == "31" ]]; then   # v3.1: V=3 + 낮은 학습률·촘촘한 저장(체크포인트 진동 확인). 이름이 달라 v3 어댑터·예측을 건드리지 않음. 개별 변수가 우선
  VP=3; : "${LR:=3e-5}"; : "${SAVE_EVERY:=24}"; : "${EVAL_EVERY:=${VAL_EVERY:-96}}"; : "${RUN_TAG:=lr3e5}"; : "${SCORE_NEG:=0.3}"; : "${CK_EVERY:=2}"
fi
if [[ "$VP" == "2" || "$VP" == "3" ]]; then   # v2/v3 프로필: 판정 신호를 지키면서 근거 형식만 가르침(진단은 README_ko.md '판정 확률' 절)
  EXCERPT="${EXCERPT:-infer}"      # v2b: 추론과 같은 발췌로 학습(정답 근거 문단 강제 삽입 = 정답 누출 제거)
  TAG="${TAG:-v2}"; ANSWER="${ANSWER:-short}"; WEAK_COPIES="${WEAK_COPIES:-2}"; NEG_KEEP="${NEG_KEEP:-0.5}"
  LR="${LR:-5e-5}"; GRAD_ACCUM="${GRAD_ACCUM:-8}"; VAL_BATCHES="${VAL_BATCHES:-40}"; EPOCHS="${EPOCHS:-1}"
  DECISION_WEIGHT="${DECISION_WEIGHT:-16}"; SAVE_EVERY="${SAVE_EVERY:-48}"; EVAL_EVERY="${EVAL_EVERY:-${VAL_EVERY:-96}}"
fi
NAME_SUFFIX=""
if [[ "$VP" == "3" ]]; then   # v3 = v2 데이터(_inf) + 길이 균형 판정 손실. 어댑터는 *_bal 로 따로 저장(v2 결과를 덮어쓰지 않음)
  DECISION_MODE="${DECISION_MODE:-balanced}"; DECISION_WEIGHT="${V3_DECISION_WEIGHT:-2}"; NAME_SUFFIX="_bal"
fi
[[ -n "${RUN_TAG:-}" ]] && NAME_SUFFIX="${NAME_SUFFIX}_${RUN_TAG}"
SPLIT="${SPLIT:-fold_0}"; EPOCHS="${EPOCHS:-2}"; MODEL="${MODEL:-mlx-community/gemma-4-E4B-it-qat-4bit}"
EXCERPT_SUFFIX=""; [[ "${EXCERPT:-inject}" == "infer" ]] && EXCERPT_SUFFIX="_inf"
VARIANT="${FORMAT}_s${MAX_SEQ}_${WEIGHTING}${TAG:+_$TAG}${EXCERPT_SUFFIX}"
DATA="sft_data/${VARIANT}/${SPLIT}"
NAME="${NAME:-${VARIANT}${NAME_SUFFIX}-${SPLIT}}"
ADAPTER="${ADAPTER:-adapters/${NAME}}"
if [[ -z "${CASES:-}" ]]; then if [[ "$SPLIT" == "all30" ]]; then CASES=test; else CASES="$SPLIT"; fi; fi
PRED="preds/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}.jsonl"
RES="results/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}${THRESHOLD:+-thr${THRESHOLD}}"
# v3.2: 추론 전용 발췌 크기. INFER_MAX_SEQ / INFER_BODY_CAP 은 infer·hybrid·ckscore·diag 의 프롬프트 발췌에만 쓰고 NAME/ADAPTER/DATA(MAX_SEQ 로 결정)는 바꾸지 않는다.
# INFER_MAX_SEQ 만 주면 INFER_BODY_CAP 도 같은 값. 출력 파일 이름에는 -x<max_seq>[b<body_cap>][-greedy] 가 붙어 기존 preds 를 재사용·덮어쓰지 않는다.
IMS="${INFER_MAX_SEQ:-$MAX_SEQ}"
if [[ -n "${INFER_BODY_CAP:-}" ]]; then IBC="$INFER_BODY_CAP"; elif [[ -n "${INFER_MAX_SEQ:-}" ]]; then IBC="$INFER_MAX_SEQ"; else IBC="${BODY_CAP:-2048}"; fi
XS=""
if [[ -n "${INFER_MAX_SEQ:-}" || -n "${INFER_BODY_CAP:-}" ]]; then XS="-x${IMS}"; [[ "$IBC" != "$IMS" ]] && XS="${XS}b${IBC}"; fi
EXCERPT_FILL="${EXCERPT_FILL:-stop}"
if [[ "$EXCERPT_FILL" != "stop" ]]; then [[ "$EXCERPT_FILL" == "greedy" ]] || { echo "EXCERPT_FILL 은 stop 또는 greedy"; exit 1; }; XS="${XS}-greedy"; fi
FILL_ARG=(); [[ "$EXCERPT_FILL" != "stop" ]] && FILL_ARG=(--excerpt-fill "$EXCERPT_FILL")
# v3.3: SCORE_FP32=1 → 점수 파일 이름 끝에 -fp32 (v3.2 의 -x 꼬리표 뒤). 기존 점수 파일을 덮어쓰거나 재사용하지 않는다.
FS=""; FP32_ARG=()
case "${SCORE_FP32:-0}" in
  1) FS="-fp32"; FP32_ARG=(--score-fp32) ;;
  0|"") ;;
  *) echo "SCORE_FP32 는 0 또는 1"; exit 1 ;;
esac
if [[ -n "$XS" ]]; then
  PRED="preds/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}${XS}.jsonl"
  RES="results/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}${XS}${THRESHOLD:+-thr${THRESHOLD}}"
fi
if [[ -n "$FS" ]]; then
  PRED="preds/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}${XS}${FS}.jsonl"
  RES="results/${NAME}${CKPT:+-ck${CKPT}}${SCORE:+-score}-${CASES//,/_}${XS}${FS}${THRESHOLD:+-thr${THRESHOLD}}"
fi
if [[ -x .venv/bin/python ]]; then PY=.venv/bin/python; else PY=python3; fi
mkdir -p logs preds results adapters

need_data() { [[ -f "$DATA/train.jsonl" ]] || { echo "[build] $DATA 없음 → 생성"; build_one; }; }
build_one() {
  "$PY" build_data.py --split all --max-seq "$MAX_SEQ" --format "$FORMAT" --weighting "$WEIGHTING" \
      ${BODY_CAP:+--body-cap "$BODY_CAP"} ${ANSWER:+--answer "$ANSWER"} ${WEAK_COPIES:+--weak-copies "$WEAK_COPIES"} \
      ${NEG_KEEP:+--neg-keep "$NEG_KEEP"} ${TAG:+--tag "$TAG"} ${EXCERPT:+--excerpt "$EXCERPT"}
}
caff() { if command -v caffeinate >/dev/null 2>&1; then caffeinate -i "$@"; else "$@"; fi; }

train_run() {   # $1 = iters(스모크) 또는 빈 값
  if [[ -z "${1:-}" && "${FORCE:-0}" != "1" ]] && compgen -G "$ADAPTER/*.safetensors" > /dev/null; then
    echo "이미 학습된 어댑터가 있어 덮어쓰지 않습니다: $ADAPTER"
    echo "다른 이름으로 학습하려면 V=31 또는 RUN_TAG=<꼬리표> 를 쓰고, 정말 덮어쓰려면 FORCE=1"; exit 1
  fi
  need_data
  local cfg="logs/${NAME}${1:+-smoke}.config.yaml" log="logs/train_${NAME}${1:+-smoke}_$(date +%Y%m%d_%H%M).log"
  "$PY" make_config_gold.py --data "$DATA" --adapter-path "$ADAPTER${1:+-smoke}" --out "$cfg" --max-seq "$MAX_SEQ" \
      --epochs "$EPOCHS" --model "$MODEL" ${GRAD_ACCUM:+--grad-accum "$GRAD_ACCUM"} ${VAL_BATCHES:+--val-batches "$VAL_BATCHES"} \
      ${SAVE_EVERY:+--save-every "$SAVE_EVERY"} ${EVAL_EVERY:+--eval-every "$EVAL_EVERY"} \
      ${1:+--iters "$1" --val-batches 2 --warmup 0} ${LR:+--lr "$LR"} ${RANK:+--rank "$RANK"} ${SEED:+--seed "$SEED"}
  echo "로그: $log  (전원 연결, 큰 앱 종료. 잠자기는 caffeinate 로 막음)"
  echo "시간 어림: 로그 tok/s 는 정답 토큰만 셉니다. 끝난 뒤 ./run.sh status 또는 python estimate_time.py --data $DATA --epochs $EPOCHS --log $log"
  "$PY" estimate_time.py --data "$DATA" --epochs "$EPOCHS" | grep "예시 기준" || true
  [[ -n "${DECISION_WEIGHT:-}" ]] && echo "판정 토큰 손실 가중 ${DECISION_WEIGHT} (로그의 train/val loss 는 이 가중 손실이라 v1 과 직접 비교 불가)"
  GOLD_DECISION_MODE="${DECISION_MODE:-token}" GOLD_DECISION_WEIGHT="${DECISION_WEIGHT:-1}" caff "$PY" train_gold.py -c "$cfg" 2>&1 | tee "$log"
  if [[ "$VP" == "2" || "$VP" == "3" ]]; then echo "다음: V=${V} ./run.sh ckscore   (체크포인트를 검증 손실이 아니라 p_weak AUC/F1 로 고름). 메모리 高峰은 로그의 [mem] peak_mem 줄."
  else echo "다음: ./run.sh best   (검증 손실 최저 체크포인트 확인). 메모리 高峰은 로그의 [mem] peak_mem 줄."; fi
}

infer_run() {   # 추가 인자 그대로 전달
  local ck=(); [[ -n "${CKPT:-}" ]] && ck=(--checkpoint "$CKPT")
  local ol=(); [[ "${ONLY_LABELED:-0}" == "1" ]] && ol=(--only-labeled)
  local sc=(); [[ "${SCORE:-0}" == "1" ]] && sc=(--score-only); [[ -n "${THRESHOLD:-}" ]] && sc+=(--threshold "$THRESHOLD")
  local xa=(--max-seq "$MAX_SEQ" ${BODY_CAP:+--body-cap "$BODY_CAP"})
  [[ -n "$XS" ]] && xa=(--max-seq "$IMS" --body-cap "$IBC")
  [[ -n "$XS" ]] && echo "[infer] 추론 발췌 max_seq=$IMS body_cap=$IBC fill=$EXCERPT_FILL → $PRED"
  local fp=(); [[ -n "$FS" && "${SCORE:-0}" == "1" ]] && fp=(--score-fp32)
  if [[ -n "$FS" && "${SCORE:-0}" != "1" && -z "${MOCK:-}" ]]; then echo "SCORE_FP32=1 은 SCORE=1(점수화) 추론에만 적용됩니다. SCORE=1 을 함께 주세요"; exit 1; fi
  caff "$PY" infer_gold.py --cases "$CASES" --adapter "$ADAPTER" ${ck[@]+"${ck[@]}"} ${ol[@]+"${ol[@]}"} ${sc[@]+"${sc[@]}"} ${fp[@]+"${fp[@]}"} --model "$MODEL" \
      --format "$FORMAT" "${xa[@]}" ${FILL_ARG[@]+"${FILL_ARG[@]}"} ${MOCK:+--mock "$MOCK"} --out "$PRED" "$@"
}

case "${1:-}" in
  names)   # 현재 변수 조합이 가리키는 이름·경로 확인(아무것도 실행하지 않음)
    echo "NAME=$NAME"; echo "ADAPTER=$ADAPTER"; echo "DATA=$DATA"
    echo "LR=${LR:-(기본)} SAVE_EVERY=${SAVE_EVERY:-(기본)} EVAL_EVERY=${EVAL_EVERY:-(기본)} DECISION_MODE=${DECISION_MODE:-token} DECISION_WEIGHT=${DECISION_WEIGHT:-1}"
    echo "SCORE_NEG=${SCORE_NEG:-0.5} CK_EVERY=${CK_EVERY:-1}"
    echo "추론 발췌: max_seq=$IMS body_cap=$IBC fill=$EXCERPT_FILL 파일꼬리표=${XS:-(없음)}"; echo "PRED=$PRED"
    if [[ -n "$FS" ]]; then echo "SCORE_FP32=1: 판정 로짓 float32(마지막 위치만), 점수 파일 꼬리표 -fp32 (SCORE=1 infer / ckscore 에 적용)"
      echo "SCORE_PRED=preds/${NAME}${CKPT:+-ck${CKPT}}-score-${CASES//,/_}${XS}${FS}.jsonl"
    else echo "SCORE_FP32=0: 기존 점수화(bf16 로짓)"; fi
    ;;
  setup)
    if command -v uv >/dev/null 2>&1; then uv venv .venv --python "${PYTHON_VERSION:-3.12}"; uv pip install --python .venv/bin/python -r requirements.lock.txt
    else python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt; fi
    .venv/bin/python -c "import mlx.core as mx, mlx_lm, transformers; print('mlx', mx.__version__, '/ metal', mx.metal.is_available(), '/ transformers', transformers.__version__)"
    ;;
  status)
    "$PY" gold_sync.py status
    if [[ -f "$DATA/stats.json" ]]; then
      log="$(ls -t logs/train_${NAME}_*.log 2>/dev/null | head -1 || true)"
      "$PY" estimate_time.py --data "$DATA" --epochs "$EPOCHS" ${log:+--log "$log"}
    fi
    ;;
  pull)   "$PY" gold_sync.py pull ${COMMIT:+--commit "$COMMIT"}; echo "다음: ./run.sh build" ;;
  build)
    build_one
    "$PY" eval_gold.py --baselines --out results/baselines
    ;;
  baseline) "$PY" eval_gold.py --baselines --out results/baselines ;;
  smoke)
    # 32 iter = 옵티마이저 갱신 2회, warmup 0 (1회+warmup 이면 학습률 0이라 어댑터가 안 바뀜)
    train_run 32
    ADAPTER="$ADAPTER-smoke" CASES=ROOT-004 PRED="preds/${NAME}-smoke.jsonl"
    rm -f "$PRED"
    caff "$PY" infer_gold.py --cases ROOT-004 --attrs PA1,WP1,WP2 --adapter "$ADAPTER" --model "$MODEL" --format "$FORMAT" --max-seq "$MAX_SEQ" --out "$PRED"
    "$PY" eval_gold.py --pred "$PRED" --cases ROOT-004 --out "results/${NAME}-smoke"
    echo "스모크 완료. 로그의 [mem] peak_mem 과 tok/s(정답 토큰만) 를 확인하세요. 본 학습 시간 ≈ (정답토큰×에폭) ÷ tok/s ÷ 3600"
    ;;
  train) train_run "" ;;
  best)
    log="$(ls -t logs/train_${NAME}_*.log 2>/dev/null | grep -v smoke | head -1 || true)"
    [[ -n "$log" ]] || { echo "학습 로그 없음: logs/train_${NAME}_*.log"; exit 1; }
    "$PY" best_ckpt_gold.py "$log" "$ADAPTER"
    ;;
  infer) shift; infer_run "$@" ;;
  ckscore)
    # 체크포인트별 판정 품질. 생성 없이 속성당 순전파 1회(≈9초). 부분집합(취약 전부 + 비취약 SCORE_NEG 비율)이라 체크포인트당 ≈ 18분(SCORE_NEG=0.5, fold_0)
    # CKPTS="48 96 final" 로 직접 지정. 아니면 저장된 체크포인트 전부(CK_EVERY=2 면 2번째마다 + final: 거친 1단계, 이후 CKPTS= 로 주변만 촘촘히).
    # 이미 점수 파일이 있는 체크포인트는 건너뜀(중단 후 이어서 실행 가능; 다시 계산하려면 RESCORE=1)
    SN="${SCORE_NEG:-0.5}"; CS="${CASES//,/_}"; mkdir -p results/ckscore
    XARGS=(--max-seq "$MAX_SEQ" ${BODY_CAP:+--body-cap "$BODY_CAP"}); [[ -n "$XS" ]] && XARGS=(--max-seq "$IMS" --body-cap "$IBC")
    [[ -n "$XS" ]] && echo "[ckscore] 추론 발췌 max_seq=$IMS body_cap=$IBC fill=$EXCERPT_FILL (파일 이름 꼬리표 $XS)"
    [[ -n "$FS" ]] && echo "[ckscore] SCORE_FP32=1: 판정 로짓 float32 (파일 이름 꼬리표 -fp32)"
    cks=(${CKPTS:-})
    if [[ ${#cks[@]} -eq 0 ]]; then
      i=0
      for f in "$ADAPTER"/*_adapters.safetensors; do [[ -e "$f" ]] || continue; i=$((i+1)); (( i % ${CK_EVERY:-1} == 0 )) || continue
        n="$(basename "$f")"; n="${n%%_adapters.safetensors}"; cks+=("$((10#$n))"); done
      cks+=(final)
    fi
    echo "채점할 체크포인트: ${cks[*]}  (SCORE_NEG=$SN)"
    items=()
    for ck in "${cks[@]}"; do
      sel=(); [[ "$ck" != "final" ]] && sel=(--checkpoint "$ck")
      pred="preds/${NAME}-ck${ck}-score-${CS}-nk${SN}${XS}${FS}.jsonl"; res="results/ckscore/${NAME}-ck${ck}-nk${SN}${XS}${FS}"
      echo "=== 체크포인트 $ck ==="
      if [[ -s "$pred" && "${RESCORE:-0}" != "1" ]]; then echo "(점수 파일 있음 → 건너뜀: $pred)"
      else
        caff "$PY" infer_gold.py --score-only --only-labeled --neg-keep "$SN" --cases "$CASES" --adapter "$ADAPTER" ${sel[@]+"${sel[@]}"} \
            --model "$MODEL" --format "$FORMAT" "${XARGS[@]}" ${FILL_ARG[@]+"${FILL_ARG[@]}"} ${FP32_ARG[@]+"${FP32_ARG[@]}"} ${MOCK:+--mock "$MOCK"} --out "$pred.part"
        mv "$pred.part" "$pred"
      fi
      "$PY" eval_gold.py --pred "$pred" --cases "$CASES" --sweep --neg-keep "$SN" --sweep-at 0.5 --out "$res" > /dev/null
      items+=("ck${ck}=$res")
    done
    base_args=(); bp="${BASE_SCORE_PRED:-preds/base-score-${CS}${FS}.jsonl}"
    if [[ -f "$bp" ]]; then
      "$PY" eval_gold.py --pred "$bp" --cases "$CASES" --sweep --neg-keep "$SN" --sweep-at 0.5 --out "results/ckscore/base-nk${SN}${XS}${FS}" > /dev/null
      base_args=(--base "results/ckscore/base-nk${SN}${XS}${FS}")
    else echo "(기준 비교 없음: $bp 가 없습니다)"; fi
    "$PY" ckpt_table_gold.py ${base_args[@]+"${base_args[@]}"} --out "results/ckscore/${NAME}${XS}${FS}-table.md" "${items[@]}"
    ;;
  diag)
    DC="${DIAG_CASES:-test}"
    DP="${PRED_FILE:-preds/${NAME}${CKPT:+-ck${CKPT}}-hybrid-${DC//,/_}${XS}${FS}.jsonl}"
    "$PY" diag_retrieval.py --pred "$DP" --cases "$DC" --sizes "${SIZES:-3072,4096}"
    ;;
  calib)
    # Platt 보정. CALIB_AB 가 없으면 CASES(보통 fold_0)의 점수 파일에서 (a,b) 를 적합, 있으면 ("a,b") 그대로 이 CASES 점수 파일에 적용.
    # 입력: SCORE_PRED(기본 preds/<name>[-ck<CKPT>]-score-<CASES>.jsonl). 출력: 같은 이름 뒤에 -platt (p_weak 가 보정값, 원래 값은 p_weak_raw)
    SP="${SCORE_PRED:-preds/${NAME}${CKPT:+-ck${CKPT}}-score-${CASES//,/_}${XS}${FS}.jsonl}"
    [[ -f "$SP" ]] || { echo "점수 파일이 없습니다: $SP (SCORE=1 ... ./run.sh infer 로 만드세요)"; exit 1; }
    mkdir -p results/calib
    if [[ -z "${CALIB_AB:-}" ]]; then
      "$PY" calibrate_gold.py fit --pred "$SP" --cases "$CASES" --out "results/calib/${NAME}${CKPT:+-ck${CKPT}}-${CASES//,/_}${FS}.json"
      echo "다음: CALIB_AB=\"a,b\" 로 시험 점수 파일에 적용 (위 JSON 의 a, b)"
    fi
    AB="${CALIB_AB:-$(python3 -c "import json,sys;d=json.load(open('results/calib/${NAME}${CKPT:+-ck${CKPT}}-${CASES//,/_}${FS}.json'));print(f\"{d['a']},{d['b']}\")")}"
    "$PY" calibrate_gold.py apply --pred "$SP" --a "${AB%%,*}" --b "${AB##*,}" --out "${SP%.jsonl}-platt.jsonl"
    ;;
  hybrid)
    # 판정 = 기본 모델 p_weak >= DECIDE_THR (검증에서 고른 고정 임계), 사유·근거 = 어댑터가 '취약'으로 고정된 답을 이어서 생성
    : "${DECIDE_THR:?DECIDE_THR=0.9603 처럼 검증에서 고른 임계를 지정하세요}"
    DF="${DECIDE_FROM:-preds/base-score-${CASES//,/_}${FS}.jsonl}"
    [[ -f "$DF" ]] || { echo "기본 모델 점수 파일이 없습니다: $DF (infer_gold.py --score-only 로 만든 파일, DECIDE_FROM= 로 지정)"; exit 1; }
    HP="preds/${NAME}${CKPT:+-ck${CKPT}}-hybrid-${CASES//,/_}${XS}${FS}.jsonl"
    HX=(--max-seq "$MAX_SEQ" ${BODY_CAP:+--body-cap "$BODY_CAP"}); [[ -n "$XS" ]] && HX=(--max-seq "$IMS" --body-cap "$IBC")
    [[ -n "$XS" ]] && echo "[hybrid] 추론 발췌 max_seq=$IMS body_cap=$IBC fill=$EXCERPT_FILL → $HP"
    ck=(); [[ -n "${CKPT:-}" ]] && ck=(--checkpoint "$CKPT")
    caff "$PY" infer_gold.py --cases "$CASES" --only-labeled --adapter "$ADAPTER" ${ck[@]+"${ck[@]}"} --model "$MODEL" --format "$FORMAT" \
        "${HX[@]}" ${FILL_ARG[@]+"${FILL_ARG[@]}"} --decide-from "$DF" --decide-threshold "$DECIDE_THR" ${MOCK:+--mock "$MOCK"} --out "$HP"
    "$PY" eval_gold.py --pred "$HP" --cases "$CASES" --out "results/${NAME}${CKPT:+-ck${CKPT}}-hybrid-${CASES//,/_}${XS}${FS}"
    ;;
  combine)
    # v3.3: OOF 점수 파일(preds/<variant>-fold_k-score-fold_k[-x..][-fp32].jsonl)로 LR[logit p, logit prior] 결합기를 다른 fold 에서 적합해 평가(모델 실행 없음).
    # 기본은 현재 NAME 규칙의 fold_0..3 파일 중 있는 것. COMBINE_FOLDS="fold_0 fold_1 fold_2" 로 제한, COMBINE_TEST=1 이면 fold_0 어댑터의 test 점수 파일도 평가.
    cb=(); nf=0
    for f in ${COMBINE_FOLDS:-fold_0 fold_1 fold_2 fold_3}; do
      pf="preds/${VARIANT}${NAME_SUFFIX}-${f}-score-${f}${XS}${FS}.jsonl"
      if [[ -f "$pf" ]]; then cb+=(--oof "$f=$pf"); nf=$((nf+1)); else echo "(없음: $pf)"; fi
    done
    [[ $nf -ge 2 ]] || { echo "OOF 점수 파일이 2개 이상 필요합니다"; exit 1; }
    if [[ "${COMBINE_TEST:-0}" == "1" ]]; then
      tf="preds/${VARIANT}${NAME_SUFFIX}-fold_0-score-test${XS}${FS}.jsonl"
      [[ -f "$tf" ]] && cb+=(--test "$tf" --test-adapter-fold fold_0) || echo "(없음: $tf)"
    fi
    mkdir -p results/combine
    "$PY" combine_gold.py "${cb[@]}" --out "results/combine${XS}${FS}"
    ;;
  eval)
    ev=(); [[ "${SCORE:-0}" == "1" ]] && ev+=(--sweep); [[ -n "${THRESHOLD:-}" ]] && ev+=(--threshold "$THRESHOLD")
    "$PY" eval_gold.py --pred "$PRED" --cases "$CASES" --out "$RES" ${ev[@]+"${ev[@]}"} ;;
  all)
    # names → train → infer(점수화) → eval(점수화) 를 차례로. 각 단계는 스크립트를 자식 프로세스로 다시 불러 실행하므로
    # 실행 중에 run.sh 가 바뀌어도 이 흐름은 영향받지 않고, 사용자가 준 변수(SEED LR EPOCHS RUN_TAG SPLIT V ...)는 그대로 전달된다.
    case "${SKIP_TRAIN:-0}" in 0|1) ;; *) echo "SKIP_TRAIN 은 0 또는 1"; exit 1 ;; esac
    all_log="logs/all_${NAME}_$(date +%Y%m%d_%H%M).log"
    all_t0=$SECONDS
    all_main() {
      local step rc el
      all_step() {   # $1=단계 이름, 나머지=환경 지정 뒤 부를 하위 명령
        step="$1"; shift
        echo; echo "===== [all] $step 시작 $(date '+%Y-%m-%d %H:%M:%S') ====="
        if "$@"; then echo "===== [all] $step 완료 ====="; return 0
        else rc=$?; echo; echo "[all] 실패: $step 단계(종료 코드 $rc). 여기서 멈춥니다."; return "$rc"; fi
      }
      echo "[all] NAME=$NAME  로그: $all_log"
      all_step names bash "$RUN_SH" names || return $?
      if [[ "${SKIP_TRAIN:-0}" == "1" ]]; then echo; echo "[all] SKIP_TRAIN=1: train 건너뜀"
      else all_step train bash "$RUN_SH" train || return $?; fi
      all_step infer env SCORE=1 SCORE_FP32=1 ONLY_LABELED=1 bash "$RUN_SH" infer || return $?
      all_step eval env SCORE=1 SCORE_FP32=1 bash "$RUN_SH" eval || return $?
      el=$((SECONDS - all_t0))
      echo; echo "===== [all] 전체 완료 ====="
      echo "로그: $all_log"
      echo "예측 파일(생성 추론용 이름, SCORE=1 실행에서는 만들지 않음): preds/${NAME}${CKPT:+-ck${CKPT}}-${CASES//,/_}${XS}.jsonl"
      echo "fp32 점수 파일: preds/${NAME}${CKPT:+-ck${CKPT}}-score-${CASES//,/_}${XS}-fp32.jsonl"
      echo "채점 결과: results/${NAME}${CKPT:+-ck${CKPT}}-score-${CASES//,/_}${XS}-fp32"
      printf '총 소요 시간: %d시간 %d분 %d초\n' $((el/3600)) $((el%3600/60)) $((el%60))
    }
    set +e
    all_main 2>&1 | tee "$all_log"
    all_rc=${PIPESTATUS[0]}
    set -e
    if [[ $all_rc -ne 0 ]]; then
      el=$((SECONDS - all_t0))
      echo "[all] 중단됨(종료 코드 $all_rc). 로그: $all_log  경과: $((el/3600))시간 $((el%3600/60))분 $((el%60))초" | tee -a "$all_log"
    fi
    exit "$all_rc"
    ;;
  cv)
    # 4 fold 를 차례로 학습→추론→채점 후 합산. 매우 오래 걸림(fold 당 학습 수 시간 + 추론). 한 fold 씩 나눠 돌려도 됨.
    for f in fold_0 fold_1 fold_2 fold_3; do
      SPLIT=$f CASES=$f NAME="${VARIANT}-$f" "$0" train
      SPLIT=$f CASES=$f NAME="${VARIANT}-$f" "$0" infer
      SPLIT=$f CASES=$f NAME="${VARIANT}-$f" "$0" eval
    done
    "$PY" eval_gold.py --pred preds/${VARIANT}-fold_?-fold_?.jsonl --cases cv_pool --out "results/${VARIANT}-cv_pool"
    ;;
  test) "$PY" -m unittest discover -s tests -v ;;
  *) sed -n 2,13p "$0"; sed -n 27,28p "$0"; exit 1 ;;
esac
