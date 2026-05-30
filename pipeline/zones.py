"""Zone mapping, line crossing, and polygon utilities."""

import json
from pathlib import Path
from typing import Optional


def point_in_polygon(point: tuple, polygon: list) -> bool:
    x, y = point
    n = len(polygon)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i][0], polygon[i][1]
        xj, yj = polygon[j][0], polygon[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside


class LineCrossingDetector:
    def __init__(self, line: tuple, direction_in: str = "down"):
        self.p1 = line[0]
        self.p2 = line[1]
        self.direction_in = direction_in

    def check_crossing(
        self, prev: tuple[float, float], curr: tuple[float, float]
    ) -> Optional[str]:
        y_line = (self.p1[1] + self.p2[1]) / 2
        prev_y, curr_y = prev[1], curr[1]
        if prev_y < y_line <= curr_y:
            return "inbound" if self.direction_in == "down" else "outbound"
        if prev_y > y_line >= curr_y:
            return "outbound" if self.direction_in == "down" else "inbound"
        return None


def load_layout(dataset_path: str) -> dict:
    path = Path(dataset_path) / "store_layout.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_store_config(layout: dict, store_id: str) -> Optional[dict]:
    for store in layout.get("stores", []):
        if store.get("store_id") == store_id:
            return store
    return None


def get_zones_for_camera(store: dict, camera_id: str) -> list[dict]:
    zones = []
    for zone in store.get("zones", []):
        if camera_id in zone.get("cameras", []):
            zones.append(zone)
    return zones


def get_entry_detector(store: dict, camera_id: str) -> Optional[LineCrossingDetector]:
    for cam in store.get("cameras", []):
        if cam.get("camera_id") == camera_id and cam.get("type") == "entry":
            line = cam.get("entry_line")
            if line and len(line) >= 2:
                return LineCrossingDetector(
                    (tuple(line[0]), tuple(line[1])),
                    direction_in=cam.get("direction_in", "down"),
                )
    return None
