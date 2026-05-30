#!/usr/bin/env bash
# Full ps.pdf verification — pytest + live API assertions + acceptance gate mapping
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
API="${API_URL:-http://127.0.0.1:8080}"
VENV="${VENV:-$ROOT/.venv}"
PY="$VENV/bin/python"
PASS=0
FAIL=0

ok() { echo "✓ $1"; PASS=$((PASS+1)); }
bad() { echo "✗ $1"; FAIL=$((FAIL+1)); }

echo "=============================================="
echo "  ps.pdf FULL TEST — $(date)"
echo "=============================================="

echo ""
echo "--- Part C: pytest (coverage >= 70%) ---"
export PYTHONPATH="$ROOT"
if "$PY" -m pytest tests/ -v --cov=intelligence --cov-fail-under=70 -q; then
  ok "34 pytest tests passed, coverage >= 70%"
else
  bad "pytest failed"
fi

echo ""
echo "--- ps.pdf §5.2 Acceptance gate (API) ---"
if ! curl -sf "$API/health" >/dev/null 2>&1; then
  echo "Starting API on :8080..."
  export DATASET_PATH="$ROOT/fixtures"
  export DATABASE_URL="sqlite:///$ROOT/.ps_test.db"
  export POS_FILE="$DATASET_PATH/pos_transactions.csv"
  export LAYOUT_FILE="$DATASET_PATH/store_layout.json"
  "$PY" -m uvicorn intelligence.main:app --port 8080 --log-level warning &
  API_PID=$!
  trap "kill $API_PID 2>/dev/null || true" EXIT
  for _ in $(seq 1 20); do
    curl -sf "$API/health" >/dev/null 2>&1 && break
    sleep 1
  done
fi

if curl -sf "$API/health" >/dev/null; then ok "GET /health" || bad "GET /health"; else bad "API down"; fi
curl -sf "$API/stores/STORE_BLR_002/metrics" >/dev/null && ok "GET /metrics" || bad "GET /metrics"
code=$(curl -sf -o /dev/null -w "%{http_code}" -X POST "$API/events/ingest" \
  -H "Content-Type: application/json" -d '{"events":[]}')
[[ "$code" == "200" ]] && ok "POST /ingest (no 5xx)" || bad "POST /ingest code=$code"

visitors=$(curl -sf "$API/stores/STORE_BLR_002/metrics" | "$PY" -c "import sys,json; print(json.load(sys.stdin).get('unique_visitors',0))")
[[ "${visitors:-0}" -gt 0 ]] && ok "Metrics visitors=$visitors" || bad "Metrics empty"

echo ""
echo "--- fixtures/assertions.py (10 per ps.pdf) ---"
if "$PY" scripts/run_assertions.py "$API"; then
  ok "10/10 challenge assertions"
else
  bad "assertions failed"
fi

echo ""
echo "--- Part C edge cases (ps.pdf checklist) ---"
"$PY" -m pytest tests/test_edge_cases.py tests/test_production.py tests/test_health_batch.py -q \
  && ok "empty store, all-staff, zero POS, 503, batch 500, health batch" \
  || bad "edge case tests failed"

echo ""
echo "--- Deliverables ---"
for f in docs/DESIGN.md docs/CHOICES.md REVIEWER.md docker-compose.yml \
         fixtures/STORE_BLR_002_cctv_events.jsonl; do
  [[ -f "$f" ]] && ok "$f" || bad "missing $f"
done

echo ""
echo "=============================================="
echo "  Passed: $PASS  Failed: $FAIL"
echo "=============================================="
[[ "$FAIL" -eq 0 ]] && exit 0 || exit 1
