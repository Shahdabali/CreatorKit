from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import PROJECTS_DIR, KEYFRAMES_DIR
import shutil


def _project_path(project_id: str) -> Path:
    safe_id = "".join(c for c in project_id if c.isalnum() or c in "-_")
    return PROJECTS_DIR / f"{safe_id}.json"


def save_project(project_type: str, title: str, data: dict[str, Any], project_id: str | None = None) -> dict[str, Any]:
    pid = project_id or str(uuid.uuid4())[:12]
    now = datetime.now(timezone.utc).isoformat()
    record = {
        "id": pid,
        "type": project_type,  # "script" or "video_analysis"
        "title": title.strip() or f"Untitled {project_type}",
        "created_at": now,
        "updated_at": now,
        "data": data,
    }
    _project_path(pid).write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return record


def list_projects(project_type: str | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in PROJECTS_DIR.glob("*.json"):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
            if project_type and rec.get("type") != project_type:
                continue
            items.append({
                "id": rec.get("id"),
                "type": rec.get("type"),
                "title": rec.get("title"),
                "created_at": rec.get("created_at"),
                "updated_at": rec.get("updated_at"),
                "preview": _build_preview(rec),
            })
        except Exception:
            continue
    items.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
    return items


def _build_preview(rec: dict[str, Any]) -> str:
    data = rec.get("data") or {}
    if rec.get("type") == "script":
        niche = data.get("input", {}).get("niche", "")
        platform = data.get("input", {}).get("platform", "")
        parts = [p for p in (niche, platform) if p]
        return " • ".join(parts) if parts else "Generated script"
    if rec.get("type") == "manhwa_script":
        style = data.get("input", {}).get("style", "")
        angle = data.get("viral_angle", "")
        parts = [p for p in (angle, style) if p]
        return " • ".join(parts) if parts else "Manhwa panel edit script"
    if rec.get("type") == "web_novel":
        mins = data.get("duration_minutes", "")
        wc = data.get("total_words", 0)
        return f"{mins} min • {wc} words" if mins else "Web novel narration"
    if rec.get("type") == "video_analysis":
        meta = data.get("metadata") or {}
        dur = meta.get("duration_formatted", "")
        res = meta.get("resolution", "")
        parts = [p for p in (dur, res) if p]
        return " • ".join(parts) if parts else "Video analysis"
    return ""


def get_project(project_id: str) -> dict[str, Any] | None:
    path = _project_path(project_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def delete_project(project_id: str) -> bool:
    path = _project_path(project_id)
    existed = path.exists()
    if existed:
        path.unlink()
    kf_dir = KEYFRAMES_DIR / "".join(c for c in project_id if c.isalnum() or c in "-_")
    if kf_dir.exists() and kf_dir.is_dir():
        shutil.rmtree(kf_dir, ignore_errors=True)
    return existed
