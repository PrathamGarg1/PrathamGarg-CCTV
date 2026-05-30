# PROMPT: Part C edge cases — all-staff store metrics, zero POS purchases, structured ingest errors.
# CHANGES MADE: Added dedicated tests for staff-only visitors, empty POS store, ingest error shape.

import uuid


def test_all_staff_store_zero_customer_visitors(client):
    events = []
    for i in range(5):
        events.append({
            "event_id": str(uuid.uuid4()),
            "store_id": "STORE_STAFF_ONLY",
            "camera_id": "CAM_ENTRY_01",
            "visitor_id": f"VIS_staff_{i}",
            "event_type": "ENTRY",
            "timestamp": "2026-03-03T15:00:00Z",
            "dwell_ms": 0,
            "is_staff": True,
            "confidence": 0.9,
            "metadata": {},
        })
    client.post("/events/ingest", json={"events": events})
    r = client.get("/stores/STORE_STAFF_ONLY/metrics")
    assert r.status_code == 200
    assert r.json()["unique_visitors"] == 0
    assert r.json()["conversion_rate"] == 0.0


def test_zero_purchases_store(client):
    events = [{
        "event_id": str(uuid.uuid4()),
        "store_id": "STORE_NO_POS",
        "camera_id": "CAM_ENTRY_01",
        "visitor_id": "VIS_nopos_1",
        "event_type": "ENTRY",
        "timestamp": "2026-03-03T16:00:00Z",
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.88,
        "metadata": {},
    }]
    client.post("/events/ingest", json={"events": events})
    r = client.get("/stores/STORE_NO_POS/metrics")
    data = r.json()
    assert data["conversion_rate"] == 0.0
    assert data["total_pos_transactions"] == 0


def test_ingest_structured_errors(client):
    r = client.post(
        "/events/ingest",
        json={"events": [{"bad": "data"}]},
    )
    assert r.status_code == 200
    body = r.json()
    assert "accepted" in body
    assert "rejected" in body
    assert "errors" in body
    assert body["rejected"] >= 1
    assert isinstance(body["errors"], list)
    assert "index" in body["errors"][0]
    assert "message" in body["errors"][0]
