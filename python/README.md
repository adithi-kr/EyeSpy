# EYESPY — Python backend

Flask API used by the EYESPY web app, plus a standalone camera assistant.
Built with OpenCV, Tesseract, SpeechRecognition, pyttsx3 and Google Gemini.

## Setup

```bash
cd python
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt

# Tesseract OCR engine (needed by pytesseract)
#   macOS:   brew install tesseract
#   Ubuntu:  sudo apt install tesseract-ocr
#   Windows: https://github.com/UB-Mannheim/tesseract/wiki

# Create python/.env with your Gemini key (https://aistudio.google.com/apikey):
#   GEMINI_API_KEY=your-key
#   AI_MODEL=gemini-flash-latest     # optional; busy models fall back automatically
# Tesseract is optional — if it's missing, text reading falls back to Gemini.
# optional local detection: python -m pip install ultralytics
```

## 1. Standalone assistant (camera + voice, no server)

```bash
python assistant.py
```

Keys: `d` describe scene · `r` read text aloud · `a` ask a question by voice ·
`v` continuous voice mode ("what is in front of me?", "read this") · `q` quit.
Everything is spoken aloud through your speakers.

## 2. Flask backend

```bash
python app.py           # http://localhost:5000
SPEAK_ON_SERVER=1 python app.py   # also speak replies on the server machine
```

| Endpoint | Body | Returns |
| --- | --- | --- |
| `POST /api/describe` | `image` file or `{"image": "data:image/jpeg;base64,..."}` | `{"text": "A person is standing near a staircase..."}` |
| `POST /api/ocr` | same | `{"text": "Exit sign detected. EXIT"}` |
| `POST /api/ask` | image + `question` | `{"text": "..."}` |
| `POST /api/voice-ask` | image (question recorded from server mic) | `{"question": "...", "text": "..."}` |
| `GET /health` | — | `{"status": "ok"}` |

Example:

```bash
curl -F image=@sign.jpg http://localhost:5000/api/ocr
curl -F image=@street.jpg -F question="Is it safe to cross?" http://localhost:5000/api/ask
```

## Files

- `vision.py` — scene description, sign reading, Tesseract OCR, optional YOLOv8 detection
- `speech.py` — text-to-speech (pyttsx3 / `say` / `espeak`) and microphone transcription
- `app.py` — Flask API
- `assistant.py` — camera loop with keyboard and voice commands
