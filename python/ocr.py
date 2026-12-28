"""Reading text: straighten the page, read it with Tesseract, ask Gemini if unsure."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np
import pytesseract

from errors import VisionError
from vision import read_with_gemini

log = logging.getLogger("eyespy")

NO_TEXT = "No readable text found."

# Tesseract's own certainty per word, 0 to 100
WORD_CONFIDENCE = 50   # less sure words are left out
GOOD_ENOUGH = 93       # stop trying other ways to read the picture
TRUSTED = 75           # below this, let Gemini read it too
LOWEST = 60            # below this, don't read it aloud at all


@dataclass
class Reading:
    text: str = ""
    confidence: float = 0.0
    words: int = 0

    @property
    def score(self) -> float:
        """Prefers complete readings: one sharp word can't beat a whole page."""
        return self.words * self.confidence


# ---------- Straightening ----------

def find_page(frame: np.ndarray) -> np.ndarray | None:
    """The four corners of a sheet of paper, or None if there isn't a clear one."""
    scale = 800 / max(frame.shape[:2])
    small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    area = small.shape[0] * small.shape[1]
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        if cv2.contourArea(contour) < 0.25 * area:
            break
        if cv2.contourArea(contour) > 0.97 * area:  # the edge of the picture itself
            continue
        corners = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(corners) == 4 and cv2.isContourConvex(corners):
            return corners.reshape(4, 2).astype(np.float32) / scale
    return None


def flatten_page(frame: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Undo the camera angle, so the page looks as if scanned from above."""
    total, difference = corners.sum(axis=1), np.diff(corners, axis=1).ravel()
    top_left, bottom_right = corners[total.argmin()], corners[total.argmax()]
    top_right, bottom_left = corners[difference.argmin()], corners[difference.argmax()]

    width = int(max(np.linalg.norm(top_right - top_left), np.linalg.norm(bottom_right - bottom_left)))
    height = int(max(np.linalg.norm(bottom_left - top_left), np.linalg.norm(bottom_right - top_right)))
    if min(width, height) < 100:
        return frame
    source = np.array([top_left, top_right, bottom_right, bottom_left], np.float32)
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)
    return cv2.warpPerspective(frame, cv2.getPerspectiveTransform(source, target), (width, height))


def _rotate(image: np.ndarray, degrees: float) -> np.ndarray:
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), degrees, 1)
    return cv2.warpAffine(image, matrix, (width, height), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)


def find_tilt(gray: np.ndarray, limit: int = 15) -> float:
    """How many degrees to turn the picture so that its lines of text are level.

    With level lines, rows of pixels are either full of ink or empty, so the ink
    per row jumps up and down the most. Try angles and keep the one that does.
    """
    scale = min(1.0, 600 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)

    def sharpness(degrees: float) -> float:
        rows = _rotate(ink, degrees).sum(axis=1, dtype=np.float64)
        return float(np.square(np.diff(rows)).sum())

    level = sharpness(0)
    rough = max(range(-limit, limit + 1), key=sharpness)
    best = max((rough + step / 4 for step in range(-3, 4)), key=sharpness)
    # Only turn when it clearly helps; pictures without lines of text stay as they are
    return best if abs(best) >= 0.5 and sharpness(best) > 1.15 * level else 0.0


def level(frame: np.ndarray) -> np.ndarray:
    tilt = find_tilt(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    return _rotate(frame, tilt) if tilt else frame


def straighten(frame: np.ndarray) -> np.ndarray:
    corners = find_page(frame)
    return level(frame if corners is None else flatten_page(frame, corners))


# ---------- Reading ----------

# How Tesseract should look at the picture
PAGE = 3    # find the columns by itself
ROWS = 4    # one column with rows of different sizes, like a receipt


def read_once(image: np.ndarray, layout: int = PAGE) -> Reading:
    """Run Tesseract once. Lines stay lines, and columns are read one after another."""
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT, timeout=15,
                                     config=f"--psm {layout}")
    lines: dict[tuple, list[str]] = {}
    confidences: list[float] = []
    for i, word in enumerate(data["text"]):
        confidence = float(data["conf"][i])
        if confidence < WORD_CONFIDENCE or not any(c.isalnum() for c in word):
            continue
        # Tesseract splits a page into blocks (such as columns), paragraphs and lines
        place = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(place, []).append(word.strip())
        confidences.append(confidence)

    if not confidences:
        return Reading()
    text = "\n".join(" ".join(words) for _, words in sorted(lines.items()))
    return Reading(text, sum(confidences) / len(confidences), len(confidences))


def even_light(gray: np.ndarray) -> np.ndarray:
    """Remove shadows: compare each pixel with the brightness of the paper around it."""
    paper = cv2.medianBlur(cv2.dilate(gray, np.ones((9, 9), np.uint8)), 51)
    return cv2.divide(gray, paper, scale=255)


def _enlarge(gray: np.ndarray) -> np.ndarray:
    """Small letters are easier to read enlarged."""
    if max(gray.shape) >= 1400:
        return gray
    return cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)


def _versions(frame: np.ndarray):
    """Ways to read the picture, best guess first, each made only when asked for.

    Chosen by comparing 42 combinations on 40 photos of receipts. Layouts that
    look for text anywhere found a few more words, but almost half of what they
    read was wrong, and reading out made-up words is worse than missing some.
    """
    straight = even_light(_enlarge(cv2.cvtColor(straighten(frame), cv2.COLOR_BGR2GRAY)))
    yield straight, PAGE
    yield straight, ROWS
    # In case something else was mistaken for the edge of the page
    yield even_light(_enlarge(cv2.cvtColor(level(frame), cv2.COLOR_BGR2GRAY))), ROWS


def read_with_tesseract(frame: np.ndarray) -> Reading:
    """Try versions until one is good enough. Empty if Tesseract isn't installed."""
    best = Reading()
    for image, layout in _versions(frame):
        try:
            reading = read_once(image, layout)
        except (pytesseract.TesseractError, OSError, RuntimeError) as error:
            log.warning("tesseract failed: %r", error)
            break
        if reading.score > best.score:
            best = reading
        if best.confidence >= GOOD_ENOUGH and best.words >= 3:
            break
    return best


def read_text(frame: np.ndarray) -> tuple[str, str]:
    """Returns (text, who read it)."""
    reading = read_with_tesseract(frame)
    if reading.confidence >= TRUSTED and reading.words >= 3:
        return reading.text, "tesseract"
    try:
        return read_with_gemini(frame) or NO_TEXT, "gemini"
    except VisionError:
        if reading.confidence >= LOWEST:
            return reading.text, "tesseract"
        raise
