# Cloud-Only Workflow (Protect Your Laptop)

You do **not** need to run Docker, GPU inference, or heavy pytest locally. Everything heavy runs in the cloud.

## What runs where

| Task | Where | Your laptop |
|------|--------|-------------|
| CCTV → events (GPU) | **Modal** (`modal run pipeline/modal_app.py`) | Nothing |
| Intelligence API | **Modal** (`modal deploy intelligence/modal_serve.py`) OR reviewer Docker | Optional |
| Tests + coverage | **GitHub Actions** (on `git push`) | Nothing |
| `docker compose up` gate | **GitHub Actions** | Nothing |
| Docs / git push | Your machine | Light |

## One-time setup (light)

```bash
pip install modal   # small CLI only
modal token new     # auth once
```

## Complete cloud flow

```bash
./scripts/cloud_only.sh

# 1. Events already at fixtures/STORE_BLR_002_cctv_events.jsonl (426 CCTV events)

# 2. Push repo → GitHub Actions proves acceptance gate
git push origin main
# Open GitHub → Actions → "Submission Gate" → must be green

# 3. (Optional) Re-run detection on Modal GPUs
modal run pipeline/modal_app.py

# 4. Host API on Modal (share URL in README for reviewers)
modal deploy intelligence/modal_serve.py
# Test: curl https://YOUR-URL/health

# 5. Stop local processes
pkill -f uvicorn 2>/dev/null; pkill -f streamlit 2>/dev/null
```

## Acceptance gate without local Docker

ps.pdf requires `docker compose up` — **reviewers** run this when they clone your repo.

**You** prove it works via **GitHub Actions** badge (same compose file, runs on Ubuntu in the cloud).

In README, add:

> Acceptance gate verified in CI: see GitHub Actions → Submission Gate.

## What to submit

Same as [SUBMISSION.md](SUBMISSION.md):

1. Private Git repo (+ invite reviewer)
2. `docs/DESIGN.md`, `docs/CHOICES.md`
3. `fixtures/STORE_BLR_002_cctv_events.jsonl` (your CCTV pipeline output, ~150KB)
4. Note: **do not commit** `CCTV Footage/*.mp4` (large + licence) — document `modal run pipeline/modal_app.py` instead

## Modal costs

~$100 credits is enough for several full pipeline runs on T4. API hosting on Modal is cheap for review period.
