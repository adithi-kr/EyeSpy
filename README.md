# EYESPY

A talking camera for blind and low-vision users. Point your camera, tap a button, and hear what's there.

- **Describe** the scene: objects, people, obstacles, and where they are
- **Read text aloud** from signs, books, and documents
- **Ask questions by voice** about what the camera sees
- **Camera guidance**: picks the sharpest of several frames, says "Hold still" or "It's very dark", and warns if an answer may be wrong

EYESPY describes; it does not guide. It never says that it is safe to cross or walk, and it doesn't replace a cane, a guide dog or a person.

Built with React + TanStack Start (frontend) and Python + Flask, OpenCV, Tesseract, and Google Gemini (backend).

## Setup

Requires Node.js 22.18+ and Python 3.12+.

```bash
npm install
python3 -m pip install -r python/requirements.txt
```

Create `python/.env` with your [Gemini API key](https://aistudio.google.com/apikey):

```
GEMINI_API_KEY=your-key
```

Recommended: `brew install tesseract`. It reads most text on your own computer, faster and without using Gemini. Without it, Gemini reads everything.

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
| `POST /api/describe` | `image` | `{"text": "..."}` |
| `POST /api/ocr` | `image` | `{"text": "..."}` |
| `POST /api/ask` | `image` + `question` | `{"text": "..."}` |
| `GET /health` | - | status |

Send `image` as a file, or as JSON with a data URL. Errors look like `{"error": "...", "code": "busy"}` with status 400, 403, 413, 429, 502, 503 or 504. Only the app's own page can use the API, at most 15 times a minute per visitor and 100 times in total.

## How it works

- **Finding blur** (`src/lib/frame-quality.ts`): in a sharp picture, an edge goes from dark to light within a pixel or two. For the strongest edges, the app compares the jump between two neighbouring pixels with the whole change nearby. Variance of the Laplacian was tried first, but it rated blurry pages above sharp rooms.
- **Reading a page** (`python/ocr.py`): find the four corners of the page and undo the camera angle, turn it until its lines are level, even out shadows, then run Tesseract. It stops at the first good reading. Lines and columns stay in order. If Tesseract is unsure, Gemini reads the page too.
- **Slow or busy Gemini** (`python/vision.py`): one 25 second limit covers all models tried, and a model that failed is skipped for a minute.
- **Logs** hold the endpoint, status and time, never the picture, question or answer.

## Tests

```bash
npm test
python3 -m pip install -r python/requirements-dev.txt
cd python && python3 -m pytest
```

## Measure the accuracy on your own photos

Put photos in a folder with a `labels.csv` (`file,kind,text`), then run `python3 python/evaluate.py your-folder`. It prints the share of words read correctly and the time taken, and saves `report.html`. Add `--gemini` to test exactly what the app does.

The backend also includes a camera assistant for your computer (`python3 python/assistant.py`). See [python/README.md](python/README.md).
