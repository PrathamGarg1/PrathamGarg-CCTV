"""Real-time store metrics computation."""

import json
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from intelligence.db import EventRow, POSTransactionRow, load_store_layout

BILLING_ZONES = {"BILLING", "BILLING_COUNTER", "CHECKOUT"}
CONVERSION_WINDOW_MINUTES = 5


def _parse_metadata(row: EventRow) -> dict:
    try:
        return json.loads(row.metadata_json or "{}")
    except json.JSONDecodeError:
        return {}


def _customer_events(events: list[EventRow]) -> list[EventRow]:
    return [e for e in events if not e.is_staff]


def _reporting_day_start(session, store_id: str) -> datetime:
    """Use latest event date in store as reporting day (supports batch/historical clips)."""
    from sqlalchemy import func
    from intelligence.db import EventRow

    latest = (
        session.query(func.max(EventRow.timestamp))
        .filter(EventRow.store_id == store_id)
        .scalar()
    )
    if latest:
        return datetime(latest.year, latest.month, latest.day)
    now = datetime.utcnow()
    return datetime(now.year, now.month, now.day)


def compute_metrics(session: Session, store_id: str) -> dict[str, Any]:
    today = _reporting_day_start(session, store_id)
    events = (
        session.query(EventRow)
        .filter(EventRow.store_id == store_id, EventRow.timestamp >= today)
        .all()
    )
    customer_events = _customer_events(events)

    entry_visitors = {
        e.visitor_id
        for e in customer_events
        if e.event_type == "ENTRY"
    }
    unique_visitors = len(entry_visitors)

    pos_txns = (
        session.query(POSTransactionRow)
        .filter(POSTransactionRow.store_id == store_id, POSTransactionRow.timestamp >= today)
        .all()
    )

    converted_visitors = _compute_converted_visitors(customer_events, pos_txns)
    conversion_rate = (
        round(len(converted_visitors) / unique_visitors, 4) if unique_visitors > 0 else 0.0
    )

    zone_dwell = _avg_dwell_per_zone(customer_events)
    queue_depth = _current_queue_depth(customer_events)
    abandonment_rate = _abandonment_rate(customer_events)

    return {
        "store_id": store_id,
        "date": today.strftime("%Y-%m-%d"),
        "unique_visitors": unique_visitors,
        "conversion_rate": conversion_rate,
        "converted_visitors": len(converted_visitors),
        "avg_dwell_per_zone_ms": zone_dwell,
        "current_queue_depth": queue_depth,
        "abandonment_rate": round(abandonment_rate, 4),
        "total_pos_transactions": len(pos_txns),
        "total_events_today": len(customer_events),
    }


def _compute_converted_visitors(
    events: list[EventRow], pos_txns: list[POSTransactionRow]
) -> set[str]:
    billing_visits: dict[str, list[datetime]] = defaultdict(list)
    for e in events:
        zone = (e.zone_id or "").upper()
        meta = _parse_metadata(e)
        sku = (meta.get("sku_zone") or "").upper()
        if zone in BILLING_ZONES or "BILL" in zone or sku in BILLING_ZONES:
            billing_visits[e.visitor_id].append(e.timestamp)
        if e.event_type in ("BILLING_QUEUE_JOIN", "ZONE_ENTER") and (
            zone in BILLING_ZONES or "BILL" in zone
        ):
            billing_visits[e.visitor_id].append(e.timestamp)

    converted: set[str] = set()
    window = timedelta(minutes=CONVERSION_WINDOW_MINUTES)
    for txn in pos_txns:
        for visitor_id, timestamps in billing_visits.items():
            for ts in timestamps:
                if ts <= txn.timestamp <= ts + window:
                    converted.add(visitor_id)
                    break
    return converted


def _avg_dwell_per_zone(events: list[EventRow]) -> dict[str, float]:
    dwell_sums: dict[str, list[int]] = defaultdict(list)
    for e in events:
        if e.event_type == "ZONE_DWELL" and e.zone_id:
            dwell_sums[e.zone_id].append(e.dwell_ms)
    return {
        zone: round(sum(vals) / len(vals), 2) if vals else 0.0
        for zone, vals in dwell_sums.items()
    }


def _current_queue_depth(events: list[EventRow]) -> int:
    depth = 0
    for e in sorted(events, key=lambda x: x.timestamp):
        if e.event_type == "BILLING_QUEUE_JOIN":
            meta = _parse_metadata(e)
            depth = meta.get("queue_depth") or depth + 1
        elif e.event_type == "BILLING_QUEUE_ABANDON":
            depth = max(0, depth - 1)
        elif e.event_type == "EXIT" and e.zone_id in BILLING_ZONES:
            depth = max(0, depth - 1)
    return depth


def _abandonment_rate(events: list[EventRow]) -> float:
    joins = sum(1 for e in events if e.event_type == "BILLING_QUEUE_JOIN")
    abandons = sum(1 for e in events if e.event_type == "BILLING_QUEUE_ABANDON")
    if joins == 0:
        return 0.0
    return abandons / joins


def compute_heatmap(session: Session, store_id: str) -> dict[str, Any]:
    today = _reporting_day_start(session, store_id)
    events = (
        session.query(EventRow)
        .filter(EventRow.store_id == store_id, EventRow.timestamp >= today)
        .all()
    )
    customer_events = _customer_events(events)

    sessions = {e.visitor_id for e in customer_events if e.event_type == "ENTRY"}
    session_count = len(sessions)
    data_confidence = "high" if session_count >= 20 else "low"

    zone_visits: dict[str, int] = defaultdict(int)
    zone_dwells: dict[str, list[int]] = defaultdict(list)

    for e in customer_events:
        if e.event_type in ("ZONE_ENTER", "ZONE_DWELL") and e.zone_id:
            zone_visits[e.zone_id] += 1
        if e.event_type == "ZONE_DWELL" and e.zone_id:
            zone_dwells[e.zone_id].append(e.dwell_ms)

    max_visits = max(zone_visits.values()) if zone_visits else 1
    max_dwell = max((sum(v) / len(v) for v in zone_dwells.values()), default=1) or 1

    zones = []
    layout = load_store_layout()
    store_zones = _get_store_zones(layout, store_id)

    all_zone_ids = set(zone_visits.keys()) | set(store_zones)
    for zone_id in sorted(all_zone_ids):
        visits = zone_visits.get(zone_id, 0)
        avg_dwell = (
            sum(zone_dwells[zone_id]) / len(zone_dwells[zone_id])
            if zone_dwells.get(zone_id)
            else 0
        )
        visit_norm = round((visits / max_visits) * 100, 2) if max_visits else 0
        dwell_norm = round((avg_dwell / max_dwell) * 100, 2) if max_dwell else 0
        zones.append({
            "zone_id": zone_id,
            "visit_frequency_normalized": visit_norm,
            "avg_dwell_normalized": dwell_norm,
            "raw_visits": visits,
            "avg_dwell_ms": round(avg_dwell, 2),
        })

    return {
        "store_id": store_id,
        "data_confidence": data_confidence,
        "session_count": session_count,
        "zones": zones,
    }


def _get_store_zones(layout: dict, store_id: str) -> list[str]:
    for store in layout.get("stores", []):
        if store.get("store_id") == store_id:
            return [z.get("zone_id", z.get("name", "")) for z in store.get("zones", [])]
    return []
