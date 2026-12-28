import shutil

import cv2
import numpy as np
import pytest
from conftest import LINES, draw

import ocr
from errors import Busy
from evaluate import score

needs_tesseract = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract isn't installed")


def found(frame):
    correct, expected, _ = score(" ".join(LINES), ocr.read_with_tesseract(frame).text)
    return correct / expected


def tilt(frame, degrees):
    h, w = frame.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1)
    return cv2.warpAffine(frame, matrix, (w, h), borderValue=(255, 255, 255))


def on_a_desk(frame):
    """A photo of the page from an angle, lying on something dark."""
    h, w = frame.shape[:2]
    corners = np.float32([[300, 200], [1300, 120], [1450, 800], [180, 900]])
    matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), corners)
    return cv2.warpPerspective(frame, matrix, (1600, 1000), borderValue=(95, 80, 60)), corners


@needs_tesseract
def test_lines_stay_lines(page):
    assert ocr.read_with_tesseract(page).text.splitlines() == LINES


@needs_tesseract
def test_columns_are_read_one_after_the_other():
    right = ["The museum opens at nine", "Tickets are sold downstairs", "Please leave bags outside",
             "Guided tours start hourly", "Photography is not allowed"]
    text = ocr.read_with_tesseract(draw([LINES, right], size=(1600, 500))).text
    assert text.splitlines() == LINES + right


@pytest.mark.parametrize("degrees", [-12, -5, 0, 4, 10])
def test_tilt_is_measured(page, degrees):
    gray = cv2.cvtColor(tilt(page, degrees), cv2.COLOR_BGR2GRAY)
    assert ocr.find_tilt(gray) == pytest.approx(-degrees, abs=0.75)


@needs_tesseract
@pytest.mark.parametrize("degrees", [-10, 7])
def test_tilted_page_is_read(page, degrees):
    assert found(tilt(page, degrees)) >= 0.95


def test_page_corners_are_found(page):
    photo, corners = on_a_desk(page)
    got = ocr.find_page(photo)
    for corner in corners:
        assert np.linalg.norm(got - corner, axis=1).min() < 12


@needs_tesseract
def test_page_photographed_from_an_angle_is_read(page):
    assert found(on_a_desk(page)[0]) >= 0.95


@needs_tesseract
def test_shadow_does_not_hide_text(page):
    shadow = np.linspace(0.3, 1, page.shape[1])[None, :, None]
    assert found((page * shadow).astype(np.uint8)) >= 0.95


def test_picture_without_a_page_is_left_alone():
    noise = np.random.default_rng(1).integers(0, 255, (400, 600, 3), np.uint8)
    assert ocr.find_page(noise) is None
    assert ocr.find_tilt(cv2.cvtColor(noise, cv2.COLOR_BGR2GRAY)) == 0


# ---------- Deciding what to read aloud ----------

@pytest.fixture
def readings(monkeypatch):
    """Pretend Tesseract returns these readings, one per try."""
    def use(*items):
        queue = list(items)
        monkeypatch.setattr(ocr, "read_once", lambda _image, _layout: queue.pop(0))
        return queue
    return use


def test_stops_after_a_good_reading(page, readings):
    left = readings(ocr.Reading("a whole page", 95, 30), ocr.Reading("not needed", 99, 40))
    assert ocr.read_with_tesseract(page).text == "a whole page"
    assert len(left) == 1


def test_a_whole_page_beats_one_sharp_word(page, readings):
    readings(ocr.Reading("EXIT", 99, 1), ocr.Reading("the full page", 80, 50), ocr.Reading())
    assert ocr.read_with_tesseract(page).text == "the full page"


@pytest.mark.parametrize("reading,gemini,expected", [
    (ocr.Reading("sure", 90, 10), "unused", ("sure", "tesseract")),
    (ocr.Reading("unsure", 65, 10), "better", ("better", "gemini")),
    (ocr.Reading("unsure", 65, 10), Busy(), ("unsure", "tesseract")),
    (ocr.Reading(), "", (ocr.NO_TEXT, "gemini")),
])
def test_who_reads(page, monkeypatch, reading, gemini, expected):
    def ask(_frame):
        if isinstance(gemini, Exception):
            raise gemini
        return gemini
    monkeypatch.setattr(ocr, "read_with_tesseract", lambda _frame: reading)
    monkeypatch.setattr(ocr, "read_with_gemini", ask)
    assert ocr.read_text(page) == expected


def test_very_unsure_text_is_never_read_aloud(page, monkeypatch):
    def busy(_frame):
        raise Busy
    monkeypatch.setattr(ocr, "read_with_tesseract", lambda _frame: ocr.Reading("Tqke 9 tqblets", 55, 3))
    monkeypatch.setattr(ocr, "read_with_gemini", busy)
    with pytest.raises(Busy):
        ocr.read_text(page)


def test_works_without_tesseract(page, monkeypatch):
    monkeypatch.setattr(ocr.pytesseract.pytesseract, "tesseract_cmd", "/nowhere/tesseract")
    assert ocr.read_with_tesseract(page) == ocr.Reading()
