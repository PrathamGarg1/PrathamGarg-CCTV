#!/usr/bin/env bash
# Verify every endpoint reviewers (and your demo video) should show.
# Usage:
#   ./scripts/verify_demo.sh                    # Modal hosted API (default)
#   ./scripts/verify_demo.sh http://127.0.0.1:8080   # local / Docker API
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API="${1:-https://podshorts--store-intelligence-api-fastapi-app.modal.run}"
VENV="${VENV:-$ROOT/.venv}"
PY="${PY:-python3}"
if [[ -x "$VENV/bin/python" ]]; then
  PY="$VENV/bin/python"
fi

PASS=0
FAIL=0

ok() { echo "✓ $1"; PASS=$((PASS + 1)); }
bad() { echo "✗ $1"; FAIL=$((FAIL + 1)); }

echo "=========================================="
echo "  Demo verification — $API"
echo "=========================================="

wait_api() {
  for _ in $(seq 1 30); do
    if curl -sf "$API/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  return 1
}

if ! wait_api; then
  bad "API not reachable — start Docker: docker compose up --build -d"
  echo "  Or use Modal: $API"
  exit 1
fi
ok "API reachable"

for path in health "stores/STORE_BLR_002/metrics" "stores/STORE_BLR_002/funnel" \
            "stores/STORE_BLR_002/heatmap" "stores/STORE_BLR_002/anomalies"; do
  code=$(curl -sf -o /tmp/demo_resp.json -w "%{http_code}" "$API/$path" || echo "000")
  if [[ "$code" == "200" ]]; then
    ok "GET /$path → 200"
  else
    bad "GET /$path → $code"
  fi
done

code=$(curl -sf -o /tmp/demo_ingest.json -w "%{http_code}" -X POST "$API/events/ingest" \
  -H "Content-Type: application/json" -d '{"events":[]}' || echo "000")
[[ "$code" == "200" ]] && ok "POST /events/ingest → 200" || bad "POST /events/ingest → $code"

docs_code=$(curl -sf -o /dev/null -w "%{http_code}" "$API/docs" || echo "000")
[[ "$docs_code" == "200" ]] && ok "GET /docs (Swagger UI) → 200" || bad "GET /docs → $docs_code"

metrics=$(curl -sf "$API/stores/STORE_BLR_002/metrics")
visitors=$("$PY" -c "import sys,json; print(json.loads(sys.argv[1]).get('unique_visitors',0))" "$metrics" 2>/dev/null || echo 0)
conversion=$("$PY" -c "import sys,json; print(json.loads(sys.argv[1]).get('conversion_rate',0))" "$metrics" 2>/dev/null || echo 0)
if [[ "${visitors:-0}" -gt 0 ]]; then
  ok "Metrics: unique_visitors=$visitors, conversion_rate=$conversion"
else
  bad "Metrics show 0 visitors — seed may have failed"
fi

export PYTHONPATH="$ROOT"
if "$PY" scripts/run_assertions.py "$API" >/tmp/demo_assertions.log 2>&1; then
  ok "All fixtures/assertions.py checks passed"
else
  bad "Assertions failed — tail /tmp/demo_assertions.log"
  tail -5 /tmp/demo_assertions.log >&2 || true
fi

if [[ "$API" == http://127.0.0.1:* ]] || [[ "$API" == http://localhost:* ]]; then
  if curl -sf http://127.0.0.1:8501 >/dev/null 2>&1; then
    ok "Dashboard on http://127.0.0.1:8501"
  else
    echo "  (optional) Dashboard not up — run: docker compose up --build -d"
  fi
fi

echo ""
echo "Sample metrics response:"
curl -sf "$API/stores/STORE_BLR_002/metrics" | "$PY" -m json.tool | head -20

echo ""
echo "=========================================="
echo "  Passed: $PASS  Failed: $FAIL"
echo "=========================================="
[[ "$FAIL" -eq 0 ]] && exit 0 || exit 1
