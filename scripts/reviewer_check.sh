#!/usr/bin/env bash
# One script for reviewers — run after: docker compose up --build -d
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
API="${API_URL:-http://127.0.0.1:8080}"
VENV="${VENV:-$ROOT/.venv}"
PY="python3"
if [[ -x "$VENV/bin/python" ]]; then
  PY="$VENV/bin/python"
fi
export PYTHONPATH="$ROOT"
PASS=0
FAIL=0

ok() { echo "✓ $1"; PASS=$((PASS+1)); }
bad() { echo "✗ $1"; FAIL=$((FAIL+1)); }

echo "=========================================="
echo "  Reviewer smoke test — $API"
echo "=========================================="

wait_api() {
  for i in $(seq 1 30); do
    if curl -sf "$API/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  return 1
}

if ! wait_api; then
  bad "API not reachable at $API — run: docker compose up --build -d"
  exit 1
fi
ok "API reachable"

for path in health "stores/STORE_BLR_002/metrics" "stores/STORE_BLR_002/funnel" \
            "stores/STORE_BLR_002/heatmap" "stores/STORE_BLR_002/anomalies"; do
  if curl -sf "$API/$path" >/dev/null; then
    ok "GET /$path"
  else
    bad "GET /$path"
  fi
done

code=$(curl -sf -o /dev/null -w "%{http_code}" -X POST "$API/events/ingest" \
  -H "Content-Type: application/json" -d '{"events":[]}')
[[ "$code" == "200" ]] && ok "POST /events/ingest → $code" || bad "POST /events/ingest → $code"

metrics=$(curl -sf "$API/stores/STORE_BLR_002/metrics")
visitors=$("$PY" -c "import sys,json; print(json.loads(sys.argv[1]).get('unique_visitors',0))" "$metrics" 2>/dev/null || echo 0)
if [[ "${visitors:-0}" -gt 0 ]]; then
  ok "Metrics show visitors=$visitors (fixtures auto-seeded)"
else
  bad "Metrics show 0 visitors — seed may have failed"
fi

if command -v "$PY" &>/dev/null; then
  if "$PY" scripts/run_assertions.py "$API" >/tmp/reviewer_assertions.log 2>&1; then
    ok "All fixtures/assertions.py checks passed"
  else
    bad "Assertions failed — see /tmp/reviewer_assertions.log"
    tail -5 /tmp/reviewer_assertions.log >&2 || true
  fi
fi

if curl -sf http://127.0.0.1:8501 >/dev/null 2>&1; then
  ok "Dashboard on :8501 (Part E bonus)"
else
  echo "  (optional) Dashboard not up — start with docker compose (includes dashboard service)"
fi

echo ""
echo "=========================================="
echo "  Passed: $PASS  Failed: $FAIL"
echo "=========================================="
[[ "$FAIL" -eq 0 ]] && exit 0 || exit 1
