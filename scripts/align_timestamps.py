#!/usr/bin/env python3
"""Shift CCTV event timestamps to align with POS transaction window."""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "out" / "STORE_BLR_002_events.jsonl"
# Clips processed from 14:00; POS starts at 14:38
OFFSET = timedelta(minutes=38)


def main():
    events = []
    with open(EVENTS) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))

    for e in events:
        ts = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).replace(tzinfo=None)
        e["timestamp"] = (ts + OFFSET).strftime("%Y-%m-%dT%H:%M:%SZ")
        e["event_id"] = str(uuid.uuid4())

    with open(EVENTS, "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

    print(f"Aligned {len(events)} events (+{OFFSET}) -> {EVENTS}")


if __name__ == "__main__":
    main()
