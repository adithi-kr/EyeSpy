# EYESPY: Python backend

| File | What it does |
| --- | --- |
| `app.py` | Flask API, request checks and limits |
| `ocr.py` | Straightens pages and reads text with Tesseract |
| `vision.py` | Asks Gemini, with fallback models and one time limit |
| `errors.py` | Every known error, with its status and spoken message |
| `limits.py` | Requests per minute |
| `detect.py` | Optional YOLO detection when Gemini can't be reached |
| `evaluate.py` | Measures reading accuracy on your own photos |
| `assistant.py`, `speech.py` | Camera assistant for this computer, without the web app |

## Setup

```bash
cd python
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
```

Settings in `python/.env`:

| Name | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | needed for descriptions, questions and hard-to-read text |
| `AI_MODEL` | first model to try (default `gemini-flash-latest`) |
| `AI_FALLBACK_MODELS` | comma-separated models to try next (default `gemini-flash-latest,gemini-flash-lite-latest,gemini-3.1-flash-lite`) |

## Try the API

```bash
python app.py
curl -F image=@sign.jpg http://localhost:5000/api/ocr
curl -F image=@street.jpg -F question="What color is the car?" http://localhost:5000/api/ask
```

## Camera assistant

```bash
python -m pip install -r requirements-assistant.txt
python assistant.py
```

Keys: `d` describe, `r` read text, `a` ask by voice, `v` continuous voice mode, `q` quit. On a Mac, PyAudio needs `brew install portaudio` first.
