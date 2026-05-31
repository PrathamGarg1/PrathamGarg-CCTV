# Video Demo Guide (verified commands)

Run this **before recording** to confirm everything works:

```bash
./scripts/verify_demo.sh
```

Expected: all checks pass against the hosted Modal API.

For Docker (full dashboard demo):

```bash
docker compose up --build -d
./scripts/verify_demo.sh http://127.0.0.1:8080
./scripts/reviewer_check.sh
```

---

## Demo URLs (all verified)

| What | URL |
|------|-----|
| Swagger UI | https://podshorts--store-intelligence-api-fastapi-app.modal.run/docs |
| Health | https://podshorts--store-intelligence-api-fastapi-app.modal.run/health |
| Metrics | https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/metrics |
| Funnel | https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/funnel |
| Heatmap | https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/heatmap |
| Anomalies | https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/anomalies |
| Local API docs | http://localhost:8080/docs (after `docker compose up`) |
| Dashboard | http://localhost:8501 (after `docker compose up`) |
| CI badge | https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions |

---

## 3-minute video script

### Part 1 — Intro (20 sec)

Say: *"Store Intelligence converts CCTV into retail analytics — detection pipeline, FastAPI, live dashboard. Store STORE_BLR_002, 426 CCTV events."*

### Part 2 — Live API, no install (60 sec)

Open Swagger: `...modal.run/docs`

Run in terminal (copy-paste):

```bash
./scripts/verify_demo.sh
```

Or manually:

```bash
curl -s https://podshorts--store-intelligence-api-fastapi-app.modal.run/health | python3 -m json.tool
curl -s https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/metrics | python3 -m json.tool
curl -s https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/funnel | python3 -m json.tool
curl -s https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/heatmap | python3 -m json.tool
curl -s https://podshorts--store-intelligence-api-fastapi-app.modal.run/stores/STORE_BLR_002/anomalies | python3 -m json.tool
curl -s -X POST https://podshorts--store-intelligence-api-fastapi-app.modal.run/events/ingest \
  -H "Content-Type: application/json" -d '{"events":[]}' | python3 -m json.tool
```

Point at: `unique_visitors`, `conversion_rate`, funnel `stages`, heatmap `zones`.

### Part 3 — Docker acceptance gate (60 sec)

```bash
git clone https://github.com/PrathamGarg1/PrathamGarg-CCTV.git
cd PrathamGarg-CCTV
docker compose up --build -d
./scripts/reviewer_check.sh
```

Show: **Passed: 14, Failed: 0** (or 13+ if dashboard optional line).

### Part 4 — Dashboard bonus (+10 pts) (30 sec)

Open http://localhost:8501 — show Unique Visitors, Conversion Rate, funnel bars, auto-refresh.

### Part 5 — Pipeline + docs (30 sec)

```bash
wc -l fixtures/STORE_BLR_002_cctv_events.jsonl
DATASET_PATH=./fixtures API_URL=http://localhost:8080 ./pipeline/run.sh --mock
```

Flash in editor: `pipeline/detect.py`, `docs/DESIGN.md` (AI-Assisted Decisions), `REVIEWER.md`.

### Part 6 — CI (15 sec)

Show green **Submission Gate** on GitHub Actions.

---

## Do NOT record

- `pip install` or Docker downloading images (pre-warm before recording)
- YOLO/Modal GPU processing (too slow)
- Failed commands — run `./scripts/verify_demo.sh` first
