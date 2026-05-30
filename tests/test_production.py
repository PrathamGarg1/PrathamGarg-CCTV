# PROMPT: Part C production — 503 graceful degradation, batch limit 500, structured ingest errors.
# CHANGES MADE: Database unavailable returns 503 JSON; oversize batch returns 422; errors list shape.

import uuid
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from intelligence.ingestion import MAX_BATCH_SIZE


def test_ingest_batch_over_500_returns_422(client):
    events = [
        {
            "event_id": str(uuid.uuid4()),
            "store_id": "STORE_BLR_002",
            "camera_id": "CAM_ENTRY_01",
            "visitor_id": "VIS_limit",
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


def test_metrics_503_when_database_unavailable(client):
    with patch("intelligence.main.get_db_session") as mock_session:
        mock_session.side_effect = OperationalError("stmt", {}, Exception("disk I/O error"))
        r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.status_code == 503
    body = r.json()
    assert body["error"] == "database_unavailable"
    assert "trace_id" in body
    assert "message" in body


def test_ingest_errors_include_index_and_message(client):
    r = client.post(
        "/events/ingest",
        json={"events": [{"store_id": "STORE_BLR_002"}]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["rejected"] >= 1
    assert len(body["errors"]) >= 1
    err = body["errors"][0]
    assert "index" in err
    assert "message" in err


def test_heatmap_low_confidence_for_empty_store(client):
    r = client.get("/stores/STORE_EMPTY/heatmap")
    assert r.status_code == 200
    data = r.json()
    assert data["data_confidence"] == "low"


def test_anomaly_types_include_suggested_action(client):
    r = client.get("/stores/STORE_BLR_002/anomalies")
    for a in r.json()["anomalies"]:
        assert a["suggested_action"]
        assert a["severity"] in ("INFO", "WARN", "CRITICAL")
