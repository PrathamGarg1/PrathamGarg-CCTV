#!/usr/bin/env bash
# Complete submission workflow in the CLOUD — nothing heavy on your laptop.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "=============================================="
echo "  Cloud-only workflow (laptop stays light)"
echo "=============================================="
echo ""

echo "Step 1: Sync CCTV events into fixtures (for Docker CI & Modal API)..."
python3 scripts/setup_cctv_dataset.py 2>/dev/null || true
if [[ -f data/out/STORE_BLR_002_events.jsonl ]]; then
  cp data/out/STORE_BLR_002_events.jsonl fixtures/STORE_BLR_002_cctv_events.jsonl
  echo "  -> fixtures/STORE_BLR_002_cctv_events.jsonl ($(wc -l < fixtures/STORE_BLR_002_cctv_events.jsonl | tr -d ' ') events)"
else
  echo "  -> Using existing fixtures/STORE_BLR_002_cctv_events.jsonl"
fi

echo ""
echo "Step 2: Push to GitHub — CI runs tests + docker compose on THEIR servers:"
echo "  git add -A && git commit -m 'submission ready' && git push"
echo "  Then open: GitHub → Actions → 'Submission Gate' (green = acceptance gate passed)"
echo ""

echo "Step 3: Modal GPU pipeline (optional re-process CCTV — runs on Modal GPUs):"
echo "  modal run pipeline/modal_app.py"
echo ""

echo "Step 4: Deploy API to Modal (no local Docker):"
echo "  modal deploy intelligence/modal_serve.py"
echo "  Use the printed URL for /health and /stores/STORE_BLR_002/metrics"
echo ""

echo "Step 5: Stop anything running locally (free your laptop):"
echo "  pkill -f 'uvicorn intelligence' 2>/dev/null || true"
echo "  pkill -f streamlit 2>/dev/null || true"
echo ""

echo "You do NOT need Docker on your laptop."
echo "Reviewers run: docker compose up (from your repo)."
echo "Full guide: docs/SUBMISSION.md + docs/CLOUD_WORKFLOW.md"
