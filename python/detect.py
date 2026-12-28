"""Optional object detection on this computer, for when Gemini can't be reached."""

from __future__ import annotations

import os

import numpy as np

_yolo = None


def detect_objects(frame: np.ndarray, confidence: float = 0.4) -> str | None:
    """For example "person ahead, chair on the left." None without ultralytics."""
    global _yolo
    try:
        from ultralytics import YOLO
    except ImportError:
        return None

    try:
        if _yolo is None:
            _yolo = YOLO(os.environ.get("YOLO_MODEL", "yolov8n.pt"))
        result = _yolo.predict(frame, conf=confidence, verbose=False)[0]
    except Exception:
        return None

    width = frame.shape[1]
    seen: list[str] = []
    for box in result.boxes:
        x1, _, x2, _ = box.xyxy[0].tolist()
        center = (x1 + x2) / 2
        side = "on the left" if center < width / 3 else "on the right" if center > 2 * width / 3 else "ahead"
        phrase = f"{result.names[int(box.cls)]} {side}"
        if phrase not in seen:
            seen.append(phrase)
    return ", ".join(seen[:5]) + "." if seen else None
