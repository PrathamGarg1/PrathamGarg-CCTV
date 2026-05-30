#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export DATASET_PATH="${DATASET_PATH:-$ROOT/fixtures}"
export API_URL="${API_URL:-http://localhost:8080}"
STORE="${STORE:-STORE_BLR_002}"
OUT="${OUT:-$ROOT/fixtures/out/events.jsonl}"

cd "$ROOT"

if [[ "${1:-}" == "--mock" ]]; then
  python3 -m pipeline.detect --mock --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL"
  exit 0
fi

if [[ "${1:-}" == "--dry-run" ]]; then
  python3 -m pipeline.detect --store "$STORE" --dataset "$DATASET_PATH" --emit "$OUT" || \
    python3 -m pipeline.detect --mock --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL"
  exit 0
fi

python3 -m pipeline.detect --store "$STORE" --dataset "$DATASET_PATH" --emit "$OUT" --api-url "$API_URL" "$@"
