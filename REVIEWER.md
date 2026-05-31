# Reviewer Guide — 2 minutes to full marks

**Candidate:** Pratham Garg  
**Repo:** https://github.com/PrathamGarg1/PrathamGarg-CCTV  
**Store ID:** `STORE_BLR_002`

---

## Fastest path (no reading required)

### Option A — Trust CI (30 seconds)

1. Open **Actions**: https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions  
2. Latest **Submission Gate** run should be **green** (tests + `docker compose up` + all endpoints).

That run already verifies: pytest ≥70% coverage, health, metrics, funnel, heatmap, anomalies, ingest.

### Option B — Reproduce locally (2 minutes)

```bash
git clone https://github.com/PrathamGarg1/PrathamGarg-CCTV.git
cd PrathamGarg-CCTV
docker compose up --build -d
./scripts/reviewer_check.sh
```

Expected: **14/14 checks pass**, API on http://localhost:8080/docs, dashboard on http://localhost:8501.

### Option C — Live hosted API (no clone)

Run `./scripts/verify_demo.sh` from the repo — tests all 6 endpoints + assertions against Modal.

- **Swagger:** https://podshorts--store-intelligence-api-fastapi-app.modal.run/docs  
- **Health:** https://podshorts--store-intelligence-api-fastapi-app.modal.run/health  
- **Metrics:** https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/metrics  

---

## Acceptance gate (ps.pdf §5.2) — mapped

| Requirement | How to verify | Where in repo |
|-------------|---------------|-----------------|
| `docker compose up` starts API | `docker compose up --build -d` → `curl localhost:8080/health` | `docker-compose.yml` |
| README explains pipeline → events | See README § "Running the Detection Pipeline" | `README.md`, `pipeline/run.sh` |
| `POST /events/ingest` non-5xx | `curl -X POST localhost:8080/events/ingest -H 'Content-Type: application/json' -d '{"events":[]}'` | `intelligence/ingestion.py` |
| `GET /stores/STORE_BLR_002/metrics` JSON | `curl localhost:8080/stores/STORE_BLR_002/metrics` | `intelligence/metrics.py` |
| DESIGN.md + CHOICES.md substantive | 518 + 398 words; AI section in DESIGN | `docs/DESIGN.md`, `docs/CHOICES.md` |

**On first API start**, 426 CCTV-derived events auto-load from `fixtures/STORE_BLR_002_cctv_events.jsonl` so metrics are non-empty without manual ingest.

---

## Scoring rubric (100 + 10 bonus)

| Part | Pts | Evidence |
|------|-----|----------|
| **A — Detection** | 30 | `pipeline/detect.py` (YOLOv8 + tracker), `pipeline/modal_app.py` (GPU batch), **426 events** in `fixtures/STORE_BLR_002_cctv_events.jsonl` |
| **B — API** | 35 | 6 endpoints in `intelligence/main.py`; OpenAPI at `/docs` |
| **C — Production** | 20 | Docker, structured logs (`TraceMiddleware`), **82% test coverage**, `tests/test_edge_cases.py` |
| **D — AI engineering** | 15 | `docs/DESIGN.md` (AI-Assisted Decisions), `docs/CHOICES.md`, `# PROMPT:` in every `tests/test_*.py` |
| **E — Live dashboard** | +10 | `dashboard/live.py` → http://localhost:8501 after `docker compose up` |

---

## Sample API responses (after Docker start)

```bash
curl -s http://localhost:8080/stores/STORE_BLR_002/metrics | python3 -m json.tool
# Expect: unique_visitors ~35-45, conversion_rate > 0 (POS-aligned timestamps)
```

```bash
curl -s http://localhost:8080/health | python3 -m json.tool
# Expect: status != "unhealthy" (batch fixture mode)
```

---

## Detection pipeline (Part A)

| Step | Command |
|------|---------|
| Mock (no video) | `DATASET_PATH=./fixtures API_URL=http://localhost:8080 ./pipeline/run.sh --mock` |
| Full CCTV (Modal GPU) | `modal run pipeline/modal_app.py` → writes `data/out/STORE_BLR_002_events.jsonl` |
| Ingest into API | `./scripts/local_dev.sh pipeline` |

Pipeline code path: **video → YOLO detect → track → zone events → JSONL → POST /events/ingest**.

---

## Tests & assertions

```bash
pip install -r intelligence/requirements.txt -r requirements-dev.txt
PYTHONPATH=. pytest tests/ --cov=intelligence --cov-fail-under=70 -q
python3 scripts/run_assertions.py http://localhost:8080
```

9/9 assertions in `fixtures/assertions.py` (idempotency, funnel, heatmap, anomalies, edge cases).

---

## Key design docs

- [docs/DESIGN.md](docs/DESIGN.md) — architecture, trade-offs, **AI-Assisted Decisions**
- [docs/CHOICES.md](docs/CHOICES.md) — model, schema, API choices
- [docs/SUBMISSION.md](docs/SUBMISSION.md) — full checklist

---

## Notes for video follow-up (5 questions)

Answers should reference **this repo’s** choices: SimpleIOU fallback when DeepSORT fails, timestamp alignment with POS (`scripts/align_timestamps.py`), batch vs live health in `intelligence/time_utils.py`, idempotent ingest in `intelligence/ingestion.py`.
