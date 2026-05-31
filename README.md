# Store Intelligence — Apex Retail

[![Submission Gate](https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions/workflows/submission.yml/badge.svg)](https://github.com/PrathamGarg1/PrathamGarg-CCTV/actions/workflows/submission.yml)

End-to-end offline retail analytics: CCTV footage → structured events → Intelligence API → live dashboard.

## For reviewers (start here)

**→ [REVIEWER.md](REVIEWER.md)** — 2-minute verification (CI badge, Docker one-liner, live Modal API, scoring map).  
**→ [docs/VIDEO_DEMO.md](docs/VIDEO_DEMO.md)** — verified commands for your submission video.

```bash
./scripts/verify_demo.sh                              # hosted API — run before recording video
docker compose up --build -d && ./scripts/reviewer_check.sh
```

| Link | Purpose |
|------|---------|
| [REVIEWER.md](REVIEWER.md) | Grading checklist + sample curls |
| [docs/DESIGN.md](docs/DESIGN.md) | Architecture + AI-assisted decisions |
| [docs/CHOICES.md](docs/CHOICES.md) | Model / schema / API rationale |
| [OpenAPI (Modal)](https://podshorts--store-intelligence-api-fastapi-app.modal.run/docs) | Live API without Docker |

**426 CCTV events** ship in `fixtures/STORE_BLR_002_cctv_events.jsonl` and auto-seed on API startup (metrics work immediately after `docker compose up`).

## Quick Start — Local (no Docker)

Use this for day-to-day development and to verify everything works:

```bash
cd retail-vision-analytics-main
./scripts/local_dev.sh test      # Part C: tests + >70% coverage
./scripts/local_dev.sh verify    # One-shot: health, ingest, metrics, funnel…
```

Or step by step:

```bash
python3 -m venv .venv && .venv/bin/pip install -r intelligence/requirements.txt -r requirements-dev.txt
export DATASET_PATH=./fixtures DATABASE_URL=sqlite:///./local_store_intel.db
export POS_FILE=./fixtures/pos_transactions.csv LAYOUT_FILE=./fixtures/store_layout.json
PYTHONPATH=. .venv/bin/uvicorn intelligence.main:app --port 8080   # terminal 1
curl http://localhost:8080/health
curl http://localhost:8080/stores/STORE_BLR_002/metrics
DATASET_PATH=./fixtures API_URL=http://localhost:8080 ./pipeline/run.sh --mock   # terminal 2
./scripts/local_dev.sh dashboard   # terminal 3 → http://localhost:8501
```

## Quick Start — Docker (submission acceptance gate)

**ps.pdf requires `docker compose up` for scoring** — reviewers clone your repo and run one command. You only need Docker **once before submit**, not for daily coding:

```bash
docker compose up --build -d
curl http://localhost:8080/health
DATASET_PATH=./fixtures ./pipeline/run.sh --mock
```

- **API docs:** http://localhost:8080/docs  
- **Live dashboard:** http://localhost:8501  

## Architecture

| Stage | Component | Description |
|-------|-----------|-------------|
| Detection | `pipeline/detect.py` | YOLOv8 + DeepSORT → JSONL events |
| Ingest | `POST /events/ingest` | Idempotent batch ingest (max 500) |
| Analytics | `intelligence/` | metrics, funnel, heatmap, anomalies |
| Dashboard | `dashboard/live.py` | Real-time metric polling |

See [docs/DESIGN.md](docs/DESIGN.md) and [docs/CHOICES.md](docs/CHOICES.md).

## Running the Detection Pipeline

### Mock mode (no video required)

```bash
DATASET_PATH=./fixtures API_URL=http://localhost:8080 ./pipeline/run.sh --mock
```

### With your CCTV Footage (included in repo)

```bash
python3 scripts/setup_cctv_dataset.py          # maps CAM 1-5 → entry/floor/billing
modal run pipeline/modal_app.py              # GPU processing (~3 min, saves events)
# OR locally (slower):
# PYTHONPATH=. DATASET_PATH=./data .venv/bin/python scripts/process_all_clips.py

python3 scripts/align_timestamps.py          # align clip times with POS window
./scripts/local_dev.sh api                   # terminal 1
./scripts/local_dev.sh pipeline              # ingest into API
```

Events file: `fixtures/STORE_BLR_002_cctv_events.jsonl` (426 events, committed) or `data/out/STORE_BLR_002_events.jsonl` after Modal/local pipeline.

### With official dataset ZIP

```bash
export DATASET_PATH=/path/to/extracted/dataset
export API_URL=http://localhost:8080
./pipeline/run.sh --store STORE_BLR_002
```

### Modal GPU (batch processing)

```bash
pip install modal
modal volume put store-data ./fixtures /
modal run pipeline/modal_app.py --api-url https://your-api-url
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/events/ingest` | Ingest up to 500 events per batch |
| GET | `/stores/{id}/metrics` | Visitors, conversion, dwell, queue |
| GET | `/stores/{id}/funnel` | Entry → Zone → Billing → Purchase |
| GET | `/stores/{id}/heatmap` | Zone visit frequency (normalized) |
| GET | `/stores/{id}/anomalies` | Queue spike, conversion drop, dead zone |
| GET | `/health` | Service status + stale feed warnings |

## Tests

```bash
pip install -r intelligence/requirements.txt -r requirements-dev.txt
pytest tests/ --cov=intelligence --cov-report=term-missing --cov-fail-under=70
```

## Dataset Integration

When you receive the challenge ZIP:

1. Extract and set `DATASET_PATH`
2. Copy `sample_events.jsonl` and `assertions.py` into `fixtures/` (optional validation)
3. Upload to Modal: `modal volume put store-data $DATASET_PATH /`
4. Run pipeline and tune `pipeline/staff.py` thresholds

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:////data/store_intel.db` | SQLite path |
| `DATASET_PATH` | `/data` | Dataset root (layout, POS, clips) |
| `API_URL` | `http://localhost:8080` | Target API for pipeline ingest |

## Cloud API (no laptop Docker)

Live API on Modal: **https://podshorts--store-intelligence-api-fastapi-app.modal.run**

- Docs: `/docs`
- Health: `/health`
- Metrics: `/stores/STORE_BLR_002/metrics`

## Submission

See **[docs/SUBMISSION.md](docs/SUBMISSION.md)** and **[docs/CLOUD_WORKFLOW.md](docs/CLOUD_WORKFLOW.md)** — run everything in the cloud, not on your laptop.

```bash
./scripts/check_submission.sh    # verify everything before submit
```

## Verify (matches ps.pdf acceptance gate)

```bash
./scripts/local_dev.sh verify          # no Docker
./scripts/run_assertions.py http://localhost:8080
```

## Submission Checklist

- [x] `docker compose up` starts API + dashboard (fixtures baked into image)
- [x] README explains pipeline → API flow
- [x] `POST /events/ingest` accepts events (partial success + idempotency)
- [x] `GET /stores/STORE_BLR_002/metrics` returns JSON
- [x] `docs/DESIGN.md` and `docs/CHOICES.md` included
- [x] Tests >70% coverage with Part C edge cases
