#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DATASET_PATH="${DATASET_PATH:-$ROOT/fixtures}"
export API_URL="${API_URL:-http://localhost:8080}"
export PYTHONPATH="$ROOT"
STORE="${STORE:-STORE_BLR_002}"
OUT="${OUT:-$ROOT/fixtures/out/events.jsonl}"

VENV="${VENV:-$ROOT/.venv}"
PY="python3"
if [[ -x "$VENV/bin/python" ]]; then
  PY="$VENV/bin/python"
fi

cd "$ROOT"

if [[ "${1:-}" == "--mock" ]]; then
  "$PY" -m pipeline.detect --mock --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL"
  exit 0
fi

if [[ "${1:-}" == "--dry-run" ]]; then
  "$PY" -m pipeline.detect --store "$STORE" --dataset "$DATASET_PATH" --emit "$OUT" || \
    "$PY" -m pipeline.detect --mock --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL"
  exit 0
fi

"$PY" -m pipeline.detect --store "$STORE" --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL" "$@"
