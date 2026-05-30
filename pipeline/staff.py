"""Staff detection heuristic based on upper-body uniform colors."""

import numpy as np


def is_staff_uniform(frame: np.ndarray, bbox: tuple, staff_hsv_ranges: list = None) -> bool:
    """
    Heuristic: staff wear consistent dark/neutral uniforms.
    Returns True if upper-body crop matches staff color profile.
    """
    if staff_hsv_ranges is None:
        staff_hsv_ranges = [
            ((0, 0, 30), (180, 80, 120)),
            ((100, 20, 40), (130, 255, 180)),
        ]
    x1, y1, x2, y2 = [int(v) for v in bbox]
    h = y2 - y1
    crop = frame[max(0, y1) : y1 + h // 2, max(0, x1) : x2]
    if crop.size == 0:
        return False
    import cv2
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    for low, high in staff_hsv_ranges:
        mask = cv2.inRange(hsv, np.array(low), np.array(high))
        ratio = mask.sum() / (mask.size * 255 + 1e-6)
        if ratio > 0.45:
            return True
    return False
