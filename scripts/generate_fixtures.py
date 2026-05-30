#!/usr/bin/env python3
"""Generate fixtures/sample_events.jsonl with 200 schema-compliant events."""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

STORE = "STORE_BLR_002"
BASE = datetime(2026, 3, 3, 14, 0, 0)
VISITORS = [f"VIS_{i:04x}" for i in range(1, 26)]
ZONES = ["SKINCARE", "MOISTURISER", "FRAGRANCE", "BILLING"]
CAMERAS = ["CAM_ENTRY_01", "CAM_FLOOR_01", "CAM_BILLING_01"]


def emit(events, **kwargs):
    defaults = {
        "event_id": str(uuid.uuid4()),
        "store_id": STORE,
        "camera_id": CAMERAS[0],
        "visitor_id": VISITORS[0],
        "event_type": "ENTRY",
        "timestamp": (BASE).isoformat() + "Z",
        "zone_id": None,
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.85,
        "metadata": {"queue_depth": None, "sku_zone": None, "session_seq": 1},
    }
    defaults.update(kwargs)
    if defaults.get("metadata") and isinstance(defaults["metadata"], dict):
        m = {"queue_depth": None, "sku_zone": None, "session_seq": 1}
        m.update(defaults["metadata"])
        defaults["metadata"] = m
    events.append(defaults)


def main():
    events = []
    seq = 0
    for vi, vid in enumerate(VISITORS[:20]):
        t = BASE + timedelta(minutes=vi * 2)
        seq += 1
        emit(events, visitor_id=vid, event_type="ENTRY", camera_id=CAMERAS[0],
             timestamp=(t).isoformat() + "Z", session_seq=seq, confidence=0.92)
        seq += 1
        emit(events, visitor_id=vid, event_type="ZONE_ENTER", zone_id=ZONES[vi % 3],
             camera_id=CAMERAS[1], timestamp=(t + timedelta(seconds=30)).isoformat() + "Z",
             metadata={"session_seq": seq, "sku_zone": ZONES[vi % 3]})
        seq += 1
        emit(events, visitor_id=vid, event_type="ZONE_DWELL", zone_id=ZONES[vi % 3],
             dwell_ms=35000, camera_id=CAMERAS[1],
             timestamp=(t + timedelta(seconds=60)).isoformat() + "Z",
             metadata={"session_seq": seq, "sku_zone": ZONES[vi % 3]})
        if vi % 3 == 0:
            seq += 1
            emit(events, visitor_id=vid, event_type="BILLING_QUEUE_JOIN", zone_id="BILLING",
                 camera_id=CAMERAS[2], timestamp=(t + timedelta(minutes=5)).isoformat() + "Z",
                 metadata={"queue_depth": 2 + vi % 3, "session_seq": seq, "sku_zone": "BILLING"})
        if vi % 5 == 0:
            seq += 1
            emit(events, visitor_id=vid, event_type="BILLING_QUEUE_ABANDON", zone_id="BILLING",
                 camera_id=CAMERAS[2], timestamp=(t + timedelta(minutes=7)).isoformat() + "Z",
                 metadata={"session_seq": seq})
        seq += 1
        emit(events, visitor_id=vid, event_type="EXIT", camera_id=CAMERAS[0],
             timestamp=(t + timedelta(minutes=15)).isoformat() + "Z", metadata={"session_seq": seq})

    for i in range(3):
        vid = VISITORS[20 + i]
        t = BASE + timedelta(minutes=40 + i)
        emit(events, visitor_id=vid, event_type="ENTRY", timestamp=t.isoformat() + "Z")
        emit(events, visitor_id=vid, event_type="EXIT", timestamp=(t + timedelta(minutes=2)).isoformat() + "Z")
        emit(events, visitor_id=vid, event_type="REENTRY", timestamp=(t + timedelta(minutes=5)).isoformat() + "Z")

    for i in range(5):
        vid = f"VIS_staff_{i}"
        t = BASE + timedelta(minutes=i)
        emit(events, visitor_id=vid, event_type="ENTRY", is_staff=True, confidence=0.88,
             timestamp=t.isoformat() + "Z")
        emit(events, visitor_id=vid, event_type="ZONE_ENTER", zone_id="SKINCARE", is_staff=True,
             camera_id=CAMERAS[1], timestamp=(t + timedelta(seconds=20)).isoformat() + "Z")

    while len(events) < 200:
        vid = VISITORS[len(events) % len(VISITORS)]
        t = BASE + timedelta(seconds=len(events) * 15)
        emit(events, visitor_id=vid, event_type="ZONE_DWELL", zone_id=ZONES[len(events) % 4],
             dwell_ms=30000, camera_id=CAMERAS[1], timestamp=t.isoformat() + "Z",
             metadata={"session_seq": len(events), "sku_zone": ZONES[len(events) % 4]})

    out = Path(__file__).parent.parent / "fixtures" / "sample_events.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        for e in events[:200]:
            f.write(json.dumps(e) + "\n")
    print(f"Wrote {min(len(events), 200)} events to {out}")


if __name__ == "__main__":
    main()
