#!/usr/bin/env python3
"""Run challenge-style API assertions against a running server."""

import sys

import httpx

from fixtures.assertions import ALL_ASSERTIONS, API_BASE, STORE_ID


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else API_BASE
    import fixtures.assertions as a

    a.API_BASE = base.rstrip("/")
    passed = 0
    with httpx.Client(base_url=a.API_BASE, timeout=30) as client:
        events = []
        try:
            import json
            from pathlib import Path
            path = Path(__file__).parent.parent / "fixtures" / "sample_events.jsonl"
            with open(path) as f:
                for line in f:
                    if line.strip():
                        events.append(json.loads(line))
        except Exception:
            pass

        for fn in ALL_ASSERTIONS:
            try:
                if fn.__name__ in ("assert_ingest_accepts_events", "assert_ingest_idempotent"):
                    fn(client, events)
                else:
                    fn(client)
                print(f"PASS {fn.__name__}")
                passed += 1
            except Exception as e:
                print(f"FAIL {fn.__name__}: {e}")

    print(f"\n{passed}/{len(ALL_ASSERTIONS)} assertions passed")
    sys.exit(0 if passed == len(ALL_ASSERTIONS) else 1)


if __name__ == "__main__":
    main()
