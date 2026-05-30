"""FastAPI Store Intelligence API."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from intelligence.anomalies import compute_anomalies
from intelligence.db import get_db_session, init_db
from intelligence.funnel import compute_funnel
from intelligence.health import compute_health
from intelligence.ingestion import ingest_events
from intelligence.metrics import compute_heatmap, compute_metrics
from intelligence.middleware import TraceMiddleware
from intelligence.models import IngestRequest

_db_ready = False


def _ensure_db_ready():
    """Lazy init so Modal/web workers pass health checks before heavy seed."""
    global _db_ready
    if _db_ready:
        return
    init_db()
    _auto_seed_if_empty()
    _db_ready = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Docker: seed on startup. Modal: lazy init on first request (faster cold start).
    if os.getenv("MODAL_ENVIRONMENT") or os.getenv("LAZY_DB_INIT", "").lower() in ("1", "true"):
        yield
    else:
        _ensure_db_ready()
        yield


def _auto_seed_if_empty():
    """Load fixture events on first startup so metrics work out of the box."""
    from pathlib import Path
    from intelligence.db import EventRow, get_db_session
    from intelligence.ingestion import ingest_events_with_session

    try:
        with get_db_session() as session:
            if session.query(EventRow).count() > 0:
                return
            data_path = Path(os.getenv("DATASET_PATH", "/data"))
            seed_file = os.getenv("EVENTS_SEED_FILE")
            candidates = []
            if seed_file:
                candidates.append(Path(seed_file))
            candidates.extend([
                data_path / "out" / "STORE_BLR_002_events.jsonl",
                data_path / "STORE_BLR_002_cctv_events.jsonl",
                Path("/app/fixtures/STORE_BLR_002_cctv_events.jsonl"),
                data_path / "sample_events.jsonl",
                Path("/app/fixtures/sample_events.jsonl"),
            ])
            fixture = next((p for p in candidates if p.exists()), None)
            if not fixture:
                return
            import json
            events = []
            with open(fixture) as f:
                for line in f:
                    if line.strip():
                        events.append(json.loads(line))
            if events:
                ingest_events_with_session(session, events)
    except Exception:
        pass


app = FastAPI(
    title="Store Intelligence API",
    description="Apex Retail offline analytics",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(TraceMiddleware)


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", "unknown")


def _db_unavailable_response(request: Request) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "error": "database_unavailable",
            "message": "Service temporarily unavailable. Please retry.",
            "trace_id": _trace_id(request),
        },
    )


@app.middleware("http")
async def lazy_db_middleware(request: Request, call_next):
    if request.url.path not in ("/", "/openapi.json"):
        _ensure_db_ready()
    return await call_next(request)


@app.get("/")
async def root():
    return {"message": "Store Intelligence API", "docs": "/docs"}


@app.post("/events/ingest")
async def events_ingest(request: Request, body: IngestRequest):
    from intelligence.ingestion import MAX_BATCH_SIZE, ingest_events_with_session

    request.state.event_count = len(body.events)
    if len(body.events) > MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Batch size exceeds maximum of {MAX_BATCH_SIZE}",
        )
    try:
        with get_db_session() as session:
            result = ingest_events_with_session(session, body.events)
        return result.model_dump()
    except OperationalError:
        return _db_unavailable_response(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/stores/{store_id}/metrics")
async def store_metrics(store_id: str, request: Request):
    try:
        with get_db_session() as session:
            return compute_metrics(session, store_id)
    except OperationalError:
        return _db_unavailable_response(request)


@app.get("/stores/{store_id}/funnel")
async def store_funnel(store_id: str, request: Request):
    try:
        with get_db_session() as session:
            return compute_funnel(session, store_id)
    except OperationalError:
        return _db_unavailable_response(request)


@app.get("/stores/{store_id}/heatmap")
async def store_heatmap(store_id: str, request: Request):
    try:
        with get_db_session() as session:
            return compute_heatmap(session, store_id)
    except OperationalError:
        return _db_unavailable_response(request)


@app.get("/stores/{store_id}/anomalies")
async def store_anomalies(store_id: str, request: Request):
    try:
        with get_db_session() as session:
            return compute_anomalies(session, store_id)
    except OperationalError:
        return _db_unavailable_response(request)


@app.get("/health")
async def health(request: Request):
    try:
        with get_db_session() as session:
            return compute_health(session)
    except OperationalError:
        return _db_unavailable_response(request)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        raise exc
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "An unexpected error occurred",
            "trace_id": _trace_id(request),
        },
    )
