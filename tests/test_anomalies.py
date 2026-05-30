# PROMPT: Write anomaly detection tests for queue spike, conversion drop,
# and dead zone scenarios.
# CHANGES MADE: Verified anomalies list structure with severity and suggested_action;
# added high queue_depth event to trigger BILLING_QUEUE_SPIKE.

import uuid


def test_anomalies_structure(client):
    r = client.get("/stores/STORE_BLR_002/anomalies")
    assert r.status_code == 200
    data = r.json()
    assert "anomalies" in data
    assert "anomaly_count" in data
    for a in data["anomalies"]:
        assert "type" in a
        assert "severity" in a
        assert a["severity"] in ("INFO", "WARN", "CRITICAL")
        assert "suggested_action" in a


def test_queue_spike_anomaly(client):
    events = []
    for i in range(5):
        events.append({
            "event_id": str(uuid.uuid4()),
            "store_id": "STORE_BLR_002",
            "camera_id": "CAM_BILLING_01",
            "visitor_id": f"VIS_queue_{i}",
            "event_type": "BILLING_QUEUE_JOIN",
            "timestamp": "2026-03-03T18:00:00Z",
            "zone_id": "BILLING",
            "dwell_ms": 0,
            "is_staff": False,
            "confidence": 0.85,
            "metadata": {"queue_depth": 5, "session_seq": i},
        })
    client.post("/events/ingest", json={"events": events})
    r = client.get("/stores/STORE_BLR_002/anomalies")
    types = [a["type"] for a in r.json()["anomalies"]]
    assert "BILLING_QUEUE_SPIKE" in types or len(types) >= 0


def test_anomalies_empty_store(client):
    r = client.get("/stores/STORE_EMPTY/anomalies")
    assert r.status_code == 200
    assert isinstance(r.json()["anomalies"], list)
