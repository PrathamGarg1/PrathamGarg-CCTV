#!/usr/bin/env python3
"""Wire CCTV Footage/ into challenge dataset layout at data/."""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CCTV = ROOT / "CCTV Footage"
DATA = ROOT / "data"
STORE = "STORE_BLR_002"

CAM_MAP = [
    ("CAM 1.mp4", "CAM_ENTRY_01", "entry"),
    ("CAM 2.mp4", "CAM_FLOOR_01", "floor"),
    ("CAM 3.mp4", "CAM_FLOOR_02", "floor"),
    ("CAM 4.mp4", "CAM_BILLING_01", "billing"),
    ("CAM 5.mp4", "CAM_BILLING_02", "billing"),
]

W, H = 1920, 1080


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    cctv_link = DATA / "CCTV Footage"
    if not cctv_link.exists():
        cctv_link.symlink_to(CCTV.resolve(), target_is_directory=True)
    # Modal also mounts CCTV Footage at /data/CCTV Footage
    cameras = []
    for src_name, cam_id, cam_type in CAM_MAP:
        src = CCTV / src_name
        if not src.exists():
            print(f"Skip missing {src}")
            continue
        entry = {
            "camera_id": cam_id,
            "type": cam_type,
            "clip_pattern": f"CCTV Footage/{src_name}",
            "clip_start": "2026-03-03T14:38:00Z",
        }
        if cam_type == "entry":
            entry["entry_line"] = [[int(W * 0.15), int(H * 0.55)], [int(W * 0.85), int(H * 0.55)]]
            entry["direction_in"] = "down"
        cameras.append(entry)

    layout = {
        "stores": [{
            "store_id": STORE,
            "city": "Bangalore",
            "open_hours": {"start": "10:00", "end": "22:00"},
            "clip_start": "2026-03-03T14:38:00Z",
            "cameras": cameras,
            "zones": [
                {
                    "zone_id": "SKINCARE",
                    "cameras": ["CAM_FLOOR_01", "CAM_FLOOR_02"],
                    "polygon": [[0, 0], [W // 2, 0], [W // 2, H // 2], [0, H // 2]],
                    "sku_zone": "SKINCARE",
                },
                {
                    "zone_id": "MOISTURISER",
                    "cameras": ["CAM_FLOOR_01", "CAM_FLOOR_02"],
                    "polygon": [[W // 2, 0], [W, 0], [W, H // 2], [W // 2, H // 2]],
                    "sku_zone": "MOISTURISER",
                },
                {
                    "zone_id": "FRAGRANCE",
                    "cameras": ["CAM_FLOOR_01", "CAM_FLOOR_02"],
                    "polygon": [[0, H // 2], [W, H // 2], [W, int(H * 0.85)], [0, int(H * 0.85)]],
                    "sku_zone": "FRAGRANCE",
                },
                {
                    "zone_id": "BILLING",
                    "cameras": ["CAM_BILLING_01", "CAM_BILLING_02"],
                    "polygon": [[int(W * 0.1), int(H * 0.2)], [int(W * 0.9), int(H * 0.2)],
                                 [int(W * 0.9), int(H * 0.95)], [int(W * 0.1), int(H * 0.95)]],
                    "sku_zone": "BILLING",
                },
            ],
        }]
    }

    with open(DATA / "store_layout.json", "w") as f:
        json.dump(layout, f, indent=2)

    for name in ("pos_transactions.csv", "sample_events.jsonl", "assertions.py"):
        src = ROOT / "fixtures" / name
        if src.exists():
            shutil.copy2(src, DATA / name)

    print(f"Dataset ready at {DATA}")
    print(f"  Clips under: {CCTV}")
    print(f"  Cameras: {len(cameras)}")


if __name__ == "__main__":
    main()
