"""
Modal GPU — process all CCTV clips and emit events.

  python scripts/setup_cctv_dataset.py
  modal run pipeline/modal_app.py
"""

import json
import os
from pathlib import Path

import modal

app = modal.App("store-intelligence-pipeline")

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DATA_DIR = _REPO_ROOT / "data"
_CCTV_DIR = _REPO_ROOT / "CCTV Footage"
DATA_ROOT = "/data"

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("libgl1-mesa-glx", "libglib2.0-0", "git", "ffmpeg")
    .pip_install(
        "ultralytics>=8.0.0",
        "opencv-python-headless>=4.8.0",
        "numpy>=1.24.0",
        "httpx>=0.24.0",
        "tensorflow>=2.13.0",
    )
    .add_local_dir(_REPO_ROOT / "pipeline", remote_path="/root/pipeline")
    .add_local_dir(_REPO_ROOT / "app" / "backend", remote_path="/root/app/backend")
    .add_local_dir(
        _REPO_ROOT / "app" / "backend" / "models",
        remote_path="/root/app/backend/models",
    )
    .add_local_dir(_DATA_DIR, remote_path=DATA_ROOT)
    .add_local_dir(_CCTV_DIR, remote_path=f"{DATA_ROOT}/CCTV Footage")
)


def _process_one_clip(clip_path: str, store_id: str, camera_id: str, store: dict, subsample: int):
    import os
    import sys

    sys.path.insert(0, "/root")
    sys.path.insert(0, "/root/app/backend")
    os.chdir("/root/app/backend")

    from pipeline.detect import process_clip

    return process_clip(clip_path, store_id, camera_id, store, subsample=subsample)


@app.function(image=image, gpu="T4", timeout=3600)
def process_clip_modal(
    clip_relative: str,
    store_id: str,
    camera_id: str,
    cam_type: str = "floor",
) -> list[dict]:
    from pathlib import Path

    layout_path = Path(DATA_ROOT) / "store_layout.json"
    with open(layout_path) as f:
        layout = json.load(f)
    store = next((s for s in layout["stores"] if s["store_id"] == store_id), None)
    if not store:
        return []

    subsample = 2 if cam_type == "entry" else 5
    clip_path = str(Path(DATA_ROOT) / clip_relative)
    return _process_one_clip(clip_path, store_id, camera_id, store, subsample)


@app.function(image=image, gpu="T4", timeout=7200)
def process_all(
    api_url: str = "",
    store_id: str = "STORE_BLR_002",
) -> dict:
    import sys
    from pathlib import Path

    sys.path.insert(0, "/root")

    layout_path = Path(DATA_ROOT) / "store_layout.json"
    if not layout_path.exists():
        return {"error": "store_layout.json not found"}

    with open(layout_path) as f:
        layout = json.load(f)

    store = next((s for s in layout["stores"] if s["store_id"] == store_id), None)
    if not store:
        return {"error": f"store {store_id} not found"}

    all_events = []
    processed_clips = []

    for cam in store.get("cameras", []):
        pattern = cam.get("clip_pattern", "")
        clip_path = Path(DATA_ROOT) / pattern
        if not clip_path.exists():
            continue

        cam_type = cam.get("type", "floor")
        events = process_clip_modal.remote(
            pattern, store_id, cam["camera_id"], cam_type
        )
        all_events.extend(events)
        processed_clips.append({"camera": cam["camera_id"], "events": len(events)})

    out_path = Path(DATA_ROOT) / "out" / f"{store_id}_events.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        for e in all_events:
            f.write(json.dumps(e) + "\n")

    if api_url and all_events:
        import httpx
        for i in range(0, len(all_events), 100):
            batch = all_events[i : i + 100]
            try:
                httpx.post(
                    f"{api_url.rstrip('/')}/events/ingest",
                    json={"events": batch},
                    timeout=120,
                )
            except Exception as ex:
                print(f"Ingest batch {i} failed: {ex}")

    return {
        "events": len(all_events),
        "output": str(out_path),
        "clips": processed_clips,
        "events_data": all_events,
    }


@app.function(image=image, timeout=300)
def get_events_file(store_id: str = "STORE_BLR_002") -> bytes:
    path = Path(DATA_ROOT) / "out" / f"{store_id}_events.jsonl"
    return path.read_bytes()


@app.local_entrypoint()
def main(api_url: str = "", store_id: str = "STORE_BLR_002"):
    import subprocess

    subprocess.run(["python3", str(_REPO_ROOT / "scripts" / "setup_cctv_dataset.py")], check=True)
    result = process_all.remote(
        api_url=api_url or os.getenv("API_URL", ""),
        store_id=store_id,
    )
    summary = {k: v for k, v in result.items() if k != "events_data"}
    print(json.dumps(summary, indent=2))

    out_local = _REPO_ROOT / "data" / "out" / f"{store_id}_events.jsonl"
    out_local.parent.mkdir(parents=True, exist_ok=True)
    events_data = result.get("events_data", [])
    if events_data:
        with open(out_local, "w") as f:
            for e in events_data:
                f.write(json.dumps(e) + "\n")
        print(f"Saved {len(events_data)} events -> {out_local}")
    elif result.get("events", 0) > 0:
        try:
            out_local.write_bytes(get_events_file.remote(store_id=store_id))
            print(f"Saved {out_local}")
        except Exception as e:
            print(f"Download failed: {e}")
