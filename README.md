# EYESPY

A talking camera for blind and low-vision users. Point your camera, tap a button, and hear what's there.

- **Describe** the scene: objects, people, obstacles, and where they are
- **Read text aloud** from signs, books, and documents
- **Ask questions by voice** about what the camera sees

Built with React + TanStack Start (frontend) and Python + Flask, OpenCV, Tesseract, and Google Gemini (backend).

## Setup

Requires Node.js 18+ and Python 3.10+.

```bash
npm install
python3 -m pip install -r python/requirements.txt
```

Create `python/.env` with your [Gemini API key](https://aistudio.google.com/apikey):

```
GEMINI_API_KEY=your-key
```

Optional: `brew install tesseract` for faster local OCR. Without it, Gemini is used instead.

## Run

In two terminals:

```bash
cd python && python3 app.py   # backend → http://127.0.0.1:5000
npm run dev                   # app     → http://localhost:5173
```

Open http://localhost:5173 in Chrome and allow camera and microphone access.

## Deploy to Render

The repo includes a `Dockerfile` and `render.yaml`, so the whole app runs as one free Render service.

1. On [render.com](https://render.com), click **New → Blueprint** and pick this repo.
2. Paste your `GEMINI_API_KEY` when asked, then click **Apply**.
3. Open the `eyespy.onrender.com` link once the build finishes (about 5–10 minutes).

The free plan sleeps when idle, so the first request after a break can take up to a minute.

## API

| Endpoint | Input | Returns |
| --- | --- | --- |
| `POST /api/describe` | `image` | scene description |
| `POST /api/ocr` | `image` | text found in the image |
| `POST /api/ask` | `image` + `question` | answer |
| `GET /health` | — | status |

The backend also includes a standalone camera assistant (`python3 python/assistant.py`). See [python/README.md](python/README.md).
