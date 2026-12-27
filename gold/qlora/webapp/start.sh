#!/bin/bash
# 맥·리눅스 실행.  ./start.sh            앱만 실행(모델 서버는 따로)
#                  ./start.sh gemma      Gemma 모델 서버(애플 실리콘 맥)와 앱을 함께 실행
# 설정은 환경변수나 이 폴더의 .env 로 준다(docs/운영_안내서.md).
set -euo pipefail
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
PY="${OPIS_PYTHON:-.venv/bin/python}"
PIDS=()
# 어떻게 끝나든 여기서 켠 프로그램만 함께 끈다
trap '[ ${#PIDS[@]} -eq 0 ] || kill "${PIDS[@]}" 2>/dev/null || true' EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
if [ "${1:-}" = gemma ]; then
  : "${GEMMA_ADAPTER:?어댑터 폴더를 GEMMA_ADAPTER 로 지정하세요}" "${GEMMA_PYTHON:?MLX 가 설치된 파이썬을 GEMMA_PYTHON 으로 지정하세요}"
  export OPIS_MODELS="${OPIS_MODELS:-gemma4-e4b-mlx}"
  "$GEMMA_PYTHON" model_servers/gemma_mlx/server.py --adapter "$GEMMA_ADAPTER" --port "${GEMMA_PORT:-8781}" ${GEMMA_MODEL:+--model "$GEMMA_MODEL"} ${GEMMA_MAX_INPUT_TOKENS:+--max-input-tokens "$GEMMA_MAX_INPUT_TOKENS"} &
  PIDS+=($!)
  until curl -sf "http://127.0.0.1:${GEMMA_PORT:-8781}/health" >/dev/null; do
    kill -0 "${PIDS[0]}" 2>/dev/null || { echo "모델 서버가 켜지지 않았습니다." >&2; exit 1; }
    sleep 1
  done
fi
"$PY" -m opis_web serve &
PIDS+=($!)
wait $!
