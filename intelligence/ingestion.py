"""Event ingestion with idempotency and partial success."""

from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from intelligence.db import EventRow, event_row_from_model, get_db_session
from intelligence.models import IngestResponse, StoreEvent


MAX_BATCH_SIZE = 500


def ingest_events(events: list[dict[str, Any]]) -> IngestResponse:
    if len(events) > MAX_BATCH_SIZE:
        raise ValueError(f"Batch size {len(events)} exceeds maximum {MAX_BATCH_SIZE}")
    with get_db_session() as session:
        return ingest_events_with_session(session, events)


def ingest_events_with_session(session: Session, events: list[dict[str, Any]]) -> IngestResponse:
    """Ingest using an existing session (for tests)."""
    from intelligence.db import EventRow, event_row_from_model

    accepted = 0
    rejected = 0
    errors: list[dict[str, Any]] = []

    for idx, raw in enumerate(events):
        try:
            event = StoreEvent.model_validate(raw)
        except ValidationError as e:
            rejected += 1
            errors.append({
                "index": idx,
                "event_id": raw.get("event_id"),
                "message": str(e.errors()[0]["msg"]) if e.errors() else str(e),
            })
            continue

        if session.query(EventRow).filter_by(event_id=event.event_id).first():
            accepted += 1
            continue

        session.add(event_row_from_model(event))
        accepted += 1

    return IngestResponse(accepted=accepted, rejected=rejected, errors=errors)
