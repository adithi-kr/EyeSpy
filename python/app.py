"""Flask backend for EYESPY.

  POST /api/describe   -> what is in the picture
  POST /api/ocr        -> the text in the picture
  POST /api/ask        -> answer to `question` about the picture
  GET  /health

Send the picture as a file called `image`, or as JSON {"image": "<data URL>"}.
Answers look like {"text": "..."}, errors like {"error": "...", "code": "busy"}.
"""

from __future__ import annotations

import base64
import binascii
import logging
import os
import time
from urllib.parse import urlsplit

# A small file can hide an enormous picture; must be set before importing cv2
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(40_000_000))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from flask import Flask, g, jsonify, request, send_from_directory  # noqa: E402
from werkzeug.exceptions import HTTPException  # noqa: E402

import ocr  # noqa: E402
import vision  # noqa: E402
from detect import detect_objects  # noqa: E402
from errors import BadRequest, ForeignSite, TooManyRequests, VisionError  # noqa: E402
from limits import RateLimiter  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("eyespy")

# The built web app, so everything runs as one service in production
STATIC_DIR = os.environ.get(
    "STATIC_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dist", "client"),
)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

# Visitors can fake their address, so there is also a limit for everyone together
per_visitor = RateLimiter(15)
for_everyone = RateLimiter(100)


@app.before_request
def check_request():
    g.started = time.monotonic()
    if request.method != "POST":
        return
    # Browsers say which site a request comes from. Only our own page may ask.
    origin = request.headers.get("Origin")
    if origin and urlsplit(origin).netloc != request.host:
        raise ForeignSite("This service can only be used from the EYESPY page.")
    visitor = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr
    if not (per_visitor.allow(visitor) and for_everyone.allow("all")):
        raise TooManyRequests("Too many requests. Please wait a minute and try again.")


@app.after_request
def log_request(response):
    if request.path.startswith("/api/"):
        # Never the picture, the question or the answer
        log.info("%s status=%s seconds=%.1f reader=%s", request.path, response.status_code,
                 time.monotonic() - g.get("started", time.monotonic()), g.get("reader", "-"))
    return response


@app.errorhandler(VisionError)
def known_error(error: VisionError):
    return jsonify(error=error.message, code=error.code), error.status


@app.errorhandler(HTTPException)
def http_error(error: HTTPException):
    message = "That picture is too large." if error.code == 413 else error.description
    return jsonify(error=message, code=error.name.lower().replace(" ", "_")), error.code


@app.errorhandler(Exception)
def unexpected_error(error: Exception):
    log.exception("unexpected error")
    return jsonify(error="Something went wrong. Please try again.", code="unexpected"), 500


def read_body() -> dict:
    if "image" in request.files or request.form:
        return {}
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def read_image() -> np.ndarray:
    raw = b""
    if "image" in request.files:
        raw = request.files["image"].read()
    else:
        data_url = read_body().get("image")
        if isinstance(data_url, str):
            try:
                raw = base64.b64decode(data_url.split(",", 1)[-1], validate=True)
            except (binascii.Error, ValueError):
                raise BadRequest("The image data could not be decoded.")
    if not raw:
        raise BadRequest("Send a picture as `image`.")
    try:
        frame = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        frame = None
    if frame is None or min(frame.shape[:2]) < 16:
        raise BadRequest("That file is not a readable picture.")
    return frame


@app.get("/health")
def health():
    return jsonify(status="ok", vision_ready=vision.client is not None)


@app.post("/api/describe")
def describe():
    frame = read_image()
    try:
        return jsonify(text=vision.describe_scene(frame))
    except VisionError:
        found = detect_objects(frame)
        if not found:
            raise
        g.reader = "yolo"
        return jsonify(text=found)


@app.post("/api/ocr")
def read_text():
    text, g.reader = ocr.read_text(read_image())
    return jsonify(text=text)


@app.post("/api/ask")
def ask():
    question = request.form.get("question") or read_body().get("question")
    if not isinstance(question, str) or not question.strip():
        raise BadRequest("Send a question as `question`.")
    return jsonify(text=vision.answer_question(read_image(), question.strip()[:300]))


@app.get("/")
@app.get("/<path:path>")
def web_app(path: str = ""):
    if path.startswith("api/"):
        return jsonify(error="Not found.", code="not_found"), 404
    if path and os.path.isfile(os.path.join(STATIC_DIR, path)):
        return send_from_directory(STATIC_DIR, path)
    if not os.path.isfile(os.path.join(STATIC_DIR, "_shell.html")):
        return "Web app not built. Run `npm run build` in the project root.", 404
    return send_from_directory(STATIC_DIR, "_shell.html")


if __name__ == "__main__":
    # Only reachable from this computer; the dev server forwards requests to it
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
