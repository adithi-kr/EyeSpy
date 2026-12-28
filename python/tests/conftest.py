"""Tests draw their own pictures and never call Gemini."""
import os
import sys
from pathlib import Path

os.environ["GEMINI_API_KEY"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import app as backend  # noqa: E402
import vision  # noqa: E402
from limits import RateLimiter  # noqa: E402

LINES = [
    "Take two tablets every morning",
    "Store below twenty degrees",
    "Keep away from young children",
    "Ask your doctor before mixing",
    "Return unused medicine safely",
]


def draw(columns, size=(1000, 500)):
    picture = Image.new("RGB", size, "white")
    pen = ImageDraw.Draw(picture)
    font = ImageFont.load_default(size=32)
    for i, lines in enumerate(columns):
        for j, line in enumerate(lines):
            pen.text((60 + i * 800, 60 + j * 70), line, fill="black", font=font)
    return cv2.cvtColor(np.array(picture), cv2.COLOR_RGB2BGR)


@pytest.fixture
def page():
    return draw([LINES])


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    vision._resting_until.clear()
    monkeypatch.setattr(backend, "per_visitor", RateLimiter(15))
    monkeypatch.setattr(backend, "for_everyone", RateLimiter(100))


@pytest.fixture
def client():
    return backend.app.test_client()
