# PROMPT: Test health endpoint returns healthy for batch/historical fixture data
# (not false STALE_FEED on March 2026 clips).
# CHANGES MADE: Assert feed_mode=batch and overall status healthy when seeded fixtures loaded.

def test_health_healthy_for_batch_fixtures(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] in ("healthy", "degraded")
    stores = {s["store_id"]: s for s in data["stores"]}
    assert "STORE_BLR_002" in stores
    assert stores["STORE_BLR_002"]["feed_mode"] == "batch"
    assert stores["STORE_BLR_002"]["status"] == "healthy"
    stale = [w for w in data["warnings"] if w["type"] == "STALE_FEED"]
    assert len(stale) == 0
