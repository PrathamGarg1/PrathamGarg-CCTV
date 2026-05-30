"""Seed database from fixtures/sample_events.jsonl."""

import json
import sys
from pathlib import Path

from intelligence.db import init_db, get_db_session
from intelligence.ingestion import ingest_events_with_session


def main():
    init_db()
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "/data/sample_events.jsonl")
    if not path.exists():
        path = Path("fixtures/sample_events.jsonl")
    events = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    with get_db_session() as session:
        result = ingest_events_with_session(session, events)
    print(f"Seeded {result.accepted} events, rejected {result.rejected}")


if __name__ == "__main__":
    main()
