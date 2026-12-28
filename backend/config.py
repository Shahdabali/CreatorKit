from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROJECTS_DIR = DATA_DIR / "projects"
UPLOADS_DIR = DATA_DIR / "uploads"
KEYFRAMES_DIR = DATA_DIR / "keyframes"
SETTINGS_FILE = DATA_DIR / "settings.json"
FRONTEND_DIR = ROOT_DIR / "frontend"

for _d in (DATA_DIR, PROJECTS_DIR, UPLOADS_DIR, KEYFRAMES_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULT_SETTINGS: dict[str, Any] = {
    "provider": "ollama",  # "ollama" or "openai_compatible"
    "ollama_url": "http://localhost:11434",
    "openai_url": "http://localhost:1234/v1",
    "openai_api_key": "local",
    "model": "",
    "vision_model": "",
    "whisper_model": "base",
    "temperature": 0.78,
    "max_keyframes": 6,
    "default_humanize_level": "strong",
}


def load_settings() -> dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_SETTINGS)
            merged.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
            return merged
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


def save_settings(updates: dict[str, Any]) -> dict[str, Any]:
    current = load_settings()
    for key, value in updates.items():
        if key in DEFAULT_SETTINGS:
            current[key] = value
    SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg"}
