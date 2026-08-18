"""EyeSpeak local assistant: OpenCV camera + vision model + OCR + speech.

Fully offline-friendly loop that runs on the user's own machine.

Keys (window focused) or spoken commands:
  d / "what is in front of me"  -> describe the scene
  r / "read this"               -> read text aloud (Tesseract)
  a                             -> ask a question with your voice
  v                             -> toggle continuous voice-command mode
  q / Esc                       -> quit

Run:  python assistant.py            (add --camera 1 for a second camera)
"""

from __future__ import annotations

import argparse
import threading

import cv2

import vision
from speech import listen, speak

DESCRIBE_WORDS = ("front", "see", "describe", "around", "what is this")
READ_WORDS = ("read", "text", "sign", "book", "document", "label")
QUIT_WORDS = ("stop", "quit", "exit", "goodbye")


def handle(frame, action: str, question: str | None = None) -> str:
    try:
        if action == "describe":
            return vision.describe_scene(vision.encode_jpeg(frame))
        if action == "read":
            text = vision.read_text(frame)
            if text == vision.NO_TEXT:
                text = vision.describe_sign(vision.encode_jpeg(frame))
            return text
        if action == "ask" and question:
            return vision.answer_question(vision.encode_jpeg(frame), question)
    except vision.VisionError as exc:
        fallback = vision.detect_objects(frame) if action == "describe" else None
        return fallback or str(exc)
    return "I didn't understand that request."


def main() -> None:
    parser = argparse.ArgumentParser(description="EyeSpeak local assistant")
    parser.add_argument("--camera", type=int, default=0, help="camera index")
    parser.add_argument("--no-window", action="store_true", help="run headless")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        speak("I can't open the camera.")
        raise SystemExit("Camera unavailable.")

    speak("EyeSpeak ready. Press D to describe, R to read text, A to ask a question.")
    voice_mode = False
    pending: list[tuple[str, str | None]] = []
    lock = threading.Lock()

    def voice_worker() -> None:
        while voice_mode:
            heard = listen()
            if not heard:
                continue
            low = heard.lower()
            if any(w in low for w in QUIT_WORDS):
                with lock:
                    pending.append(("quit", None))
                return
            if any(w in low for w in READ_WORDS):
                with lock:
                    pending.append(("read", None))
            elif any(w in low for w in DESCRIBE_WORDS):
                with lock:
                    pending.append(("describe", None))
            else:
                with lock:
                    pending.append(("ask", heard))

    while True:
        ok, frame = cap.read()
        if not ok:
            speak("Lost the camera feed.")
            break

        if not args.no_window:
            cv2.imshow("EyeSpeak (d=describe r=read a=ask v=voice q=quit)", frame)
            key = cv2.waitKey(1) & 0xFF
        else:
            key = 255

        action: str | None = None
        question: str | None = None
        with lock:
            if pending:
                action, question = pending.pop(0)

        if key in (ord("q"), 27):
            break
        if key == ord("d"):
            action = "describe"
        elif key == ord("r"):
            action = "read"
        elif key == ord("a"):
            speak("What would you like to know?")
            question = listen()
            action = "ask" if question else None
            if not question:
                speak("Didn't catch that.")
        elif key == ord("v"):
            voice_mode = not voice_mode
            speak("Voice mode on. Just ask." if voice_mode else "Voice mode off.")
            if voice_mode:
                threading.Thread(target=voice_worker, daemon=True).start()

        if action == "quit":
            break
        if action:
            speak("One moment." if action != "read" else "Reading text.")
            answer = handle(frame, action, question)
            print(f"> {answer}")
            speak(answer)

    cap.release()
    cv2.destroyAllWindows()
    speak("Goodbye.")


if __name__ == "__main__":
    main()
