"""Time helpers for batch (historical clips) vs live ingest."""

from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from intelligence.db import EventRow

LIVE_WINDOW_HOURS = 24


def get_store_latest_event(session: Session, store_id: str) -> datetime | None:
    return (
        session.query(func.max(EventRow.timestamp))
        .filter(EventRow.store_id == store_id)
        .scalar()
    )


def is_live_feed(session: Session, store_id: str) -> bool:
    """True if store has events within the last 24h of wall-clock time."""
    latest = get_store_latest_event(session, store_id)
    if not latest:
        return False
    return (datetime.utcnow() - latest) < timedelta(hours=LIVE_WINDOW_HOURS)


def get_staleness_reference(session: Session, store_id: str) -> datetime:
    """
    For live feeds: wall-clock now.
    For batch/historical replay: end of ingested timeline (max event ts).
    """
    latest = get_store_latest_event(session, store_id)
    if not latest:
        return datetime.utcnow()
    if is_live_feed(session, store_id):
        return datetime.utcnow()
    return latest
