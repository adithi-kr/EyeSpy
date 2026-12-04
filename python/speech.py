"""Text-to-speech and speech recognition wrappers."""

from __future__ import annotations

import shutil
import subprocess
from typing import Optional

_engine = None

# Female voices to try, best first (macOS / Windows / Linux espeak).
FEMALE_VOICES = ("Ava", "Zoe", "Samantha", "Allison", "Serena", "Karen", "Moira", "Zira", "Aria", "Jenny")


def _pick_female_voice(engine) -> None:
    try:
        voices = engine.getProperty("voices") or []
    except Exception:
        return
    for wanted in FEMALE_VOICES:
        for v in voices:
            if wanted.lower() in (v.name or "").lower():
                engine.setProperty("voice", v.id)
                return
    for v in voices:
        if "female" in (getattr(v, "gender", "") or "").lower() or "female" in (v.name or "").lower():
            engine.setProperty("voice", v.id)
            return


def speak(text: str) -> None:
    """Speak text aloud. Uses pyttsx3, falls back to macOS `say` / `espeak`."""
    global _engine
    if not text:
        return
    try:
        import pyttsx3

        if _engine is None:
            _engine = pyttsx3.init()
            _engine.setProperty("rate", 180)
            _pick_female_voice(_engine)
        _engine.say(text)
        _engine.runAndWait()
        return
    except Exception:
        pass
    if shutil.which("say"):
        subprocess.run(["say", "-v", "Samantha", text], check=False)
        return
    if shutil.which("espeak"):
        subprocess.run(["espeak", "-v", "en-us+f3", text], check=False)
        return
    print(f"[speech] {text}")


def listen(timeout: float = 5.0, phrase_time_limit: float = 8.0) -> Optional[str]:
    """Record one utterance from the microphone and return the transcript."""
    try:
        import speech_recognition as sr
    except ImportError:
        print("[speech] SpeechRecognition is not installed.")
        return None

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    except Exception as exc:  # no mic, PyAudio missing, or timeout
        print(f"[speech] Could not record audio: {exc}")
        return None

    try:
        return recognizer.recognize_google(audio)
    except Exception:
        return None
