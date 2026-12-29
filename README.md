# EyeSpy

[![Tests](https://github.com/adithi-kr/EyeSpy/actions/workflows/tests.yml/badge.svg)](https://github.com/adithi-kr/EyeSpy/actions/workflows/tests.yml)

A talking camera for blind and low-vision users. Point, tap one button, and hear what's there.

<img src="docs/screenshots/reading-text.png" alt="EyeSpy reading a library notice photographed at an angle" width="320">

## Problem statement

Signs, labels and printed pages are everywhere, and most have no accessible version. Camera apps assume the user can see whether the picture is sharp, straight and bright enough, which is exactly what a blind user can't check.

## Objectives

- Read text and describe scenes aloud with as few steps as possible.
- Notice bad pictures for the user, and say what to do.
- Read text on the user's own computer when possible, and measure how well it works.
- Never present a guess as certain, especially about safety.

## Key features

- **Read text aloud** from signs, labels and pages, including tilted, angled and shadowed ones.
- **Describe the scene:** people, objects, obstacles and where they are.
- **Ask by voice** about what the camera sees.
- **Camera guidance:** picks the sharpest of several frames, says "Hold still" or "It's very dark", and warns when an answer may be wrong.
- **Made for non-visual use:** errors are spoken, and the voice can be turned off for screen reader users.

> EyeSpy describes; it does not guide. The AI is told never to say that it is safe to cross or walk, and AI answers can be wrong. It doesn't replace a cane, a guide dog or a person.

## Technology stack

| Layer | Used |
| --- | --- |
| Frontend | React 19, TypeScript, TanStack Start, Vite, Tailwind CSS |
| Voice | Web Speech API (speaking and listening) |
| Backend | Python, Flask, Gunicorn |
| Computer vision | OpenCV, Tesseract OCR |
| AI | Google Gemini |
| Testing | pytest, Node test runner, ESLint, GitHub Actions |
| Deployment | Dockerfile and Render blueprint |

## System architecture

```mermaid
flowchart LR
    C[Camera frames] --> Q[Sharpness and<br/>brightness check]
    Q -->|best frame| API[Flask API<br/>request limits]
    API -->|read text| O[OpenCV: straighten,<br/>remove shadows]
    O --> T[Tesseract]
    T -->|sure| S[Spoken answer]
    T -->|unsure| G[Gemini]
    API -->|describe, ask| G
    G --> S
```

- **Sharpness** is edge steepness: the jump between two neighbouring pixels, compared with the whole change nearby. Variance of the Laplacian was tried first, but it rated blurry pages above sharp rooms.
- **Reading** finds the page's corners and undoes the camera angle, levels the lines, evens out shadows, then runs Tesseract until a reading is good enough.
- **Slow AI:** one 25-second limit covers all Gemini models tried, and a model that failed is skipped for a minute.
- **API protection:** only the app's own page may use it, at most 15 times a minute per visitor and 100 in total. Logs never contain pictures, questions or answers.

## Folder structure

```
src/
  routes/index.tsx        the app's page
  lib/                    camera, frame quality, speech, API calls
python/
  app.py  limits.py       API, request checks and limits
  ocr.py                  straightening and text reading
  vision.py  errors.py    Gemini with fallback models; typed errors
  detect.py               optional YOLO detection when Gemini can't be reached
  evaluate.py             accuracy test
  assistant.py speech.py  separate camera assistant for this computer
  tests/                  69 tests
Dockerfile  render.yaml   deployment
```

## Database design

Not applicable. EyeSpy has no database and doesn't save pictures, questions or answers. Pictures that need Gemini are sent to Google.

## Installation

Requires Node.js 22.18+, Python 3.12+, and preferably [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html). Without Tesseract, Gemini reads all text.

```bash
git clone https://github.com/adithi-kr/EyeSpy.git
cd EyeSpy
npm install
python3 -m pip install -r python/requirements.txt
brew install tesseract                # macOS; Ubuntu: sudo apt install tesseract-ocr
```

## Local setup

```bash
cp python/.env.example python/.env
```

Open `python/.env` and add a [Gemini API key](https://aistudio.google.com/apikey) as `GEMINI_API_KEY`.

`AI_MODEL` and `AI_FALLBACK_MODELS` are optional; see [python/README.md](python/README.md).

## Run the app

In two terminals:

```bash
cd python && python3 app.py           # http://127.0.0.1:5000
npm run dev                           # http://localhost:5173
```

Open http://localhost:5173 in Chrome and allow the camera and microphone.

**Deploy:** `Dockerfile` and `render.yaml` run everything as one service on [Render](https://render.com). Choose **New > Blueprint**, pick the repository and enter `GEMINI_API_KEY`.

**API:** `POST /api/describe`, `/api/ocr` and `/api/ask` take an `image` (file or data URL), and `/api/ask` also takes a `question`. They return `{"text": "..."}`, or `{"error": "...", "code": "..."}`. `GET /health` shows the status.

## Screenshots

| Reading text | Describing a scene | Asking by voice |
| --- | --- | --- |
| Shown at the top | _To be added: `docs/screenshots/describe.png`_ | _To be added: `docs/screenshots/ask.png`_ |

The notice in the picture is made up; the text was read by the app.

## Testing

```bash
npm test && npm run typecheck && npm run lint
python3 -m pip install -r python/requirements-dev.txt
cd python && python3 -m pytest
```

The tests never call Gemini. They also run on GitHub after every push.

### Reading accuracy

Measured with Tesseract only (no Gemini) on a public [OCR test set](https://github.com/prometheus-maker/ocr-testset):

| Pictures | Reader | Words found | Words right |
| --- | --- | --- | --- |
| 40 photos of receipts | first version | 39.8% | 85.3% |
| 40 photos of receipts | **now** | **58.0%** | 83.4% |
| 50 document pages | first version | 91.4% | 94.4% |
| 50 document pages | **now** | 88.9% | 95.3% |

*Words found* is the share of the text that was read. *Words right* is the share of the words read out that are really there. The receipts are hard on purpose: crumpled, tilted and partly blurred. The settings were chosen on the other 40 receipts in the set, so these 40 are a fair test. Clean document pages got slightly worse at finding words, because unsure words are now left out. In the app, Gemini also reads pictures that Tesseract is unsure about; that isn't counted here.

To repeat it on all 80 receipts:

```bash
git clone --depth 1 https://github.com/prometheus-maker/ocr-testset
python3 python/evaluate.py ocr-testset/receipts
```

To test your own photos, put them in a folder with a `labels.csv` (`file,kind,text`) and run the same command. Add `--gemini` to test exactly what the app does.

Receipts: [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) by NAVER Clova, CC BY 4.0. Documents: DocLayNet by IBM Research, CDLA-Permissive-1.0.

## Future enhancements

- Measuring the full app, including Gemini, on the same pictures
- Reading Hindi and Kannada text (Tesseract and the voice are set up for English only)
- Testing with blind and low-vision users
- Turning on the phone's light automatically when it is dark

## Author and contributing

Built by **Adithi K R**, Computer Science student at New Horizon College of Engineering, Bangalore. GitHub: [@adithi-kr](https://github.com/adithi-kr)

Bug reports and suggestions are welcome as [issues](https://github.com/adithi-kr/EyeSpy/issues). For a code change, open an issue first, keep the pull request to one topic, and make sure every command under *Testing* passes. To report a security problem, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
