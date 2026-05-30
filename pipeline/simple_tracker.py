"""Lightweight IoU tracker fallback when DeepSORT is unavailable."""

from __future__ import annotations


class SimpleTrack:
    def __init__(self, track_id: int, bbox):
        self.track_id = track_id
        self.bbox = bbox


class SimpleIOUTracker:
    def __init__(self, max_age: int = 30, iou_threshold: float = 0.3):
        self.max_age = max_age
        self.iou_threshold = iou_threshold
        self.tracks: list[dict] = []
        self._next_id = 1

    @staticmethod
    def _iou(a, b) -> float:
        x1 = max(a[0], b[0])
        y1 = max(a[1], b[1])
        x2 = min(a[2], b[2])
        y2 = min(a[3], b[3])
        inter = max(0, x2 - x1) * max(0, y2 - y1)
        if inter <= 0:
            return 0.0
        area_a = (a[2] - a[0]) * (a[3] - a[1])
        area_b = (b[2] - b[0]) * (b[3] - b[1])
        return inter / (area_a + area_b - inter + 1e-6)

    def update(self, detections: list[list[float]]) -> list[SimpleTrack]:
        matched = set()
        out = []
        for det in detections:
            bbox = det[:4]
            best_iou, best_idx = 0.0, -1
            for i, tr in enumerate(self.tracks):
                if i in matched:
                    continue
                iou = self._iou(bbox, tr["bbox"])
                if iou > best_iou:
                    best_iou, best_idx = iou, i
            if best_iou >= self.iou_threshold and best_idx >= 0:
                tr = self.tracks[best_idx]
                tr["bbox"] = bbox
                tr["age"] = 0
                matched.add(best_idx)
                out.append(SimpleTrack(tr["id"], bbox))
            else:
                tid = self._next_id
                self._next_id += 1
                self.tracks.append({"id": tid, "bbox": bbox, "age": 0})
                out.append(SimpleTrack(tid, bbox))

        for i, tr in enumerate(self.tracks):
            if i not in matched:
                tr["age"] += 1
        self.tracks = [t for t in self.tracks if t["age"] <= self.max_age]
        return out
