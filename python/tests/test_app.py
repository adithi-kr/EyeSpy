import base64
import io
import logging

import cv2
import pytest

import ocr
import vision
from errors import Busy
from limits import RateLimiter


@pytest.fixture(autouse=True)
def answers(monkeypatch):
    monkeypatch.setattr(vision, "describe_scene", lambda frame: "A door ahead.")
    monkeypatch.setattr(vision, "answer_question", lambda frame, q: f"You asked: {q}")
    monkeypatch.setattr(ocr, "read_text", lambda frame: ("EXIT", "tesseract"))


@pytest.fixture
def data_url(page):
    return "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", page)[1]).decode()


def test_describe_read_and_ask(client, data_url):
    assert client.post("/api/describe", json={"image": data_url}).json == {"text": "A door ahead."}
    assert client.post("/api/ocr", json={"image": data_url}).json == {"text": "EXIT"}
    answer = client.post("/api/ask", json={"image": data_url, "question": " What color? "})
    assert answer.json == {"text": "You asked: What color?"}


def test_file_upload(client, page):
    file = io.BytesIO(cv2.imencode(".jpg", page)[1].tobytes())
    answer = client.post("/api/ask", data={"image": (file, "a.jpg"), "question": "Where?"})
    assert answer.json == {"text": "You asked: Where?"}


@pytest.mark.parametrize("body", [
    None, [], "text", {}, {"image": 5}, {"image": ""}, {"image": "data:image/png;base64,%%%"},
    {"image": "data:image/png;base64,aGVsbG8="},
])
def test_bad_pictures_get_a_clear_error(client, body):
    answer = client.post("/api/describe", json=body)
    assert answer.status_code == 400
    assert answer.json["error"] and answer.json["code"] == "bad_request"


@pytest.mark.parametrize("question", [None, "", "  ", 5, ["a"]])
def test_question_is_needed(client, data_url, question):
    assert client.post("/api/ask", json={"image": data_url, "question": question}).status_code == 400


def test_huge_upload_is_refused(client):
    answer = client.post("/api/describe", data=b"x" * (11 * 1024 * 1024), content_type="application/json")
    assert answer.status_code == 413
    assert answer.json["error"] == "That picture is too large."


def test_known_errors_have_their_own_status(client, data_url, monkeypatch):
    def busy(_frame):
        raise Busy("429 secret detail")
    monkeypatch.setattr(vision, "describe_scene", busy)
    answer = client.post("/api/describe", json={"image": data_url})
    assert answer.status_code == 503
    assert answer.json == {"error": Busy.message, "code": "busy"}


def test_unexpected_errors_reveal_nothing(client, data_url, monkeypatch):
    def broken(_frame):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(vision, "describe_scene", broken)
    answer = client.post("/api/describe", json={"image": data_url})
    assert answer.status_code == 500 and "secret" not in answer.text


def test_other_websites_are_blocked(client, data_url):
    def ask(origin):
        return client.post("/api/describe", json={"image": data_url}, headers={"Origin": origin}).status_code
    assert ask("https://evil.example") == 403
    assert ask("null") == 403
    assert ask("http://localhost") == 200


def test_visitors_are_limited_one_by_one(client, data_url):
    def ask(visitor):
        return client.post("/api/describe", json={"image": data_url},
                           headers={"X-Forwarded-For": visitor}).status_code
    assert [ask("1.1.1.1") for _ in range(16)] == [200] * 15 + [429]
    assert ask("2.2.2.2") == 200


def test_faking_addresses_does_not_help(client, data_url):
    codes = [client.post("/api/describe", json={"image": data_url},
                         headers={"X-Forwarded-For": f"1.1.1.{n}"}).status_code for n in range(101)]
    assert codes == [200] * 100 + [429]


def test_limit_ends_after_a_minute():
    now = [0.0]
    limiter = RateLimiter(2, clock=lambda: now[0])
    assert [limiter.allow("a") for _ in range(3)] == [True, True, False]
    now[0] = 60
    assert limiter.allow("a")


def test_log_has_no_private_content(client, data_url, caplog):
    with caplog.at_level(logging.INFO, "eyespy"):
        client.post("/api/ask", json={"image": data_url, "question": "Is this my medicine?"})
    assert "/api/ask status=200" in caplog.text
    assert "medicine" not in caplog.text


def test_microphone_endpoint_is_gone(client, data_url):
    assert client.post("/api/voice-ask", json={"image": data_url}).status_code in (404, 405)


def test_health(client):
    assert client.get("/health").json["status"] == "ok"
