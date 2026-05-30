"""Event emission matching challenge schema."""

import uuid
from datetime import datetime, timedelta
from typing import Any, Optional


class EventEmitter:
    def __init__(
        self,
        store_id: str,
        camera_id: str,
        clip_start_iso: str = "2026-03-03T14:00:00Z",
        fps: float = 15.0,
    ):
        self.store_id = store_id
        self.camera_id = camera_id
        self.clip_start = datetime.fromisoformat(clip_start_iso.replace("Z", "+00:00"))
        if self.clip_start.tzinfo:
            self.clip_start = self.clip_start.replace(tzinfo=None)
        self.fps = fps
        self._session_seq: dict[str, int] = {}

    def _timestamp(self, frame_idx: int) -> str:
        ts = self.clip_start + timedelta(seconds=frame_idx / self.fps)
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _next_seq(self, visitor_id: str) -> int:
        self._session_seq[visitor_id] = self._session_seq.get(visitor_id, 0) + 1
        return self._session_seq[visitor_id]

    def _base(
        self,
        visitor_id: str,
        event_type: str,
        frame_idx: int,
        confidence: float,
        is_staff: bool = False,
        zone_id: Optional[str] = None,
        dwell_ms: int = 0,
        metadata: Optional[dict] = None,
    ) -> dict[str, Any]:
        meta = {"queue_depth": None, "sku_zone": None, "session_seq": self._next_seq(visitor_id)}
        if metadata:
            meta.update(metadata)
        return {
            "event_id": str(uuid.uuid4()),
            "store_id": self.store_id,
            "camera_id": self.camera_id,
            "visitor_id": visitor_id,
            "event_type": event_type,
            "timestamp": self._timestamp(frame_idx),
            "zone_id": zone_id,
            "dwell_ms": dwell_ms,
            "is_staff": is_staff,
            "confidence": confidence,
            "metadata": meta,
        }

    def entry(self, visitor_id: str, confidence: float, frame_idx: int, is_staff: bool = False):
        return self._base(visitor_id, "ENTRY", frame_idx, confidence, is_staff=is_staff)

    def exit(self, visitor_id: str, confidence: float, frame_idx: int, is_staff: bool = False):
        return self._base(visitor_id, "EXIT", frame_idx, confidence, is_staff=is_staff)

    def reentry(self, visitor_id: str, confidence: float, frame_idx: int):
        return self._base(visitor_id, "REENTRY", frame_idx, confidence)

    def zone_enter(self, visitor_id: str, zone_id: str, sku_zone: str, confidence: float, frame_idx: int):
        return self._base(
            visitor_id, "ZONE_ENTER", frame_idx, confidence,
            zone_id=zone_id, metadata={"sku_zone": sku_zone},
        )

    def zone_exit(self, visitor_id: str, zone_id: str, confidence: float, frame_idx: int):
        return self._base(visitor_id, "ZONE_EXIT", frame_idx, confidence, zone_id=zone_id)

    def zone_dwell(self, visitor_id: str, zone_id: str, dwell_ms: int, sku_zone: str, confidence: float, frame_idx: int):
        return self._base(
            visitor_id, "ZONE_DWELL", frame_idx, confidence,
            zone_id=zone_id, dwell_ms=dwell_ms, metadata={"sku_zone": sku_zone},
        )

    def billing_queue_join(self, visitor_id: str, queue_depth: int, confidence: float, frame_idx: int):
        return self._base(
            visitor_id, "BILLING_QUEUE_JOIN", frame_idx, confidence,
            zone_id="BILLING",
            metadata={"queue_depth": queue_depth, "sku_zone": "BILLING"},
        )

    def billing_queue_abandon(self, visitor_id: str, confidence: float, frame_idx: int):
        return self._base(
            visitor_id, "BILLING_QUEUE_ABANDON", frame_idx, confidence, zone_id="BILLING",
        )


def write_jsonl(events: list[dict], path: str):
    from pathlib import Path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for e in events:
            import json
            f.write(json.dumps(e) + "\n")


def post_events_to_api(events: list[dict], api_url: str, batch_size: int = 100) -> bool:
    import httpx
    if not api_url:
        return False
    try:
        for i in range(0, len(events), batch_size):
            batch = events[i : i + batch_size]
            r = httpx.post(f"{api_url.rstrip('/')}/events/ingest", json={"events": batch}, timeout=60)
            r.raise_for_status()
        return True
    except httpx.HTTPError as e:
        print(f"[WARN] API ingest failed ({e}); events saved to JSONL only.")
        return False
