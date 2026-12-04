"""Flask backend for EYESPY.

Endpoints (all accept a JPEG/PNG upload as `image`, or JSON `{"image": "<data URL>"}`):

  POST /api/describe   -> scene description  (vision model + optional YOLO)
  POST /api/ocr        -> text read from the image (Tesseract, model fallback)
  POST /api/ask        -> answer a question; question from form/JSON field `question`
  POST /api/voice-ask  -> same as /ask but records the question from the server mic
  GET  /health
  GET  /*              -> the built web app (dist/client), if present

Run:  python app.py       (http://localhost:5000)
"""

from __future__ import annotations

import base64
import binascii
import os
from typing import Optional, Tuple

import cv2
import numpy as np
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

load_dotenv()

import vision  # noqa: E402  (needs env loaded first)
from speech import listen, speak  # noqa: E402


# Built web app (npm run build). Served by Flask in production so the whole
# app runs as a single service.
STATIC_DIR = os.environ.get(
    "STATIC_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dist", "client"),
)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB uploads
CORS(app)

SPEAK_ON_SERVER = os.environ.get("SPEAK_ON_SERVER", "0") == "1"


def _frame_from_request() -> Tuple[Optional[np.ndarray], Optional[str]]:
    raw: Optional[bytes] = None
    if "image" in request.files:
        raw = request.files["image"].read()
    else:
        payload = request.get_json(silent=True) or {}
        data_url = payload.get("image")
        if isinstance(data_url, str) and data_url:
            try:
                raw = base64.b64decode(data_url.split(",", 1)[-1])
            except (binascii.Error, ValueError):
                return None, "The image data could not be decoded."
    if not raw:
        return None, "No image was uploaded. Send `image` as a file or a base64 data URL."
    frame = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        return None, "The uploaded file is not a readable image."
    return frame, None


def _reply(text: str):
    if SPEAK_ON_SERVER:
        speak(text)
    return jsonify({"text": text})


@app.get("/health")
def health():
    return jsonify({"status": "ok", "model": vision.MODEL})


@app.post("/api/describe")
def describe():
    frame, error = _frame_from_request()
    if error:
        return jsonify({"error": error}), 400
    try:
        text = vision.describe_scene(vision.encode_jpeg(frame))
    except vision.VisionError as exc:
        detected = vision.detect_objects(frame)
        if detected:
            return _reply(detected)
        return jsonify({"error": str(exc)}), 502
    return _reply(text)


@app.post("/api/ocr")
def ocr():
    frame, error = _frame_from_request()
    if error:
        return jsonify({"error": error}), 400
    text = vision.read_text(frame)
    if text == vision.NO_TEXT:
        try:  # Tesseract missed it (or isn't installed); let the vision model try.
            text = vision.describe_sign(vision.encode_jpeg(frame))
        except vision.VisionError as exc:
            return jsonify({"error": str(exc)}), 502
    return _reply(text)


@app.post("/api/ask")
def ask():
    frame, error = _frame_from_request()
    if error:
        return jsonify({"error": error}), 400
    payload = request.get_json(silent=True) or {}
    question = str(request.form.get("question") or payload.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Include a `question` field."}), 400
    try:
        text = vision.answer_question(vision.encode_jpeg(frame), question)
    except vision.VisionError as exc:
        return jsonify({"error": str(exc)}), 502
    return _reply(text)


@app.post("/api/voice-ask")
def voice_ask():
    frame, error = _frame_from_request()
    if error:
        return jsonify({"error": error}), 400
    question = listen()
    if not question:
        return jsonify({"error": "Didn't catch that. Please try again."}), 400
    try:
        text = vision.answer_question(vision.encode_jpeg(frame), question)
    except vision.VisionError as exc:
        return jsonify({"error": str(exc)}), 502
    if SPEAK_ON_SERVER:
        speak(text)
    return jsonify({"question": question, "text": text})


@app.get("/")
@app.get("/<path:path>")
def web_app(path: str = ""):
    if path and os.path.isfile(os.path.join(STATIC_DIR, path)):
        return send_from_directory(STATIC_DIR, path)
    if path.startswith("api/"):
        return jsonify({"error": "Not found."}), 404
    if not os.path.isfile(os.path.join(STATIC_DIR, "_shell.html")):
        return "Web app not built. Run `npm run build` in the project root.", 404
    return send_from_directory(STATIC_DIR, "_shell.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(
        os.environ.get("PORT", 5000)), debug=False)
