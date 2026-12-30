from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
import json
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.agents import (
    analyze_voiceover_script,
    generate_web_novel_seo,
    make_caption_chunks,
    plan_web_novel_outline,
    run_manhwa_assistant_chat,
    run_manhwa_script_pipeline,
    run_script_pipeline,
    run_video_seo_pipeline,
    smooth_manhwa_narration,
    write_web_novel_chapter,
)
from backend.config import (
    ALLOWED_VIDEO_EXTENSIONS,
    FRONTEND_DIR,
    KEYFRAMES_DIR,
    UPLOADS_DIR,
    load_settings,
    save_settings,
)
from backend.llm_client import LocalLLMClient, LocalLLMError
from backend.storage import delete_project, get_project, list_projects, save_project
from backend.video_analyzer import (
    analyze_visuals_and_extract_keyframes,
    compute_retention_baseline_score,
    compute_silence_metrics,
    extract_audio_wav,
    extract_metadata,
    transcribe_audio_local,
)

app = FastAPI(title="CreatorKit", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request: Any, call_next: Any) -> Any:
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


class ScriptRequest(BaseModel):
    niche: str
    topic: str
    platform: str = "YouTube Long-Form"
    duration: str = "60 seconds"
    tone: str = "Conversational & Punchy"
    audience: str = "General curious viewers"
    key_points: str = ""
    cta_goal: str = "Follow / Subscribe for more"
    use_multi_agent: bool = True


class ManhwaScriptRequest(BaseModel):
    manhwa_name: str
    focus_arc: str = ""
    platform: str = "YouTube Shorts / Reels (Panel Edit)"
    duration: str = "20–30 seconds"
    style: str = "Red Spine Clean VO (Your Real Videos)"
    language: str = "English"
    sample_style: str = ""
    use_multi_agent: bool = True
    generate_variants: bool = True


class ManhwaSmoothRequest(BaseModel):
    raw_script: str
    style: str = "Our Boy Recap Narrator (Signature Style)"
    language: str = "English"


class WebNovelRequest(BaseModel):
    novel_name: str
    focus_arc: str = ""
    duration_minutes: int = 15
    style: str = "Our Boy Recap Narrator (Signature Style)"
    language: str = "English"
    sample_style: str = ""
    target_wpm: int = 150
    include_seo: bool = True


class VoiceoverAnalyzeRequest(BaseModel):
    text: str
    target_wpm: int = 150


class AssistantChatRequest(BaseModel):
    messages: list[dict[str, str]]
    context: dict[str, Any] | None = None


class SettingsUpdate(BaseModel):
    provider: str | None = None
    ollama_url: str | None = None
    openai_url: str | None = None
    openai_api_key: str | None = None
    model: str | None = None
    vision_model: str | None = None
    whisper_model: str | None = None
    temperature: float | None = None
    max_keyframes: int | None = None


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "app": "CreatorKit", "unlimited_local": True}


@app.get("/api/settings")
async def get_settings_route() -> dict[str, Any]:
    return load_settings()


@app.post("/api/settings")
async def update_settings_route(payload: SettingsUpdate) -> dict[str, Any]:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    saved = save_settings(updates)
    status = await LocalLLMClient(saved).check_status()
    return {"settings": saved, "status": status}


@app.get("/api/status")
async def llm_status() -> dict[str, Any]:
    settings = load_settings()
    status = await LocalLLMClient(settings).check_status()
    return {
        "llm": status,
        "whisper_available": _check_whisper(),
        "settings": settings,
    }


def _check_whisper() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


@app.post("/api/scripts/generate")
async def generate_script(req: ScriptRequest) -> dict[str, Any]:
    if not req.niche.strip() or not req.topic.strip():
        raise HTTPException(status_code=400, detail="Both niche and topic are required.")

    client = LocalLLMClient(load_settings())
    try:
        result = await run_script_pipeline(client, req.model_dump())
    except LocalLLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Script pipeline failed: {exc}") from exc

    title = f"{req.niche.strip()}: {req.topic.strip()}"[:90]
    record = save_project("script", title, result)
    return record


@app.post("/api/manhwa/generate")
async def generate_manhwa_script(req: ManhwaScriptRequest) -> dict[str, Any]:
    if not req.manhwa_name.strip():
        raise HTTPException(status_code=400, detail="Please enter a manhwa name.")

    client = LocalLLMClient(load_settings())
    try:
        result = await run_manhwa_script_pipeline(client, req.model_dump())
    except LocalLLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Manhwa script pipeline failed: {exc}") from exc

    title = f"Manhwa: {req.manhwa_name.strip()}"[:90]
    record = save_project("manhwa_script", title, result)
    return record


@app.post("/api/manhwa/smooth")
async def smooth_manhwa_script(req: ManhwaSmoothRequest) -> dict[str, Any]:
    if not req.raw_script.strip():
        raise HTTPException(status_code=400, detail="Please provide a script to smooth.")

    client = LocalLLMClient(load_settings())
    try:
        return await smooth_manhwa_narration(
            client,
            raw_script=req.raw_script,
            style=req.style,
            language=req.language,
        )
    except LocalLLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Smooth flow rewrite failed: {exc}") from exc


@app.post("/api/voiceover/analyze")
async def analyze_voiceover_route(req: VoiceoverAnalyzeRequest) -> dict[str, Any]:
    return {
        "audit": analyze_voiceover_script(req.text, target_wpm=req.target_wpm),
        "caption_chunks": make_caption_chunks(req.text, words_per_line=5),
    }


@app.post("/api/assistant/chat")
async def assistant_chat_route(req: AssistantChatRequest) -> dict[str, Any]:
    if not req.messages:
        raise HTTPException(status_code=400, detail="Please send a message.")
    client = LocalLLMClient(load_settings())
    try:
        return await run_manhwa_assistant_chat(
            client,
            messages=req.messages,
            context=req.context,
        )
    except LocalLLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI Bot failed: {exc}") from exc


@app.post("/api/webnovel/stream")
async def stream_web_novel(req: WebNovelRequest) -> StreamingResponse:
    if not req.novel_name.strip():
        raise HTTPException(status_code=400, detail="Please enter a web novel name.")

    def sse(event: str, data: dict[str, Any]) -> str:
        return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    async def generator():
        client = LocalLLMClient(load_settings())
        try:
            yield sse("status", {"message": f"Planning {req.duration_minutes}-minute arc for {req.novel_name}..."})
            plan = await plan_web_novel_outline(
                client,
                novel_name=req.novel_name.strip(),
                focus_arc=req.focus_arc.strip(),
                duration_minutes=req.duration_minutes,
                style=req.style,
                language=req.language,
                sample_style=req.sample_style.strip(),
                target_wpm=req.target_wpm,
            )
            yield sse("plan", plan)

            model = plan["model_used"]
            completed_chapters: list[dict[str, Any]] = []
            prev_tail = ""

            for ch in plan["chapters"]:
                yield sse("chapter_start", {
                    "number": ch["number"],
                    "total": plan["chapter_count"],
                    "title": ch["title"],
                })
                written = await write_web_novel_chapter(
                    client,
                    model=model,
                    novel_name=req.novel_name.strip(),
                    style=req.style,
                    language=req.language,
                    sample_style=req.sample_style.strip(),
                    chapter=ch,
                    total_chapters=plan["chapter_count"],
                    target_words=plan["words_per_chapter"],
                    video_hook=plan["video_hook"],
                    previous_tail=prev_tail,
                    target_wpm=req.target_wpm,
                )
                completed_chapters.append(written)
                prev_tail = written["text"][-700:]
                yield sse("chapter_done", written)

            youtube_seo = None
            if req.include_seo:
                yield sse("status", {"message": "Generating YouTube SEO & timestamped chapters..."})
                try:
                    youtube_seo = await generate_web_novel_seo(
                        client,
                        model=model,
                        novel_name=req.novel_name.strip(),
                        duration_minutes=req.duration_minutes,
                        premise=plan["premise"],
                        chapters=completed_chapters,
                    )
                    yield sse("seo_done", youtube_seo)
                except Exception as exc:
                    yield sse("status", {"message": f"YT SEO skipped: {exc}"})

            full_script = "\n\n".join(c["text"] for c in completed_chapters if c.get("text"))
            total_words = sum(c.get("word_count", 0) for c in completed_chapters)
            vo_audit = analyze_voiceover_script(full_script, target_wpm=req.target_wpm)
            payload = {
                "model_used": model,
                "novel_name": req.novel_name.strip(),
                "duration_minutes": req.duration_minutes,
                "target_wpm": req.target_wpm,
                "total_target_words": plan["total_target_words"],
                "total_words": total_words,
                "estimated_read_time_sec": vo_audit["est_seconds"],
                "vo_audit": vo_audit,
                "caption_chunks": make_caption_chunks(full_script, words_per_line=5),
                "premise": plan["premise"],
                "video_hook": plan["video_hook"],
                "style": req.style,
                "language": req.language,
                "chapters": completed_chapters,
                "full_script": full_script,
                "youtube_seo": youtube_seo,
            }
            record = save_project("web_novel", f"Novel ({req.duration_minutes}m): {req.novel_name.strip()}"[:90], payload)
            yield sse("done", record)
        except LocalLLMError as exc:
            yield sse("error", {"detail": str(exc)})
        except Exception as exc:
            yield sse("error", {"detail": f"Web novel generation failed: {exc}"})

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/videos/analyze")
async def analyze_video(
    file: UploadFile = File(...),
    whisper_model: str = Form("base"),
    niche_hint: str = Form(""),
    tone_hint: str = Form("Human, conversational & high-retention"),
    use_vision: bool = Form(False),
    skip_ai_seo: bool = Form(False),
) -> dict[str, Any]:
    orig_name = file.filename or "video.mp4"
    ext = Path(orig_name).suffix.lower() or ".mp4"
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}",
        )

    project_id = str(uuid.uuid4())[:12]
    safe_name = f"{project_id}{ext}"
    video_path = UPLOADS_DIR / safe_name
    wav_path = UPLOADS_DIR / f"{project_id}.wav"

    try:
        with video_path.open("wb") as out:
            shutil.copyfileobj(file.file, out)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded video: {exc}") from exc
    finally:
        await file.close()

    settings = load_settings()
    max_kf = int(settings.get("max_keyframes", 6))

    try:
        # Run CPU/FFmpeg/OpenCV/Whisper work off the event loop
        metadata = await asyncio.to_thread(extract_metadata, video_path)
        metadata["filename"] = orig_name

        has_wav = False
        silence = {"silence_ratio_pct": 0.0, "longest_pause_seconds": 0.0, "active_speech_ratio_pct": 100.0}
        transcript: dict[str, Any] = {
            "language": "none",
            "language_probability": 0.0,
            "model_used": whisper_model,
            "full_text": "",
            "word_count": 0,
            "segments": [],
        }

        if metadata.get("has_audio", True):
            has_wav = await asyncio.to_thread(extract_audio_wav, video_path, wav_path)
            if has_wav:
                silence = await asyncio.to_thread(compute_silence_metrics, wav_path)
                transcript = await asyncio.to_thread(transcribe_audio_local, wav_path, whisper_model)

        visuals = await asyncio.to_thread(
            analyze_visuals_and_extract_keyframes,
            video_path,
            project_id,
            float(metadata.get("duration_seconds") or 0.0),
            max_kf,
        )

        duration_sec = float(metadata.get("duration_seconds") or 0.0)
        word_count = int(transcript.get("word_count") or 0)
        wpm = round((word_count / (duration_sec / 60.0)), 1) if duration_sec > 0 else 0.0
        has_hook_speech = bool(transcript.get("segments") and transcript["segments"][0].get("start", 99) <= 2.5)

        baseline_score = compute_retention_baseline_score(
            duration_sec,
            wpm,
            float(visuals.get("cuts_per_minute") or 0.0),
            float(silence.get("silence_ratio_pct") or 0.0),
            has_hook_speech,
        )

        ai_result: dict[str, Any] | None = None
        ai_warning: str | None = None

        if not skip_ai_seo:
            client = LocalLLMClient(settings)
            try:
                ai_result = await run_video_seo_pipeline(
                    client,
                    metadata=metadata,
                    transcript=transcript,
                    visuals=visuals,
                    silence=silence,
                    baseline_score=baseline_score,
                    niche_hint=niche_hint,
                    tone_hint=tone_hint,
                    use_vision=use_vision,
                )
            except LocalLLMError as exc:
                ai_warning = str(exc)
            except Exception as exc:
                ai_warning = f"Local AI SEO generation encountered an error: {exc}"

        # Strip server disk path from keyframes before saving/returning
        public_visuals = dict(visuals)
        public_visuals["keyframes"] = [
            {k: v for k, v in kf.items() if k != "path"}
            for kf in (visuals.get("keyframes") or [])
        ]

        data: dict[str, Any] = {
            "metadata": metadata,
            "silence": silence,
            "visuals": public_visuals,
            "transcript": transcript,
            "wpm": wpm,
            "baseline_score": baseline_score,
            "niche_hint": niche_hint,
            "tone_hint": tone_hint,
            "ai_warning": ai_warning,
            "ai": ai_result,
        }

        title = Path(orig_name).stem.replace("_", " ").replace("-", " ")[:90] or "Analyzed Video"
        record = save_project("video_analysis", title, data, project_id=project_id)
        return record
    finally:
        # Clean up large temporary uploaded video & wav to save user disk space
        for tmp in (video_path, wav_path):
            if tmp.exists():
                try:
                    tmp.unlink()
                except Exception:
                    pass


@app.get("/api/keyframes/{project_id}/{filename}")
async def serve_keyframe(project_id: str, filename: str) -> FileResponse:
    safe_pid = "".join(c for c in project_id if c.isalnum() or c in "-_")
    safe_file = Path(filename).name
    target = KEYFRAMES_DIR / safe_pid / safe_file
    if not target.exists():
        raise HTTPException(status_code=404, detail="Keyframe not found")
    return FileResponse(target, media_type="image/jpeg")


@app.get("/api/projects")
async def get_projects(project_type: str | None = None) -> list[dict[str, Any]]:
    return list_projects(project_type)


@app.get("/api/projects/{project_id}")
async def get_project_detail(project_id: str) -> dict[str, Any]:
    record = get_project(project_id)
    if not record:
        raise HTTPException(status_code=404, detail="Project not found")
    return record


@app.delete("/api/projects/{project_id}")
async def remove_project(project_id: str) -> dict[str, Any]:
    ok = delete_project(project_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True, "id": project_id}


# Mount frontend assets & root SPA
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.exception_handler(404)
async def spa_fallback(request: Any, exc: HTTPException) -> Any:
    if request.url.path.startswith("/api/"):
        return JSONResponse(status_code=404, content={"detail": exc.detail})
    return FileResponse(FRONTEND_DIR / "index.html")
