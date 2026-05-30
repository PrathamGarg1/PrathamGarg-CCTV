#!/usr/bin/env python3
"""Process all CCTV clips locally (or after Modal) and write events JSONL."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DATASET_PATH", str(ROOT / "data"))

from pipeline.detect import process_clip
from pipeline.emit import post_events_to_api, write_jsonl
from pipeline.zones import get_store_config, load_layout

STORE_ID = "STORE_BLR_002"
SUBSAMPLE = {"entry": 3, "floor": 6, "billing": 6}


def main():
    api_url = os.getenv("API_URL", "")
    layout = load_layout(os.environ["DATASET_PATH"])
    store = get_store_config(layout, STORE_ID)
    all_events = []

    for cam in store["cameras"]:
        pattern = cam["clip_pattern"]
        clip = Path(os.environ["DATASET_PATH"]) / pattern
        if not clip.exists():
            print(f"Missing {clip}")
            continue
        sub = SUBSAMPLE.get(cam.get("type", "floor"), 6)
        print(f"Processing {cam['camera_id']} subsample={sub}...")
        evs = process_clip(
            str(clip), STORE_ID, cam["camera_id"], store, subsample=sub, api_url=None
        )
        all_events.extend(evs)
        print(f"  -> {len(evs)} events")

    out = ROOT / "data" / "out" / f"{STORE_ID}_events.jsonl"
    write_jsonl(all_events, str(out))
    print(f"Total {len(all_events)} events -> {out}")

    if api_url:
        post_events_to_api(all_events, api_url)


if __name__ == "__main__":
    main()
