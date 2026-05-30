"""DeepSORT tracker wrapper — adapted from app/backend."""

import os
import sys

_BACKEND = os.path.join(os.path.dirname(__file__), "..", "app", "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from tracker_engine import DeepSortTracker, Track  # noqa: E402

__all__ = ["DeepSortTracker", "Track"]
