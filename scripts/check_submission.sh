#!/usr/bin/env bash
# Full ps.pdf acceptance gate + submission checklist verifier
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

echo "=========================================="
echo "  Store Intelligence — Submission Check"
echo "=========================================="

# --- Deliverables (Part D + §7.2) ---
echo ""
echo "--- Deliverables ---"
for f in docs/DESIGN.md docs/CHOICES.md README.md REVIEWER.md docker-compose.yml pipeline/run.sh; do
  [[ -f "$f" ]] && ok "File exists: $f" || bad "Missing: $f"
done
EVENTS_FILE="fixtures/STORE_BLR_002_cctv_events.jsonl"
[[ -f "$EVENTS_FILE" ]] || EVENTS_FILE="data/out/STORE_BLR_002_events.jsonl"
[[ -f "$EVENTS_FILE" ]] && ok "CCTV events file: $EVENTS_FILE" || bad "Missing CCTV events (fixtures or data/out)"

DESIGN_W=$(wc -w < docs/DESIGN.md | awk '{print $1}')
CHOICES_W=$(wc -w < docs/CHOICES.md | awk '{print $1}')
if [[ "$DESIGN_W" -ge 250 ]]; then ok "DESIGN.md >= 250 words ($DESIGN_W)"; else bad "DESIGN.md too short ($DESIGN_W)"; fi
if [[ "$CHOICES_W" -ge 250 ]]; then ok "CHOICES.md >= 250 words ($CHOICES_W)"; else bad "CHOICES.md too short ($CHOICES_W)"; fi

grep -q "AI-Assisted" docs/DESIGN.md && ok "DESIGN.md has AI-Assisted Decisions" || bad "DESIGN.md missing AI-Assisted section"
grep -q "PROMPT:" tests/test_ingestion.py && ok "Test files have PROMPT blocks" || bad "Missing PROMPT blocks in tests"

# --- Tests (Part C) ---
echo ""
echo "--- Tests (Part C: >70% coverage) ---"
export PYTHONPATH="$ROOT"
"$PY" -m pytest tests/ --cov=intelligence --cov-fail-under=70 -q && ok "pytest + coverage >= 70%" || bad "pytest failed"

# --- API acceptance gate (§5.2) ---
echo ""
echo "--- API Acceptance Gate (§5.2) ---"
if "$PY" -c "import httpx; httpx.get('$API/health', timeout=5).raise_for_status()" 2>/dev/null; then
  ok "API running at $API"
  "$PY" scripts/run_assertions.py "$API" && ok "All assertions passed" || bad "Assertions failed"
else
  bad "API not running — start with: ./scripts/local_dev.sh api"
fi

# --- Docker gate ---
echo ""
echo "--- Docker (submission gate) ---"
if command -v docker &>/dev/null; then
  echo "  Run manually before submit: docker compose up --build -d"
  ok "Docker installed"
else
  echo "  ⚠ Docker not installed locally — run 'docker compose up' once before submit"
fi

# --- Pipeline output ---
echo ""
echo "--- Detection pipeline (Part A) ---"
if [[ -f fixtures/STORE_BLR_002_cctv_events.jsonl ]]; then
  ok "CCTV events in fixtures: $(wc -l < fixtures/STORE_BLR_002_cctv_events.jsonl | tr -d ' ') lines"
elif [[ -f data/out/STORE_BLR_002_events.jsonl ]]; then
  ok "CCTV events in data/out: $(wc -l < data/out/STORE_BLR_002_events.jsonl | tr -d ' ') lines"
else
  bad "No CCTV events — run: modal run pipeline/modal_app.py"
fi

echo ""
echo "=========================================="
echo "  Passed: $PASS  Failed: $FAIL"
echo "=========================================="
[[ "$FAIL" -eq 0 ]] && exit 0 || exit 1
