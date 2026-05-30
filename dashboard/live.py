"""Live metrics dashboard — polls Store Intelligence API."""

import json
import os
import time
from pathlib import Path

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8080")
STORE_ID = os.getenv("STORE_ID", "STORE_BLR_002")
REFRESH_SEC = int(os.getenv("REFRESH_SEC", "2"))

st.set_page_config(page_title="Store Intelligence Live", layout="wide")
st.title("Apex Retail — Live Store Intelligence")
st.caption(f"Store: {STORE_ID} | API: {API_URL}")

auto_refresh = st.sidebar.checkbox("Auto-refresh", value=True)

if st.sidebar.button("Seed fixtures into API"):
    path = Path("/data/sample_events.jsonl")
    if not path.exists():
        path = Path(__file__).parent.parent / "fixtures" / "sample_events.jsonl"
    events = []
    with open(path) as f:
        for line in f:
            if line.strip():
                events.append(json.loads(line))
    for i in range(0, len(events), 100):
        batch = events[i : i + 100]
        r = requests.post(f"{API_URL}/events/ingest", json={"events": batch}, timeout=30)
        st.sidebar.success(f"Batch {i // 100 + 1}: accepted={r.json().get('accepted')}")


def render_dashboard():
    metrics = requests.get(f"{API_URL}/stores/{STORE_ID}/metrics", timeout=5).json()
    health = requests.get(f"{API_URL}/health", timeout=5).json()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Unique Visitors", metrics.get("unique_visitors", 0))
    c2.metric("Conversion Rate", f"{metrics.get('conversion_rate', 0) * 100:.1f}%")
    c3.metric("Queue Depth", metrics.get("current_queue_depth", 0))
    c4.metric("Abandonment Rate", f"{metrics.get('abandonment_rate', 0) * 100:.1f}%")

    st.subheader("Zone Dwell Times (ms)")
    st.json(metrics.get("avg_dwell_per_zone_ms", {}))

    st.subheader("Funnel")
    fr = requests.get(f"{API_URL}/stores/{STORE_ID}/funnel", timeout=5)
    if fr.ok:
        for stage in fr.json().get("stages", []):
            denom = max(metrics.get("unique_visitors", 1), 1)
            st.progress(
                min(stage.get("count", 0) / denom, 1.0),
                text=f"{stage.get('label')}: {stage.get('count')}",
            )

    warnings = health.get("warnings", [])
    if warnings:
        st.warning(f"Health: {health.get('status')} — {len(warnings)} warning(s)")
    else:
        st.success(f"API healthy — {health.get('status')}")

    st.caption(f"Last updated {time.strftime('%H:%M:%S')}")


try:
    render_dashboard()
except Exception as e:
    st.error(f"API unreachable: {e}")

if auto_refresh:
    time.sleep(REFRESH_SEC)
    st.rerun()
