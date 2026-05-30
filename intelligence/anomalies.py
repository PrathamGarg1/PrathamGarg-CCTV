"""Operational anomaly detection."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from intelligence.db import DailyBaselineRow, EventRow
from intelligence.metrics import _customer_events, compute_metrics
from intelligence.time_utils import get_staleness_reference, is_live_feed

QUEUE_SPIKE_THRESHOLD = 3
CONVERSION_DROP_PCT = 0.20
DEAD_ZONE_MINUTES = 30


def compute_anomalies(session: Session, store_id: str) -> dict[str, Any]:
    anomalies: list[dict[str, Any]] = []
    ref_now = get_staleness_reference(session, store_id)
    live = is_live_feed(session, store_id)

    from intelligence.metrics import _reporting_day_start

    today = _reporting_day_start(session, store_id)
    events = (
        session.query(EventRow)
        .filter(EventRow.store_id == store_id, EventRow.timestamp >= today)
        .all()
    )
    customer_events = _customer_events(events)
    metrics = compute_metrics(session, store_id)

    queue_depth = metrics.get("current_queue_depth", 0)
    if queue_depth >= QUEUE_SPIKE_THRESHOLD:
        severity = "CRITICAL" if queue_depth >= 5 else "WARN"
        anomalies.append({
            "type": "BILLING_QUEUE_SPIKE",
            "severity": severity,
            "message": f"Billing queue depth is {queue_depth}",
            "suggested_action": "Deploy additional cashier or open express lane",
            "value": queue_depth,
        })

    conversion_rate = metrics.get("conversion_rate", 0.0)
    baseline = _get_7day_avg_conversion(session, store_id)
    if baseline > 0 and conversion_rate < baseline * (1 - CONVERSION_DROP_PCT):
        drop_pct = round((1 - conversion_rate / baseline) * 100, 1)
        anomalies.append({
            "type": "CONVERSION_DROP",
            "severity": "WARN" if drop_pct < 40 else "CRITICAL",
            "message": (
                f"Conversion rate {conversion_rate:.2%} is {drop_pct}% below "
                f"7-day average {baseline:.2%}"
            ),
            "suggested_action": "Review staffing levels and in-store promotions",
            "current_rate": conversion_rate,
            "baseline_rate": baseline,
        })

    last_zone_event = max(
        (e.timestamp for e in customer_events if e.event_type in ("ZONE_ENTER", "ZONE_DWELL")),
        default=None,
    )

    if last_zone_event:
        minutes_since = (ref_now - last_zone_event).total_seconds() / 60
        if minutes_since >= DEAD_ZONE_MINUTES:
            severity = "INFO" if minutes_since < 60 else "WARN"
            if live:
                severity = "WARN" if minutes_since < 60 else "CRITICAL"
            anomalies.append({
                "type": "DEAD_ZONE",
                "severity": severity,
                "message": f"No customer zone activity for {int(minutes_since)} minutes",
                "suggested_action": "Verify camera feed and zone polygon configuration",
                "minutes_inactive": int(minutes_since),
            })
    elif len(customer_events) == 0:
        anomalies.append({
            "type": "DEAD_ZONE",
            "severity": "INFO",
            "message": "No customer events recorded for reporting day",
            "suggested_action": "Run detection pipeline or verify event ingest",
            "minutes_inactive": None,
        })

    _update_baseline(session, store_id, conversion_rate, metrics.get("unique_visitors", 0))

    return {
        "store_id": store_id,
        "checked_at": ref_now.isoformat() + "Z",
        "feed_mode": "live" if live else "batch",
        "anomalies": anomalies,
        "anomaly_count": len(anomalies),
    }


def _get_7day_avg_conversion(session: Session, store_id: str) -> float:
    cutoff = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
    rows = (
        session.query(DailyBaselineRow)
        .filter(
            DailyBaselineRow.store_id == store_id,
            DailyBaselineRow.date >= cutoff,
        )
        .all()
    )
    if not rows:
        return 0.15
    rates = [r.conversion_rate for r in rows if r.conversion_rate > 0]
    return sum(rates) / len(rates) if rates else 0.15


def _update_baseline(session: Session, store_id: str, rate: float, visitors: int):
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    row = (
        session.query(DailyBaselineRow)
        .filter_by(store_id=store_id, date=today_str)
        .first()
    )
    if row:
        row.conversion_rate = rate
        row.unique_visitors = visitors
    else:
        session.add(
            DailyBaselineRow(
                store_id=store_id,
                date=today_str,
                conversion_rate=rate,
                unique_visitors=visitors,
            )
        )
