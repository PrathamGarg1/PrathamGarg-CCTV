# Submission Guide (ps.pdf)

**Repo:** https://github.com/PrathamGarg1/PrathamGarg-CCTV  
**Reviewer quick start:** [REVIEWER.md](../REVIEWER.md)  
**CI status:** https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions  

## What to submit

| Item | Location | Required |
|------|----------|----------|
| **Git repository** | Private repo URL | Yes — invite reviewer from challenge email |
| **DESIGN.md** | `docs/DESIGN.md` | Yes (>250 words, includes **AI-Assisted Decisions**) |
| **CHOICES.md** | `docs/CHOICES.md` | Yes (>250 words: model, schema, API decision) |
| **README.md** | `README.md` | Yes (5-command setup + pipeline instructions) |
| **Working code** | Full repo | Yes |
| **docker compose up** | `docker-compose.yml` | Yes — acceptance gate |
| **Test PROMPT blocks** | `tests/test_*.py` | Yes (top of each test file) |
| **Live dashboard URL** | README note | Optional (+10 bonus) — `http://localhost:8501` |

You do **not** submit the CCTV video files if the challenge forbids redistribution — confirm licence in your email. Submit code that reads clips from `CCTV Footage/` or `DATASET_PATH`.

## Acceptance gate (must pass before scoring)

From ps.pdf §5.2:

1. `docker compose up` starts the API (no manual steps beyond clone)
2. README explains detection pipeline → events output path
3. `POST /events/ingest` returns non-5xx
4. `GET /stores/STORE_BLR_002/metrics` returns valid JSON
5. `DESIGN.md` + `CHOICES.md` exist and are substantive

## Laptop-free (recommended)

**You do not need Docker or GPU on your machine.** See [CLOUD_WORKFLOW.md](CLOUD_WORKFLOW.md):

- **GitHub Actions** — runs tests + `docker compose up` on GitHub servers when you `git push`
- **Modal** — runs CCTV pipeline + can host the API (`modal deploy intelligence/modal_serve.py`)

```bash
./scripts/cloud_only.sh
git push    # then check Actions tab — green = acceptance gate passed
```

## How to check everything (one command)

```bash
cd retail-vision-analytics-main
./scripts/local_dev.sh api          # terminal 1 — if not running
./scripts/check_submission.sh       # runs tests + assertions + file checks
```

Or step by step:

```bash
# 1. Tests (>70% coverage, Part C)
PYTHONPATH=. .venv/bin/pytest tests/ --cov=intelligence --cov-fail-under=70

# 2. API assertions (Part B)
.venv/bin/python scripts/run_assertions.py http://localhost:8080

# 3. All endpoints manually
open http://localhost:8080/docs

# 4. Docker gate (do once before submit)
docker compose up --build -d
curl http://localhost:8080/health
curl http://localhost:8080/stores/STORE_BLR_002/metrics

# 5. Pipeline + CCTV (Part A)
ls -la data/out/STORE_BLR_002_events.jsonl   # should have ~400+ events
```

## Pre-submit checklist

- [x] `./scripts/check_submission.sh` exits 0 (with API running)
- [x] GitHub Actions **Submission Gate** green on `main`
- [x] `docker compose up --build` verified in CI
- [ ] **Make repo private** + invite reviewer (Settings → Collaborators)
- [x] No secrets (.env, API keys) committed
- [x] `fixtures/STORE_BLR_002_cctv_events.jsonl` committed (426 events)
- [ ] Record 30-min follow-up video answers (5 questions from your code, after submission)

## Email template for reviewer

```
Subject: Apex Store Intelligence — Pratham Garg

Hi,

Submission repo (please request access if private):
https://github.com/PrathamGarg1/PrathamGarg-CCTV

Fast verification:
1. Actions tab (green Submission Gate): https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions
2. Or: git clone … && docker compose up --build -d && ./scripts/reviewer_check.sh
3. REVIEWER.md in repo root maps every rubric item to code/files.

Live API (optional): https://podshorts--store-intelligence-api-fastapi-app.modal.run/docs

Docs: docs/DESIGN.md, docs/CHOICES.md

Thanks,
Pratham
```

## Scoring map (100 points)

| Part | Points | Your implementation |
|------|--------|---------------------|
| A — Detection pipeline | 30 | `pipeline/detect.py` + Modal + `data/out/*.jsonl` |
| B — Intelligence API | 35 | `intelligence/` — 6 endpoints |
| C — Production | 20 | Docker, logs, tests 84% coverage |
| D — AI engineering | 15 | DESIGN.md, CHOICES.md, PROMPT in tests |
| E — Live dashboard | +10 | `dashboard/live.py` :8501 |

## After submission

You receive **5 contextual questions** by email (48h to record video). Prepare by reading your own `CHOICES.md` and `pipeline/detect.py` — they ask about trade-offs you made, not generic CV theory.
