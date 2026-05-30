"""Conversion funnel with session deduplication."""

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from intelligence.db import EventRow, POSTransactionRow
from intelligence.metrics import _compute_converted_visitors, _customer_events

BILLING_EVENT_TYPES = {"BILLING_QUEUE_JOIN"}
BILLING_ZONES = {"BILLING", "BILLING_COUNTER", "CHECKOUT"}


def compute_funnel(session: Session, store_id: str) -> dict[str, Any]:
    from intelligence.metrics import _reporting_day_start

    today = _reporting_day_start(session, store_id)
    events = (
        session.query(EventRow)
        .filter(EventRow.store_id == store_id, EventRow.timestamp >= today)
        .all()
    )
    customer_events = _customer_events(events)
    pos_txns = (
        session.query(POSTransactionRow)
        .filter(POSTransactionRow.store_id == store_id, POSTransactionRow.timestamp >= today)
        .all()
    )

    sessions = _build_sessions(customer_events)
    entry_count = len(sessions)
    zone_visit_count = sum(1 for s in sessions.values() if s["zone_visit"])
    billing_count = sum(1 for s in sessions.values() if s["billing_queue"])
    purchase_count = len(_compute_converted_visitors(customer_events, pos_txns))

    stages = [
        {"stage": "entry", "label": "Entry", "count": entry_count},
        {"stage": "zone_visit", "label": "Zone Visit", "count": zone_visit_count},
        {"stage": "billing_queue", "label": "Billing Queue", "count": billing_count},
        {"stage": "purchase", "label": "Purchase", "count": purchase_count},
    ]

    for i in range(1, len(stages)):
        prev = stages[i - 1]["count"]
        curr = stages[i]["count"]
        stages[i]["drop_off_pct"] = (
            round((1 - curr / prev) * 100, 2) if prev > 0 else 0.0
        )

    reentry_count = sum(
        1 for e in customer_events if e.event_type == "REENTRY"
    )

    return {
        "store_id": store_id,
        "date": today.strftime("%Y-%m-%d"),
        "stages": stages,
        "reentry_events": reentry_count,
        "note": "Re-entry events do not increment unique visitor counts",
    }


def _build_sessions(events: list[EventRow]) -> dict[str, dict]:
    """One session per visitor_id (re-entries update same session, no double count)."""
    sessions: dict[str, dict] = {}

    for e in sorted(events, key=lambda x: x.timestamp):
        vid = e.visitor_id
        if vid not in sessions:
            sessions[vid] = {
                "entry": False,
                "zone_visit": False,
                "billing_queue": False,
                "purchase": False,
            }

        if e.event_type == "ENTRY":
            sessions[vid]["entry"] = True
        elif e.event_type == "REENTRY":
            pass
        elif e.event_type in ("ZONE_ENTER", "ZONE_DWELL"):
            if e.zone_id:
                sessions[vid]["zone_visit"] = True
        elif e.event_type == "BILLING_QUEUE_JOIN":
            sessions[vid]["billing_queue"] = True
        elif e.zone_id and e.zone_id.upper() in BILLING_ZONES:
            if e.event_type in ("ZONE_ENTER", "ZONE_DWELL"):
                sessions[vid]["billing_queue"] = True

    return {k: v for k, v in sessions.items() if v["entry"]}
