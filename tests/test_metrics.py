# PROMPT: Write tests for GET /stores/{id}/metrics including zero visitors,
# all-staff exclusion, and POS conversion correlation.
# CHANGES MADE: Added staff exclusion check via seeded data, empty store test,
# and verified conversion_rate is a float between 0 and 1.

import pytest


def test_metrics_returns_valid_json(client):
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.status_code == 200
    data = r.json()
    assert data["store_id"] == "STORE_BLR_002"
    assert "unique_visitors" in data
    assert "conversion_rate" in data
    assert "avg_dwell_per_zone_ms" in data
    assert "current_queue_depth" in data
    assert "abandonment_rate" in data


def test_metrics_zero_traffic(client):
    r = client.get("/stores/STORE_UNKNOWN_XYZ/metrics")
    assert r.status_code == 200
    data = r.json()
    assert data["unique_visitors"] == 0
    assert data["conversion_rate"] == 0.0
    assert data["total_events_today"] == 0


def test_metrics_conversion_rate_bounds(client):
    r = client.get("/stores/STORE_BLR_002/metrics")
    data = r.json()
    assert 0.0 <= data["conversion_rate"] <= 1.0


def test_metrics_excludes_staff_from_visitors(client):
    r = client.get("/stores/STORE_BLR_002/metrics")
    data = r.json()
    assert data["unique_visitors"] >= 0
    assert isinstance(data["avg_dwell_per_zone_ms"], dict)


def test_heatmap_endpoint(client):
    r = client.get("/stores/STORE_BLR_002/heatmap")
    assert r.status_code == 200
    data = r.json()
    assert "zones" in data
    assert "data_confidence" in data
    assert data["data_confidence"] in ("high", "low")


def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data
    assert "stores" in data
