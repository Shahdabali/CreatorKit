<p align="center">
  <img src="frontend/logo-full.png" alt="CreatorKit Logo" width="320" />
</p>

<p align="center">
  <strong>100% Local, Unlimited AI Creator Studio</strong> — Multi-agent scriptwriting, Manhwa panel narration, offline video analysis, YouTube SEO &amp; humanized Instagram captions.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Ollama-Local%20AI-0f172a" alt="Ollama Local AI" />
  <img src="https://img.shields.io/badge/Whisper-Offline%20STT-6366f1" alt="Whisper" />
  <img src="https://img.shields.io/badge/License-MIT-10b981" alt="MIT License" />
</p>

---

## Why CreatorKit?

Most AI creator tools charge monthly subscriptions, throttle usage, and send your videos to the cloud. **CreatorKit** runs completely on your own PC with **zero API keys, zero usage limits, and full privacy**.

## Features

### 1. Script Studio (Any Niche)
- 3-agent local pipeline: **Hook & Angle Strategist → Retention Scriptwriter → Humanizer & Retention Editor**.
- Built-in anti-AI-slop rules so scripts sound naturally spoken, not robotic.
- Generates 3 hook options, full retention-structured script with visual/B-roll cues, title ideas, edit notes, and Retention Score.
- One-click **Copy** and **Export `.md`**.

### 2. Manhwa Scripts (Panel Video Narration Studio)
- Enter any **Manhwa title** (plus optional focus/arc or a sample of your own narration) to generate hook-first panel edit scripts.
- **9 Narration Types:**
  - `"Our Boy"` Recap (fast, continuous plot-explaining style)
  - Mystery & Twist Narrator
  - Cold Aura / Badass Narrator
  - Emotional / Heart-Wrenching
  - Funny / Unhinged Comedy
  - Fast Lore & Power Breakdown
  - 1st Person POV (`"I…"`)
  - 2nd Person POV (`"You…"`)
  - 3rd Person POV (`"He / She…"`)
- **Duration-Matched Clean Voiceover:** Strictly sizes word count to your chosen duration (`20–30s`, `30–45s`, `45–60s`, `60–90s`, `2–3 min`) for instant TTS / teleprompter copy.
- **3 Distinct Full VO Script Variants** opening with different hook angles, plus beat-by-beat **Panel & SFX** cues, seamless loop line, titles, and humanized IG caption + hashtags.

### 3. Local Video Analyzer, YouTube SEO & Instagram Captions
- Offline transcription powered by **`faster-whisper`** with searchable timestamped transcript.
- Local **FFmpeg/FFprobe + OpenCV** analysis: duration, resolution, speaking pace (WPM), silence ratio, scene cuts/min, visual energy, and keyframe storyboard extraction.
- Optional **local Vision model** pass to inspect your opening hook frame and storyboard visually.
- Generates:
  - **Retention Audit** with timestamped fixes
  - **YouTube SEO Suite** (5 CTR titles, description with real timestamped chapters, tags, thumbnail concepts, pinned comment)
  - **Instagram Captions Suite** (3 humanized styles with mobile line breaks + tiered hashtags)

### 4. Local Library & Setup UI
- Saves scripts, manhwa packs, and video analyses locally in `data/projects/` (gitignored).
- Supports **Ollama** and **LM Studio / any OpenAI-compatible local server**.
- Bright, animated studio UI with zero frontend build step required.

---

## Requirements

- **Python 3.10+**
- **FFmpeg & FFprobe** on your `PATH`
- **Ollama** (recommended) or LM Studio / OpenAI-compatible local server
- **Recommended RAM:** 8 GB (for `llama3.2:3b`) or 16 GB (for `qwen2.5:7b`)

---

## Quick Start

### 1. Clone & install Python dependencies
```bash
git clone https://github.com/<your-username>/creatorkit.git
cd creatorkit
pip install -r requirements.txt
```

### 2. Install Ollama & pull a local model
```powershell
# Windows
winget install Ollama.Ollama

# Pull recommended model
ollama pull qwen2.5:7b

# Optional faster/lighter model
ollama pull llama3.2:3b

# Optional vision model for video keyframe inspection
ollama pull llava:7b
```

### 3. Launch CreatorKit
- **Windows (1-click):** Double-click `start.bat` (or run `.\start.ps1`).
- **macOS / Linux / Manual:**
  ```bash
  python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --reload
  ```
- Open **http://localhost:8765** in your browser.

---

## Project Structure

```text
creatorkit/
├── backend/
│   ├── __init__.py
│   ├── agents.py           # Multi-agent pipelines (Script, Manhwa, Video SEO)
│   ├── config.py           # Local paths & persistent settings
│   ├── llm_client.py       # Unified Ollama / OpenAI-compatible local client
│   ├── main.py             # FastAPI endpoints & static asset serving
│   ├── storage.py          # Local JSON project library
│   └── video_analyzer.py   # FFmpeg, OpenCV & faster-whisper local analyzer
├── frontend/
│   ├── index.html          # Single-page studio UI
│   ├── styles.css          # Brand theme & motion UI styles
│   ├── app.js              # Interactive studio logic
│   ├── logo-full.png       # CreatorKit logo lockup
│   ├── logo-icon.png       # Favicon mark
│   └── bg-studio.jpg       # Custom local studio background
├── .github/workflows/ci.yml
├── CONTRIBUTING.md
├── LICENSE
├── requirements.txt
├── start.bat
├── start.ps1
└── README.md
```

---

## Privacy & Limits

Because both the LLM (Ollama / LM Studio) and video pipeline (FFmpeg / OpenCV / `faster-whisper`) run directly on your machine:
- No API keys or subscriptions required
- No rate limits or monthly quotas
- No videos or scripts leave your PC

Practical limits are strictly your local hardware (RAM, CPU/GPU speed, disk space) and the model's context window.

---

## License

Released under the [MIT License](LICENSE).
