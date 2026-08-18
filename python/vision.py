"""Vision, OCR, and object-detection helpers for See & Say."""

from google.genai import types
from google import genai
import pytesseract
import numpy as np
import cv2
import os

from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------
# Gemini configuration
# ---------------------------------------------------------

MODEL = os.environ.get("AI_MODEL", "gemini-2.5-flash")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if GEMINI_API_KEY:
    client = genai.Client(api_key=GEMINI_API_KEY)
else:
    client = None


# ---------------------------------------------------------
# Prompts
# ---------------------------------------------------------

SCENE_PROMPT = (
    "You are an assistive vision guide for a blind user. "
    "Describe what is in front of them in 1-3 short spoken sentences. "
    "Lead with the most important thing such as people, obstacles, "
    "stairs, doors, vehicles, or traffic. "
    "Use position words like left, right, ahead, and rough distance. "
    "Mention hazards first. No preamble and no markdown."
)

ASK_PROMPT = (
    "You are an assistive vision guide for a blind user. "
    "Answer their question about the image directly and briefly "
    "(1-3 sentences), mentioning positions and hazards when relevant. "
    "If the image does not show the answer, say so. No markdown."
)

SIGN_PROMPT = (
    "You read text aloud for a blind user. "
    "Extract every legible piece of text in reading order, "
    "exactly as written. "
    "If it is a sign, first say what kind of sign it is "
    "(for example, 'Exit sign detected.'). "
    "If there is no text, say 'No readable text found.'"
)


# ---------------------------------------------------------
# Errors
# ---------------------------------------------------------

class VisionError(RuntimeError):
    pass


# ---------------------------------------------------------
# Image helpers
# ---------------------------------------------------------

def encode_jpeg(
    frame: np.ndarray,
    max_width: int = 1024,
    quality: int = 80,
) -> bytes:
    """Convert an OpenCV BGR frame to JPEG bytes."""

    h, w = frame.shape[:2]

    if w > max_width:
        frame = cv2.resize(
            frame,
            (max_width, int(h * max_width / w)),
        )

    ok, buffer = cv2.imencode(
        ".jpg",
        frame,
        [int(cv2.IMWRITE_JPEG_QUALITY), quality],
    )

    if not ok:
        raise VisionError("Could not encode the camera frame.")

    return buffer.tobytes()


# ---------------------------------------------------------
# Gemini vision
# ---------------------------------------------------------

def _get_client():
    """Return the Gemini client or raise a helpful error."""

    if client is None:
        raise VisionError(
            "Gemini is not configured. "
            "Set GEMINI_API_KEY in python/.env."
        )

    return client


def _chat_with_image(
    jpeg: bytes,
    system_prompt: str,
    user_text: str,
) -> str:
    """Send an image and prompt directly to Gemini."""

    gemini = _get_client()

    try:
        response = gemini.models.generate_content(
            model=MODEL,
            contents=[
                types.Part.from_bytes(
                    data=jpeg,
                    mime_type="image/jpeg",
                ),
                user_text,
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
    except Exception as exc:
        raise VisionError(
            f"Vision model request failed: {exc}"
        ) from exc

    text = getattr(response, "text", None)

    if not text or not text.strip():
        raise VisionError("The model returned no description.")

    return text.strip()


def describe_scene(jpeg: bytes) -> str:
    """Describe the current scene."""

    return _chat_with_image(
        jpeg,
        SCENE_PROMPT,
        "What is in front of me?",
    )


def answer_question(
    jpeg: bytes,
    question: str,
) -> str:
    """Answer a question about an image."""

    return _chat_with_image(
        jpeg,
        ASK_PROMPT,
        question,
    )


def describe_sign(jpeg: bytes) -> str:
    """Use Gemini to read text when OCR is unsuccessful."""

    return _chat_with_image(
        jpeg,
        SIGN_PROMPT,
        "Read all the text in this image.",
    )


# ---------------------------------------------------------
# OCR
# ---------------------------------------------------------

NO_TEXT = "No readable text found."


def _ocr_pass(
    image: np.ndarray,
) -> tuple[str, float]:
    """Run Tesseract once and return text + average confidence."""

    data = pytesseract.image_to_data(
        image,
        output_type=pytesseract.Output.DICT,
    )

    words = []
    confidences = []

    for word, confidence in zip(
        data["text"],
        data["conf"],
    ):
        word = word.strip()

        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            continue

        if word and confidence > 0:
            words.append(word)
            confidences.append(confidence)

    if not words:
        return "", 0.0

    return (
        " ".join(words),
        sum(confidences) / len(confidences),
    )


def read_text(
    frame: np.ndarray,
    min_confidence: float = 55.0,
) -> str:
    """Run OCR using several image preprocessing techniques."""

    gray = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY,
    )

    denoised = cv2.bilateralFilter(
        gray,
        7,
        50,
        50,
    )

    candidates = [
        gray,
        denoised,
        cv2.threshold(
            denoised,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )[1],
        cv2.resize(
            gray,
            None,
            fx=2,
            fy=2,
            interpolation=cv2.INTER_CUBIC,
        ),
    ]

    best_text = ""
    best_confidence = 0.0

    for image in candidates:
        text, confidence = _ocr_pass(image)

        if text and confidence > best_confidence:
            best_text = text
            best_confidence = confidence

    if (
        not best_text
        or best_confidence < min_confidence
    ):
        return NO_TEXT

    return best_text


# ---------------------------------------------------------
# YOLO object detection
# ---------------------------------------------------------

_yolo = None


def detect_objects(
    frame: np.ndarray,
    conf: float = 0.4,
) -> Optional[str]:
    """
    Detect objects using YOLOv8.

    Example:
        person ahead, chair on the left.
    """

    global _yolo

    try:
        from ultralytics import YOLO
    except ImportError:
        return None

    if _yolo is None:
        model_path = os.environ.get(
            "YOLO_MODEL",
            "yolov8n.pt",
        )
        _yolo = YOLO(model_path)

    width = frame.shape[1]

    results = _yolo.predict(
        frame,
        conf=conf,
        verbose=False,
    )[0]

    seen: list[str] = []

    for box in results.boxes:
        name = results.names[int(box.cls)]

        x1, _, x2, _ = box.xyxy[0].tolist()

        center_x = (x1 + x2) / 2

        if center_x < width / 3:
            position = "on the left"
        elif center_x > 2 * width / 3:
            position = "on the right"
        else:
            position = "ahead"

        phrase = f"{name} {position}"

        if phrase not in seen:
            seen.append(phrase)

    if not seen:
        return None

    return ", ".join(seen[:5]) + "."
