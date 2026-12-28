import http.server
import threading
import time

import httpx2 as httpx
import pytest
from google import genai
from google.genai.errors import APIError

import vision
from errors import Busy, LimitReached, NotConfigured, TimedOut, VisionError


class FakeGemini:
    """Stands in for the Gemini client. Each model has an answer or an error."""

    def __init__(self, answers, seconds=0):
        self.answers, self.seconds = answers, seconds
        self.models, self.calls, self.limits, self.now = self, [], [], 0.0

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        self.limits.append(config.http_options.timeout / 1000)
        self.now += self.seconds
        answer = self.answers[model]
        if isinstance(answer, Exception):
            raise answer
        return type("Response", (), {"text": answer})


@pytest.fixture
def gemini(monkeypatch):
    def use(answers, seconds=0):
        fake = FakeGemini(answers, seconds)
        monkeypatch.setattr(vision, "client", fake)
        monkeypatch.setattr(vision, "MODELS", list(answers))
        monkeypatch.setattr(vision.time, "monotonic", lambda: fake.now)
        return fake
    return use


def api_error(code, reason=""):
    return APIError(code, {"error": {"message": reason, "status": reason}})


@pytest.mark.parametrize("error,expected", [
    (api_error(429), LimitReached), (api_error(500), Busy), (api_error(503), Busy), (api_error(404), Busy),
    (api_error(504), TimedOut), (httpx.ReadTimeout("slow"), TimedOut), (httpx.ConnectError("offline"), Busy),
    (api_error(401), NotConfigured), (api_error(403), NotConfigured),
    (api_error(400, "API_KEY_INVALID"), NotConfigured),
    (api_error(400, "Unable to process 500 images"), VisionError), (ValueError("503"), VisionError),
])
def test_errors_are_recognised_by_type(error, expected):
    assert type(vision._translate(error)) is expected


def test_busy_model_is_replaced_and_then_rested(page, gemini):
    fake = gemini({"a": api_error(503), "b": "A door ahead."})
    assert vision.describe_scene(page) == "A door ahead."
    assert vision.describe_scene(page) == "A door ahead."
    assert fake.calls == ["a", "b", "b"]
    fake.now += vision.REST_SECONDS + 1
    vision.describe_scene(page)
    assert fake.calls[-2:] == ["a", "b"]


def test_all_models_together_stay_within_the_time_limit(page, gemini):
    slow = httpx.ReadTimeout("slow")
    fake = gemini({"a": slow, "b": slow, "c": slow, "d": slow}, seconds=12)
    with pytest.raises(TimedOut):
        vision.describe_scene(page)
    assert fake.calls == ["a", "b"]
    assert fake.now <= vision.TOTAL_SECONDS
    assert min(fake.limits) >= vision.MIN_ATTEMPT_SECONDS


def test_used_up_limit_is_reported_and_other_models_are_tried(page, gemini):
    fake = gemini({"a": api_error(429), "b": api_error(503), "c": api_error(429)})
    with pytest.raises(LimitReached):
        vision.describe_scene(page)
    assert fake.calls == ["a", "b", "c"]


def test_wrong_key_is_not_tried_again(page, gemini):
    fake = gemini({"a": api_error(403), "b": "unused"})
    with pytest.raises(NotConfigured):
        vision.describe_scene(page)
    assert fake.calls == ["a"]


def test_missing_key(page, monkeypatch):
    monkeypatch.setattr(vision, "client", None)
    with pytest.raises(NotConfigured):
        vision.describe_scene(page)


def test_no_text_answer(page, gemini):
    gemini({"a": "NO TEXT."})
    assert vision.read_with_gemini(page) == ""


def test_every_prompt_forbids_saying_it_is_safe():
    for prompt in (vision.SCENE_PROMPT, vision.ASK_PROMPT, vision.READ_PROMPT):
        assert "Never say that it is safe to cross" in prompt


def test_real_library_gives_up_on_a_slow_server(page, monkeypatch):
    """The time limit has to work in the real client, not only in the fake one."""
    class Slow(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            time.sleep(3)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Slow)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(vision, "client", genai.Client(
        api_key="test", http_options={"base_url": f"http://127.0.0.1:{server.server_port}"}))
    monkeypatch.setattr(vision, "MODELS", ["a"])
    monkeypatch.setattr(vision, "ATTEMPT_SECONDS", 0.5)
    started = time.monotonic()
    with pytest.raises(TimedOut):
        vision.describe_scene(page)
    assert time.monotonic() - started < 2.5
    server.shutdown()
