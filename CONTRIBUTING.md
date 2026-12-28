# Contributing to CreatorKit

Thanks for your interest in improving **CreatorKit**!

## Local Development Setup

1. Clone the repository and enter the project folder.
2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
3. Install [FFmpeg](https://ffmpeg.org/) and [Ollama](https://ollama.com/), then pull a local model:
   ```bash
   ollama pull qwen2.5:7b
   ```
4. Start the app:
   ```bash
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --reload
   ```

## Before Opening a Pull Request

- Check Python syntax:
  ```bash
  python -m compileall -q backend
  ```
- Check frontend JavaScript syntax:
  ```bash
  node --check frontend/app.js
  ```
- Make sure local runtime files under `data/` are **not** committed (already excluded by `.gitignore`).
