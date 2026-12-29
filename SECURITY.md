# Security

## Reporting a problem

Please don't put the details of a security problem in a public issue. Open an [issue](https://github.com/adithi-kr/EyeSpy/issues) that only says you found one, and I will reply with a private way to send the details.

Useful details: what someone could do with it, the steps to repeat it, and the commit you tested.

Only the latest version on `main` gets fixes. This is a student project, so replies may take a few days.

## What the project does

- The server refuses requests sent from other websites.
- Describing a scene and answering a question send the photo to Google Gemini. Text is read by Tesseract on the server first, and the photo goes to Gemini only when that result is unsure.
- Photos, questions and answers are not saved.
- `python/.env` stays out of the repository.
