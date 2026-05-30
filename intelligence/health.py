"""Health check endpoint."""

import os
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from intelligence.db import EventRow, load_store_layout
from intelligence.time_utils import get_staleness_reference, is_live_feed

STALE_FEED_MINUTES = int(os.getenv("STALE_FEED_MINUTES", "10"))


def compute_health(session: Session) -> dict[str, Any]:
    now = datetime.utcnow()
    warnings: list[dict[str, Any]] = []
    stores_status: list[dict[str, Any]] = []

    layout = load_store_layout()
    store_ids = [s.get("store_id") for s in layout.get("stores", [])]

    if not store_ids:
        store_ids = [row[0] for row in session.query(EventRow.store_id).distinct().all()]

    for store_id in store_ids:
        if not store_id:
            continue
        last_ts = (
            session.query(func.max(EventRow.timestamp))
            .filter(EventRow.store_id == store_id)
            .scalar()
        )
        live = is_live_feed(session, store_id)
        feed_mode = "live" if live else "batch"

        status = "healthy"
        if last_ts is None:
            status = "no_data"
            warnings.append({
                "type": "STALE_FEED",
                "store_id": store_id,
                "message": f"No events ingested for store {store_id}",
            })
        elif live:
            ref = get_staleness_reference(session, store_id)
            stale_threshold = ref - timedelta(minutes=STALE_FEED_MINUTES)
            if last_ts < stale_threshold:
                status = "stale"
                lag_min = int((ref - last_ts).total_seconds() / 60)
                warnings.append({
                    "type": "STALE_FEED",
                    "store_id": store_id,
                    "message": f"Last event {lag_min} min ago (live feed)",
                    "last_event_at": last_ts.isoformat() + "Z",
                })

        stores_status.append({
            "store_id": store_id,
            "status": status,
            "feed_mode": feed_mode,
            "last_event_at": last_ts.isoformat() + "Z" if last_ts else None,
        })

    overall = "healthy"
    stale_warnings = [w for w in warnings if w["type"] == "STALE_FEED"]
    if stale_warnings:
        if len(stale_warnings) >= len(store_ids) and all(
            s["status"] in ("stale", "no_data") for s in stores_status
        ):
            overall = "unhealthy"
        else:
            overall = "degraded"

    return {
        "status": overall,
        "timestamp": now.isoformat() + "Z",
        "stores": stores_status,
        "warnings": warnings,
    }
