"""
Deploy Store Intelligence API to Modal (cloud — no local Docker/GPU).

  modal deploy intelligence/modal_serve.py

URL: https://<workspace>--store-intelligence-api-fastapi-app.modal.run/docs
"""

from pathlib import Path

import modal

app = modal.App("store-intelligence-api")

_REPO = Path(__file__).resolve().parent.parent

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi>=0.100.0",
        "uvicorn>=0.22.0",
        "pydantic>=2.0.0",
        "sqlalchemy>=2.0.0",
        "python-multipart>=0.0.6",
        "httpx>=0.24.0",
    )
    .add_local_dir(_REPO / "intelligence", remote_path="/app/intelligence")
    .add_local_dir(_REPO / "fixtures", remote_path="/app/fixtures")
)

volume = modal.Volume.from_name("store-intel-db", create_if_missing=True)


def _configure_runtime():
    """Env + DB path before importing FastAPI app (avoids Modal crash-loop)."""
    import os
    import sys
    from pathlib import Path

    if "/app" not in sys.path:
        sys.path.insert(0, "/app")

    Path("/data/db").mkdir(parents=True, exist_ok=True)

    os.environ["DATABASE_URL"] = "sqlite:////data/db/store_intel.db"
    os.environ["DATASET_PATH"] = "/app/fixtures"
    os.environ["POS_FILE"] = "/app/fixtures/pos_transactions.csv"
    os.environ["LAYOUT_FILE"] = "/app/fixtures/store_layout.json"
    os.environ["EVENTS_SEED_FILE"] = "/app/fixtures/STORE_BLR_002_cctv_events.jsonl"
    os.environ["LAZY_DB_INIT"] = "1"
    os.environ["PYTHONPATH"] = "/app"


@app.function(
    image=image,
    volumes={"/data": volume},
    timeout=600,
)
@modal.concurrent(max_inputs=100)
@modal.asgi_app()
def fastapi_app():
    _configure_runtime()
    from intelligence.main import app as fastapi_application

    return fastapi_application


@app.function(image=image, volumes={"/data": volume})
def smoke_test():
    """Run after deploy: modal run intelligence/modal_serve.py::smoke_test"""
    _configure_runtime()
    from intelligence.db import init_db, get_db_session, EventRow
    from intelligence.health import compute_health

    init_db()
    with get_db_session() as session:
        n = session.query(EventRow).count()
        health = compute_health(session)
    return {"events": n, "health_status": health.get("status")}


@app.function(image=image, volumes={"/data": volume})
def reseed_cctv_events():
    """Reload full CCTV fixture (426 events). Run once after deploy if metrics look empty."""
    import json
    from pathlib import Path

    _configure_runtime()
    from intelligence.db import EventRow, get_db_session, init_db
    from intelligence.ingestion import ingest_events_with_session

    init_db()
    fixture = Path("/app/fixtures/STORE_BLR_002_cctv_events.jsonl")
    events = []
    with open(fixture) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    with get_db_session() as session:
        session.query(EventRow).delete()
        session.commit()
        result = ingest_events_with_session(session, events)
    volume.commit()
    return {"seeded": len(events), "accepted": result.accepted, "rejected": result.rejected}


@app.local_entrypoint()
def main():
    print("Deploy:  modal deploy intelligence/modal_serve.py")
    print("Smoke:   modal run intelligence/modal_serve.py::smoke_test")
    print("URL:     .../docs  and  .../health")
