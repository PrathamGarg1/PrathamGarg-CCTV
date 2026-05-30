# PROMPT: Write unit tests for pipeline schema validation and zone line-crossing logic.
# CHANGES MADE: Added StoreEvent validation tests and zones.py line-crossing tests
# with synthetic coordinates.

import uuid

import pytest

from intelligence.models import EventType, StoreEvent
from pipeline.zones import LineCrossingDetector, point_in_polygon


def test_store_event_all_types():
    for et in EventType:
        e = StoreEvent.model_validate({
            "event_id": str(uuid.uuid4()),
            "store_id": "STORE_BLR_002",
            "camera_id": "CAM_ENTRY_01",
            "visitor_id": "VIS_001",
            "event_type": et.value,
            "timestamp": "2026-03-03T14:00:00Z",
            "dwell_ms": 0,
            "is_staff": False,
            "confidence": 0.75,
            "metadata": {},
        })
        assert e.event_type == et


def test_point_in_polygon():
    poly = [(0, 0), (100, 0), (100, 100), (0, 100)]
    assert point_in_polygon((50, 50), poly)
    assert not point_in_polygon((150, 50), poly)


def test_line_crossing_inbound():
    line = ((100, 400), (500, 400))
    det = LineCrossingDetector(line, direction_in="down")
    assert det.check_crossing((300, 390), (300, 410)) == "inbound"
    assert det.check_crossing((300, 410), (300, 390)) == "outbound"


def test_line_crossing_no_cross():
    line = ((100, 400), (500, 400))
    det = LineCrossingDetector(line, direction_in="down")
    assert det.check_crossing((300, 350), (300, 370)) is None


def test_emit_event_dict():
    from pipeline.emit import EventEmitter
    emitter = EventEmitter("STORE_BLR_002", "CAM_ENTRY_01", clip_start_iso="2026-03-03T14:00:00Z")
    ev = emitter.entry("VIS_abc", confidence=0.9, frame_idx=100)
    assert ev["event_type"] == "ENTRY"
    assert ev["visitor_id"] == "VIS_abc"
    StoreEvent.model_validate(ev)
