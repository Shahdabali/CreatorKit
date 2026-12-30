from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from backend.config import KEYFRAMES_DIR

# Cache loaded Whisper models so repeated local runs are fast
_WHISPER_CACHE: dict[str, Any] = {}


def format_timestamp(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def extract_metadata(video_path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not res.stdout.strip():
        return _fallback_metadata_cv2(video_path)

    info = json.loads(res.stdout)
    streams = info.get("streams") or []
    fmt = info.get("format") or {}

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration = float(fmt.get("duration") or (video_stream or {}).get("duration") or 0.0)
    width = int((video_stream or {}).get("width") or 0)
    height = int((video_stream or {}).get("height") or 0)
    fps = 0.0
    if video_stream and video_stream.get("avg_frame_rate"):
        raw_fps = str(video_stream["avg_frame_rate"])
        if "/" in raw_fps:
            num, den = raw_fps.split("/", 1)
            try:
                if float(den) > 0:
                    fps = round(float(num) / float(den), 2)
            except Exception:
                pass

    orientation = "Square"
    if width and height:
        if height > width * 1.05:
            orientation = "Vertical (9:16)"
        elif width > height * 1.05:
            orientation = "Horizontal (16:9)"

    size_mb = round(video_path.stat().st_size / (1024 * 1024), 2)

    return {
        "filename": video_path.name,
        "duration_seconds": round(duration, 2),
        "duration_formatted": format_timestamp(duration),
        "width": width,
        "height": height,
        "resolution": f"{width}x{height}" if width and height else "Unknown",
        "orientation": orientation,
        "fps": fps,
        "has_audio": audio_stream is not None,
        "video_codec": (video_stream or {}).get("codec_name", "unknown"),
        "size_mb": size_mb,
    }


def _fallback_metadata_cv2(video_path: Path) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    duration = (frames / fps) if fps > 0 else 0.0
    return {
        "filename": video_path.name,
        "duration_seconds": round(duration, 2),
        "duration_formatted": format_timestamp(duration),
        "width": width,
        "height": height,
        "resolution": f"{width}x{height}" if width and height else "Unknown",
        "orientation": "Vertical (9:16)" if height > width else "Horizontal (16:9)",
        "fps": round(fps, 2),
        "has_audio": True,
        "video_codec": "unknown",
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
    }


def extract_audio_wav(video_path: Path, wav_path: Path) -> bool:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(wav_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return res.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 1000


def compute_silence_metrics(wav_path: Path, frame_ms: int = 100, silence_rms: float = 280.0) -> dict[str, Any]:
    try:
        with wave.open(str(wav_path), "rb") as wf:
            sample_rate = wf.getframerate()
            total_frames = wf.getnframes()
            raw = wf.readframes(total_frames)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
        if samples.size == 0:
            return {"silence_ratio_pct": 0.0, "longest_pause_seconds": 0.0, "active_speech_ratio_pct": 100.0}

        chunk_size = max(1, int(sample_rate * (frame_ms / 1000.0)))
        num_chunks = len(samples) // chunk_size
        if num_chunks == 0:
            return {"silence_ratio_pct": 0.0, "longest_pause_seconds": 0.0, "active_speech_ratio_pct": 100.0}

        trimmed = samples[: num_chunks * chunk_size].reshape(num_chunks, chunk_size)
        rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
        silent = rms < silence_rms

        silence_ratio = float(np.mean(silent) * 100.0)
        max_run = 0
        run = 0
        for is_sil in silent:
            if is_sil:
                run += 1
                if run > max_run:
                    max_run = run
            else:
                run = 0
        longest_pause = round(max_run * (frame_ms / 1000.0), 2)

        return {
            "silence_ratio_pct": round(silence_ratio, 1),
            "longest_pause_seconds": longest_pause,
            "active_speech_ratio_pct": round(100.0 - silence_ratio, 1),
        }
    except Exception:
        return {"silence_ratio_pct": 0.0, "longest_pause_seconds": 0.0, "active_speech_ratio_pct": 100.0}


def _load_wav_float32(wav_path: Path) -> np.ndarray:
    """Load 16kHz mono PCM16 WAV into float32 numpy array (bypasses PyAV version mismatches)."""
    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return samples


def transcribe_audio_local(wav_path: Path, model_size: str = "base") -> dict[str, Any]:
    from faster_whisper import WhisperModel

    size = model_size if model_size in {"tiny", "base", "small", "medium"} else "base"
    if size not in _WHISPER_CACHE:
        _WHISPER_CACHE[size] = WhisperModel(size, device="cpu", compute_type="int8")

    model = _WHISPER_CACHE[size]
    audio_arr = _load_wav_float32(wav_path)
    segments_iter, info = model.transcribe(audio_arr, beam_size=3, vad_filter=True)

    segments: list[dict[str, Any]] = []
    full_parts: list[str] = []
    for seg in segments_iter:
        text = seg.text.strip()
        if not text:
            continue
        segments.append({
            "start": round(float(seg.start), 2),
            "end": round(float(seg.end), 2),
            "timestamp": format_timestamp(float(seg.start)),
            "text": text,
        })
        full_parts.append(text)

    full_text = " ".join(full_parts).strip()
    word_count = len(full_text.split()) if full_text else 0
    return {
        "language": getattr(info, "language", "unknown"),
        "language_probability": round(float(getattr(info, "language_probability", 0.0)), 2),
        "model_used": size,
        "full_text": full_text,
        "word_count": word_count,
        "segments": segments,
    }


def analyze_visuals_and_extract_keyframes(
    video_path: Path,
    project_id: str,
    duration_seconds: float,
    max_keyframes: int = 6,
) -> dict[str, Any]:
    out_dir = KEYFRAMES_DIR / project_id
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {
            "scene_cuts": 0,
            "cuts_per_minute": 0.0,
            "avg_shot_seconds": round(duration_seconds, 1),
            "avg_brightness": 0.0,
            "visual_energy": "unknown",
            "keyframes": [],
        }

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if duration_seconds <= 0 and fps > 0:
        duration_seconds = total_frames / fps

    # Sample ~2 frames per second for fast scene-cut & brightness analysis
    step = max(1, int(round(fps * 0.5)))
    prev_hist = None
    prev_gray = None
    scene_cuts = 0
    brightness_values: list[float] = []
    motion_values: list[float] = []
    frame_idx = 0
    last_cut_sec = -2.0

    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        cur_sec = frame_idx / fps if fps > 0 else 0.0

        small = cv2.resize(frame, (160, 90))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

        brightness_values.append(float(np.mean(gray)))

        hist = cv2.calcHist([hsv], [0, 1], None, [24, 24], [0, 180, 0, 256])
        cv2.normalize(hist, hist)

        if prev_hist is not None:
            corr = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_CORREL)
            if corr < 0.62 and (cur_sec - last_cut_sec) >= 0.8:
                scene_cuts += 1
                last_cut_sec = cur_sec

        if prev_gray is not None:
            diff = cv2.absdiff(prev_gray, gray)
            motion_values.append(float(np.mean(diff)))

        prev_hist = hist
        prev_gray = gray
        frame_idx += step
        if total_frames > 0 and frame_idx >= total_frames:
            break

    # Extract representative keyframes (always include an early hook frame around 1s)
    kf_count = max(3, min(10, max_keyframes))
    timestamps: list[float] = []
    if duration_seconds > 2:
        timestamps.append(min(1.0, duration_seconds * 0.08))
        remaining = kf_count - 1
        span_start = min(duration_seconds * 0.16, duration_seconds - 0.5)
        span_end = max(span_start + 0.1, duration_seconds * 0.92)
        if remaining > 1:
            for i in range(remaining):
                t = span_start + (span_end - span_start) * (i / (remaining - 1))
                timestamps.append(round(t, 2))
        else:
            timestamps.append(round(duration_seconds * 0.5, 2))
    else:
        timestamps = [round(max(0.0, duration_seconds * 0.5), 2)]

    keyframes: list[dict[str, Any]] = []
    for idx, ts in enumerate(timestamps, start=1):
        cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        h, w = frame.shape[:2]
        max_dim = 640
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
        filename = f"frame_{idx:02d}.jpg"
        out_path = out_dir / filename
        cv2.imwrite(str(out_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        keyframes.append({
            "index": idx,
            "seconds": round(ts, 2),
            "timestamp": format_timestamp(ts),
            "filename": filename,
            "url": f"/api/keyframes/{project_id}/{filename}",
            "path": str(out_path),
            "label": "Hook frame" if idx == 1 else f"Beat {idx}",
        })

    cap.release()

    duration_min = max(duration_seconds / 60.0, 1.0 / 60.0)
    cuts_per_min = round(scene_cuts / duration_min, 1)
    avg_shot = round(duration_seconds / max(1, scene_cuts + 1), 1)
    avg_brightness = round(float(np.mean(brightness_values)), 1) if brightness_values else 0.0
    avg_motion = float(np.mean(motion_values)) if motion_values else 0.0

    if avg_motion > 16 or cuts_per_min > 18:
        energy = "High"
    elif avg_motion > 8 or cuts_per_min > 8:
        energy = "Medium"
    else:
        energy = "Low / Calm"

    return {
        "scene_cuts": scene_cuts,
        "cuts_per_minute": cuts_per_min,
        "avg_shot_seconds": avg_shot,
        "avg_brightness": avg_brightness,
        "visual_energy": energy,
        "keyframes": keyframes,
    }


def compute_retention_baseline_score(
    duration_seconds: float,
    wpm: float,
    cuts_per_min: float,
    silence_ratio_pct: float,
    has_hook_speech: bool,
) -> int:
    score = 68
    # Ideal conversational high-retention pace is ~145–190 WPM
    if 135 <= wpm <= 195:
        score += 10
    elif 110 <= wpm <= 215:
        score += 4
    elif wpm > 0:
        score -= 6

    # Visual cuts help keep attention
    if duration_seconds <= 75:  # Short-form
        if cuts_per_min >= 12:
            score += 10
        elif cuts_per_min >= 6:
            score += 5
        else:
            score -= 5
    else:  # Long-form
        if cuts_per_min >= 6:
            score += 8
        elif cuts_per_min >= 3:
            score += 4

    # Silence control
    if silence_ratio_pct <= 12:
        score += 7
    elif silence_ratio_pct >= 28:
        score -= 8

    # Immediate speech hook
    if has_hook_speech:
        score += 5
    else:
        score -= 6

    return max(25, min(98, int(round(score))))
