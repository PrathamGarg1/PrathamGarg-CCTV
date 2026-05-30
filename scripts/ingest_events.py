#!/usr/bin/env python3
"""Ingest events JSONL into Store Intelligence API."""

import json
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
API_URL = os.getenv("API_URL", "http://localhost:8080")
EVENTS_FILE = Path(os.getenv("EVENTS_FILE", ROOT / "data" / "out" / "STORE_BLR_002_events.jsonl"))


def main():
    if not EVENTS_FILE.exists():
        print(f"Missing {EVENTS_FILE}")
        sys.exit(1)

    events = []
    with open(EVENTS_FILE) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))

    print(f"Ingesting {len(events)} events to {API_URL}")
    for i in range(0, len(events), 100):
        batch = events[i : i + 100]
        r = httpx.post(
            f"{API_URL.rstrip('/')}/events/ingest",
            json={"events": batch},
            timeout=120,
        )
        r.raise_for_status()
        data = r.json()
        print(f"  batch {i // 100 + 1}: accepted={data['accepted']} rejected={data['rejected']}")

    r = httpx.get(f"{API_URL}/stores/STORE_BLR_002/metrics", timeout=30)
    print("Metrics:", json.dumps(r.json(), indent=2))


if __name__ == "__main__":
    main()
