# See & Say

See & Say is an AI-powered accessibility assistant designed to help visually impaired and low-vision users understand their surroundings through a camera and voice interaction.

## Features

- 📷 **Scene Understanding**
  - Analyzes the camera view and describes the user's surroundings.
  - Identifies important objects, people, obstacles, stairs, doors, and vehicles.
  - Provides positional information such as left, right, and ahead.

- OCR / Text Reading
  - Reads text from signs, books, documents, and other visual content.
  - Uses Tesseract OCR with AI-based fallback for difficult-to-read text.

- 🎤Voice Questions
  - Users can ask questions about what the camera sees.
  - Uses browser-based speech recognition.

- 🔊 Voice Responses
  - AI-generated descriptions and answers can be spoken aloud using the browser's Speech Synthesis API.

- 🎯 Object Detection
  - Optional YOLO-based object detection identifies objects and their approximate positions.

## Tech Stack

### Frontend

- React
- TypeScript
- TanStack Start
- TanStack Router
- Tailwind CSS
- Web Speech API

### Backend

- Python
- Flask
- OpenCV
- Tesseract OCR
- YOLO
- Google Gemini Vision

## Architecture

```text
Camera / Microphone
        ↓
React Frontend
        ↓
TanStack Server Function
        ↓
Flask REST API
        ↓
Vision Processing
   ┌────┼─────┐
   ↓    ↓     ↓
Gemini OCR   YOLO
   └────┼─────┘
        ↓
   AI Response
        ↓
Browser Speech + UI