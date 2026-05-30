"""
Example assertions for Store Intelligence API validation.
Replace with official assertions.py when dataset ZIP arrives.
"""

import httpx

API_BASE = "http://localhost:8080"
STORE_ID = "STORE_BLR_002"


def assert_health_ok(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data
    assert "stores" in data
    return True


def assert_metrics_valid(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/stores/{STORE_ID}/metrics")
    assert r.status_code == 200
    data = r.json()
    assert data["store_id"] == STORE_ID
    assert "unique_visitors" in data
    assert "conversion_rate" in data
    assert data["unique_visitors"] is not None
    assert isinstance(data["conversion_rate"], (int, float))
    return True


def assert_funnel_valid(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/stores/{STORE_ID}/funnel")
    assert r.status_code == 200
    data = r.json()
    assert "stages" in data
    assert len(data["stages"]) >= 4
    return True


def assert_heatmap_valid(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/stores/{STORE_ID}/heatmap")
    assert r.status_code == 200
    data = r.json()
    assert "zones" in data
    assert "data_confidence" in data
    return True


def assert_anomalies_valid(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/stores/{STORE_ID}/anomalies")
    assert r.status_code == 200
    data = r.json()
    assert "anomalies" in data
    return True


def assert_ingest_accepts_events(client: httpx.Client, events: list) -> bool:
    r = client.post(f"{API_BASE}/events/ingest", json={"events": events[:5]})
    assert r.status_code == 200
    data = r.json()
    assert "accepted" in data
    assert data["accepted"] >= 0
    return True


def assert_ingest_idempotent(client: httpx.Client, events: list) -> bool:
    payload = {"events": events[:3]}
    r1 = client.post(f"{API_BASE}/events/ingest", json=payload)
    r2 = client.post(f"{API_BASE}/events/ingest", json=payload)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["accepted"] == r1.json()["accepted"]
    return True


def assert_zero_traffic_metrics(client: httpx.Client) -> bool:
    r = client.get(f"{API_BASE}/stores/STORE_EMPTY/metrics")
    assert r.status_code == 200
    data = r.json()
    assert data["unique_visitors"] == 0
    assert data["conversion_rate"] == 0.0
    return True


def assert_ingest_rejects_invalid(client: httpx.Client, events: list = None) -> bool:
    r = client.post(
        f"{API_BASE}/events/ingest",
        json={"events": [{"event_id": "not-a-uuid", "store_id": STORE_ID}]},
    )
    assert r.status_code == 200
    assert r.json()["rejected"] >= 1
    return True


def assert_batch_limit(client: httpx.Client, events: list | None = None) -> bool:
    import uuid

    big = []
    for _ in range(501):
        big.append({
            "event_id": str(uuid.uuid4()),
            "store_id": STORE_ID,
            "camera_id": "CAM_ENTRY_01",
            "visitor_id": "VIS_batch_limit",
            "event_type": "ENTRY",
            "timestamp": "2026-03-03T16:00:00Z",
            "dwell_ms": 0,
            "is_staff": False,
            "confidence": 0.8,
            "metadata": {},
        })
    r = client.post(f"{API_BASE}/events/ingest", json={"events": big})
    assert r.status_code in (400, 422)
    return True


ALL_ASSERTIONS = [
    assert_health_ok,
    assert_metrics_valid,
    assert_funnel_valid,
    assert_heatmap_valid,
    assert_anomalies_valid,
    assert_ingest_accepts_events,
    assert_ingest_idempotent,
    assert_zero_traffic_metrics,
    assert_ingest_rejects_invalid,
    assert_batch_limit,
]
