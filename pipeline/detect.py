"""
Main detection pipeline: YOLOv8 person detection + DeepSORT + event emission.
"""

import argparse
import json
import os
import sys
import uuid
from collections import defaultdict
from pathlib import Path

from pipeline.emit import EventEmitter, post_events_to_api, write_jsonl
from pipeline.zones import (
    get_entry_detector,
    get_store_config,
    get_zones_for_camera,
    load_layout,
    point_in_polygon,
)

_BACKEND = os.path.join(os.path.dirname(__file__), "..", "app", "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

DWELL_INTERVAL_MS = 30000
VISITOR_REGISTRY: dict[str, dict] = {}


def _new_visitor_id() -> str:
    return f"VIS_{uuid.uuid4().hex[:6]}"


def _match_visitor(store_id: str, feature, threshold: float = 0.4) -> str | None:
    import numpy as np
    registry = VISITOR_REGISTRY.setdefault(store_id, {})
    for vid, data in registry.items():
        if data.get("feature") is not None:
            dist = np.linalg.norm(feature - data["feature"])
            if dist < threshold:
                return vid
    return None


class TrackState:
    def __init__(self, track_id: int, visitor_id: str, is_staff: bool):
        self.track_id = track_id
        self.visitor_id = visitor_id
        self.is_staff = is_staff
        self.prev_anchor: tuple | None = None
        self.active_zones: set = set()
        self.zone_enter_frame: dict = {}
        self.last_dwell_emit: dict = {}
        self.in_billing = False
        self.session_active = False
        self.exited = False
        self.has_ever_entered = False


# Visitors who completed EXIT — eligible for REENTRY (not a new ENTRY)
_EXITED_VISITORS: dict[str, set[str]] = defaultdict(set)


def process_clip(
    clip_path: str,
    store_id: str,
    camera_id: str,
    store_config: dict,
    model_path: str | None = None,
    subsample: int = 1,
    api_url: str | None = None,
) -> list[dict]:
    import cv2
    import numpy as np
    from ultralytics import YOLO
    from pipeline.staff import is_staff_uniform

    use_deep_sort = False
    deep_tracker = None
    try:
        from pipeline.tracker import DeepSortTracker
        deep_tracker = DeepSortTracker(max_age=60)
        use_deep_sort = True
    except Exception as exc:
        print(f"[WARN] DeepSORT unavailable ({exc}), using SimpleIOUTracker")

    from pipeline.simple_tracker import SimpleIOUTracker
    simple_tracker = SimpleIOUTracker(max_age=60)

    cap = cv2.VideoCapture(clip_path)
    if not cap.isOpened():
        return []

    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    clip_start = store_config.get("clip_start", "2026-03-03T14:00:00Z")
    for cam in store_config.get("cameras", []):
        if cam.get("camera_id") == camera_id:
            clip_start = cam.get("clip_start", clip_start)
            break
    emitter = EventEmitter(store_id, camera_id, clip_start_iso=clip_start, fps=fps)
    entry_det = get_entry_detector(store_config, camera_id)
    zones = get_zones_for_camera(store_config, camera_id)
    zone_polys = [(z["zone_id"], z.get("polygon", []), z.get("sku_zone", z["zone_id"])) for z in zones]

    model = YOLO(model_path or "yolov8m.pt")
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)
    track_states: dict[int, TrackState] = {}
    events: list[dict] = []
    frame_idx = 0
    processed = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if frame_idx % subsample != 0:
            frame_idx += 1
            continue

        results = model(frame, classes=[0], verbose=False)[0]
        detections = []
        det_conf_map: dict[int, float] = {}
        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < 0.1:
                continue
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            detections.append([x1, y1, x2, y2, conf])

        if use_deep_sort and deep_tracker and detections:
            deep_tracker.update(frame, detections)
            tracks = deep_tracker.tracks or []
        elif detections:
            tracks = simple_tracker.update(detections)
        else:
            tracks = []

        billing_poly = None
        for zone_id, poly, _ in zone_polys:
            if zone_id == "BILLING" and len(poly) >= 3:
                billing_poly = [tuple(p) for p in poly]
                break
        billing_count = 0
        if billing_poly:
            billing_count = sum(
                1
                for t in tracks
                if point_in_polygon(((t.bbox[0] + t.bbox[2]) / 2, t.bbox[3]), billing_poly)
            )

        exited_pool = _EXITED_VISITORS.setdefault(store_id, set())

        for track in tracks:
            bbox = track.bbox
            anchor = ((bbox[0] + bbox[2]) / 2, bbox[3])
            tid = track.track_id

            if tid not in track_states:
                staff = is_staff_uniform(frame, bbox)
                visitor_id = _new_visitor_id()
                track_states[tid] = TrackState(tid, visitor_id, staff)
                state_new = track_states[tid]
                if entry_det and not staff:
                    y_line = (entry_det.p1[1] + entry_det.p2[1]) / 2
                    if anchor[1] >= y_line - 30 and not state_new.session_active:
                        state_new.session_active = True
                        state_new.has_ever_entered = True
                        events.append(
                            emitter.entry(state_new.visitor_id, 0.85, frame_idx, staff)
                        )

            state = track_states[tid]
            conf = 0.85
            for d in detections:
                dx1, dy1, dx2, dy2, dc = d
                if abs(bbox[0] - dx1) < 5 and abs(bbox[1] - dy1) < 5:
                    conf = round(dc, 3)
                    break

            if entry_det and state.prev_anchor:
                crossing = entry_det.check_crossing(state.prev_anchor, anchor)
                if crossing == "inbound" and not state.session_active:
                    state.session_active = True
                    if state.visitor_id in exited_pool:
                        exited_pool.discard(state.visitor_id)
                        ev = emitter.reentry(state.visitor_id, conf, frame_idx)
                        events.append(ev)
                    else:
                        state.has_ever_entered = True
                        ev = emitter.entry(state.visitor_id, conf, frame_idx, state.is_staff)
                        events.append(ev)
                elif crossing == "outbound" and state.session_active:
                    ev = emitter.exit(state.visitor_id, conf, frame_idx, state.is_staff)
                    events.append(ev)
                    state.exited = True
                    state.session_active = False
                    if state.has_ever_entered:
                        exited_pool.add(state.visitor_id)

            for zone_id, poly, sku in zone_polys:
                if len(poly) < 3:
                    continue
                inside = point_in_polygon(anchor, [tuple(p) for p in poly])
                if inside:
                    if zone_id not in state.active_zones:
                        state.active_zones.add(zone_id)
                        state.zone_enter_frame[zone_id] = frame_idx
                        events.append(emitter.zone_enter(state.visitor_id, zone_id, sku, conf, frame_idx))
                    elif zone_id == "BILLING" and not state.in_billing:
                        state.in_billing = True
                        events.append(
                            emitter.billing_queue_join(state.visitor_id, billing_count, conf, frame_idx)
                        )
                    dwell_frames = frame_idx - state.zone_enter_frame.get(zone_id, frame_idx)
                    if dwell_frames * 1000 / fps >= DWELL_INTERVAL_MS:
                        last = state.last_dwell_emit.get(zone_id, 0)
                        if frame_idx - last >= int(DWELL_INTERVAL_MS / 1000 * fps):
                            events.append(
                                emitter.zone_dwell(
                                    state.visitor_id, zone_id, DWELL_INTERVAL_MS, sku, conf, frame_idx
                                )
                            )
                            state.last_dwell_emit[zone_id] = frame_idx
                elif zone_id in state.active_zones:
                    state.active_zones.discard(zone_id)
                    events.append(emitter.zone_exit(state.visitor_id, zone_id, conf, frame_idx))
                    if zone_id == "BILLING" and state.in_billing:
                        state.in_billing = False
                        events.append(emitter.billing_queue_abandon(state.visitor_id, conf, frame_idx))

            state.prev_anchor = anchor

        frame_idx += 1
        processed += 1

    cap.release()
    print(f"[pipeline] {camera_id}: {len(events)} events from {processed} frames")
    if api_url and events:
        post_events_to_api(events, api_url)
    return events


def mock_replay(dataset_path: str, output_path: str, api_url: str | None = None) -> list[dict]:
    path = Path(dataset_path) / "sample_events.jsonl"
    events = []
    with open(path) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    write_jsonl(events, output_path)
    if api_url:
        post_events_to_api(events, api_url)
    return events


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", default="STORE_BLR_002")
    parser.add_argument("--dataset", default=os.getenv("DATASET_PATH", "./data"))
    parser.add_argument("--emit", default="fixtures/out/events.jsonl")
    parser.add_argument("--api-url", default=os.getenv("API_URL", ""))
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--subsample", type=int, default=3)
    parser.add_argument("--clip", default=None)
    args = parser.parse_args()

    if args.mock:
        events = mock_replay(args.dataset, args.emit, args.api_url)
        print(f"Mock replay: {len(events)} events -> {args.emit}")
        return

    layout = load_layout(args.dataset)
    store = get_store_config(layout, args.store)
    if not store:
        print(f"Store {args.store} not found in layout")
        return

    all_events = []
    if args.clip:
        clips = [args.clip]
        camera_id = "CAM_ENTRY_01"
    else:
        clips = []
        for cam in store.get("cameras", []):
            pattern = cam.get("clip_pattern", "")
            clip_path = Path(args.dataset) / pattern
            if clip_path.exists():
                clips.append((str(clip_path), cam["camera_id"]))

    if not clips:
        print("No video clips found; use --mock to replay fixtures")
        events = mock_replay(args.dataset, args.emit, args.api_url)
        return

    for item in clips:
        if isinstance(item, tuple):
            path, cam_id = item
        else:
            path, cam_id = item, "CAM_ENTRY_01"
        evs = process_clip(path, args.store, cam_id, store, subsample=args.subsample, api_url=args.api_url)
        all_events.extend(evs)

    write_jsonl(all_events, args.emit)
    print(f"Emitted {len(all_events)} events to {args.emit}")


if __name__ == "__main__":
    main()
