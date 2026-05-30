# Store Intelligence — Architecture Design

## Overview

This system converts anonymised retail CCTV footage into structured behavioural events, ingests them into a Store Intelligence API, and exposes real-time analytics for offline conversion rate — the north-star metric for Apex Retail.

The architecture has four stages:

1. **Detection pipeline** (`pipeline/`) — YOLOv8 person detection + DeepSORT tracking on GPU (Modal) or locally; emits JSONL events matching the challenge schema.
2. **Event ingest** (`POST /events/ingest`) — idempotent batch ingestion into SQLite with partial success on malformed rows.
3. **Intelligence API** (`intelligence/`) — metrics, funnel, heatmap, anomalies, and health endpoints computed from ingested events and POS transactions.
4. **Live dashboard** (`dashboard/live.py`) — Streamlit UI polling metrics every 2 seconds to prove end-to-end connectivity.

## Data Flow

Raw clips and `store_layout.json` define zone polygons, entry lines, and camera mappings. The pipeline processes each clip frame-by-frame (subsampled on floor/billing cameras for cost control; full rate on entry cameras). Track state machines emit ENTRY, EXIT, ZONE_*, BILLING_QUEUE_*, and REENTRY events. Events are POSTed in batches of 100 to the API.

POS transactions (`pos_transactions.csv`) load at API startup. Conversion rate correlates visitors present in the billing zone within 5 minutes before each transaction timestamp — no customer_id required.

## Storage

SQLite via SQLAlchemy keeps deployment simple: a single file on a Docker volume survives restarts. Event deduplication uses a unique index on `event_id`. Daily baselines table stores rolling conversion rates for anomaly detection.

## Cross-Camera Deduplication

Entry camera assigns new `visitor_id` tokens. Floor and billing cameras attempt embedding match against a per-store registry before creating new IDs. Re-entry after EXIT emits `REENTRY` rather than a second ENTRY to avoid funnel inflation.

## Modal GPU Role

Modal runs `pipeline/modal_app.py` with T4 GPUs for batch processing when local hardware is insufficient. Dataset is uploaded once to a Modal Volume (`store-data`). Processed events are written back to the volume and POSTed to a configurable `API_URL` (tunnel or deployed API).

## Production Concerns

- Structured JSON logging per request with `trace_id`, `latency_ms`, `event_count`
- `GET /health` exposes per-store last event time and `STALE_FEED` warnings (>10 min lag)
- Database failures return HTTP 503 with structured body — no stack traces
- Tests target >70% coverage on `intelligence/` with edge cases: empty store, staff exclusion, idempotency, re-entry

## AI-Assisted Decisions

**1. SQLite vs PostgreSQL** — An LLM suggested PostgreSQL for multi-store scale. I chose SQLite because the acceptance gate requires `docker compose up` with zero manual DB setup, and 5 stores × 20-minute clips produce manageable row counts. PostgreSQL remains the documented migration path at 40 stores.

**2. Staff detection approach** — AI proposed a VLM pass over sampled frames for uniform classification. I implemented an HSV histogram heuristic on upper-body crops first — faster, runs on every frame, and sufficient for prototype accuracy. I plan to add optional VLM batch labelling when the real dataset arrives if heuristic precision is low.

**3. Funnel session model** — Cursor generated a per-event counting funnel initially. I overrode this with one session per `visitor_id` where REENTRY updates the existing session without incrementing unique visitor counts — matching the challenge requirement explicitly.
