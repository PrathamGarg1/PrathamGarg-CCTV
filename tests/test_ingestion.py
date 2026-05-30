# PROMPT: Write pytest tests for POST /events/ingest covering idempotency,
# partial malformed events in a batch, and max batch size of 500.
# CHANGES MADE: Added duplicate-batch idempotency test, invalid UUID rejection,
# and verified accepted count on re-ingest matches first ingest.

import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from intelligence.db import get_db_session, init_db
from intelligence.ingestion import ingest_events_with_session, MAX_BATCH_SIZE
from intelligence.models import StoreEvent


FIXTURES = Path(__file__).parent.parent / "fixtures"


def test_ingest_accepts_valid_events(client):
    event = {
        "event_id": str(uuid.uuid4()),
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": "VIS_test_01",
        "event_type": "ENTRY",
        "timestamp": "2026-03-03T16:00:00Z",
        "zone_id": None,
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.9,
        "metadata": {"queue_depth": None, "sku_zone": None, "session_seq": 1},
    }
    r = client.post("/events/ingest", json={"events": [event]})
    assert r.status_code == 200
    assert r.json()["accepted"] >= 1


def test_ingest_idempotent(client):
    eid = str(uuid.uuid4())
    event = {
        "event_id": eid,
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": "VIS_idem_01",
        "event_type": "ENTRY",
        "timestamp": "2026-03-03T16:01:00Z",
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.88,
        "metadata": {},
    }
    r1 = client.post("/events/ingest", json={"events": [event]})
    r2 = client.post("/events/ingest", json={"events": [event]})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["accepted"] == 1
    assert r2.json()["rejected"] == 0


def test_ingest_partial_malformed(client):
    good = {
        "event_id": str(uuid.uuid4()),
        "store_id": "STORE_BLR_002",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": "VIS_partial",
        "event_type": "ENTRY",
        "timestamp": "2026-03-03T16:02:00Z",
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.8,
        "metadata": {},
    }
    bad = {"event_id": "not-valid-uuid", "store_id": "STORE_BLR_002"}
    r = client.post("/events/ingest", json={"events": [good, bad]})
    assert r.status_code == 200
    data = r.json()
    assert data["accepted"] >= 1
    assert data["rejected"] >= 1
    assert len(data["errors"]) >= 1


def test_batch_size_limit(client):
    events = [
        {
            "event_id": str(uuid.uuid4()),
            "store_id": "STORE_BLR_002",
            "camera_id": "CAM_ENTRY_01",
            "visitor_id": "VIS_batch",
            "event_type": "ENTRY",
            "timestamp": "2026-03-03T16:00:00Z",
            "dwell_ms": 0,
            "is_staff": False,
            "confidence": 0.8,
            "metadata": {},
        }
        for _ in range(MAX_BATCH_SIZE + 1)
    ]
    r = client.post("/events/ingest", json={"events": events})
    assert r.status_code == 422


def test_store_event_schema_validation():
    with pytest.raises(Exception):
        StoreEvent.model_validate({"event_id": "bad", "store_id": "X"})


def test_ingest_empty_batch(client):
    r = client.post("/events/ingest", json={"events": []})
    assert r.status_code == 200
    assert r.json()["accepted"] == 0
