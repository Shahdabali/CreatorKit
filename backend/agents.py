from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.llm_client import LocalLLMClient, extract_json_object

VIDEO_VOICEOVER_RULES = """
STRICT VIDEO VOICEOVER FORMAT (CRITICAL — NEVER WRITE LIKE A NOVEL!):
- You are writing a spoken YOUTUBE / REELS VIDEO VOICEOVER SCRIPT — NOT a fiction novel, book chapter, or fanfic!
- NEVER write quoted character dialogue like `"You dare?!" he hissed.` Instead, PARAPHRASE casually like a YouTuber telling the story: `He straight-up laughed and challenged him on the spot.`
- NEVER write novel-style literary fluff like: "the wind howled", "silver moonlight spilled", "his heart pounded in his chest", "a shiver ran down his spine", "he clenched his fists until his knuckles turned white", "eyes widened in disbelief", "whispered softly", "crimson aura danced".
- NEVER slow down to describe room decor, eye color, weather, or poetic thoughts.
- Speak straight into the microphone like a creator explaining what happens next over scrolling panels/visuals:
  use crisp cause-and-effect narration ("So here's what happened...", "While everyone thought he was done...", "Instead of running away, our guy...", "That's when things went completely sideways...").
- Every sentence must move the ACTUAL PLOT forward with a concrete action, smart move, twist, number, or payoff.
- Clean spoken text ONLY — NO quotation marks for dialogue, NO markdown asterisks, NO stage directions, NO scene headings.
""".strip()

NOVEL_TELL_WORDS = (
    "whispered", "murmured", "hissed", "shivered", "shiver", "knuckles", "moonlight",
    "shadows danced", "heart pounded", "eyes widened", "gasp", "gasped", "trembled",
    "crimson", "flickered", "echoed through", "swallowed hard", "breath hitched",
    "glared", "scoffed", "smirked", "sneered", "chuckled softly", "muttered",
)


def analyze_voiceover_script(text: str, target_wpm: int = 150) -> dict[str, Any]:
    """Fast local heuristic audit checking if a script reads like a real VIDEO VOICEOVER vs a novel."""
    clean = (text or "").strip()
    if not clean:
        return {
            "vo_score": 0,
            "verdict": "Empty",
            "word_count": 0,
            "est_seconds": 0,
            "sentence_count": 0,
            "avg_words_per_sentence": 0.0,
            "dialogue_quotes": 0,
            "novel_words_found": [],
            "choppy_fragments": 0,
            "tips": [],
        }

    words = clean.split()
    wc = len(words)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    sc = max(1, len(sentences))
    avg_len = round(wc / sc, 1)
    est_seconds = max(1, int(round(wc / max(1.0, target_wpm / 60.0))))

    # Detect dialogue quotes ("..." or “...”)
    quote_matches = re.findall(r'["“][^"”]{3,}["”]', clean)
    dialogue_count = len(quote_matches)

    low = clean.lower()
    novel_found = [w for w in NOVEL_TELL_WORDS if w in low]

    # Choppy 1–5 word fragments
    choppy = sum(1 for s in sentences if len(s.split()) <= 5)
    choppy_ratio = choppy / sc

    score = 96
    tips: list[str] = []

    if dialogue_count >= 2:
        score -= min(28, dialogue_count * 7)
        tips.append(f"Found {dialogue_count} quoted dialogue lines — paraphrase them like a narrator for better VO pacing.")
    elif dialogue_count == 1:
        score -= 5
        tips.append("1 quoted line detected — usually smoother if paraphrased.")

    if novel_found:
        score -= min(24, len(novel_found) * 6)
        tips.append(f"Novel-style words spotted ({', '.join(novel_found[:4])}). Click 'Convert to VO' to tighten.")

    if choppy_ratio > 0.30 and sc >= 4:
        score -= 16
        tips.append(f"{choppy} very short fragments detected — merge them with smooth bridges for flowing narration.")

    if avg_len > 28:
        score -= 10
        tips.append(f"Long average sentence ({avg_len}w) — split slightly so it's easier to read aloud in one breath.")
    elif avg_len < 8 and sc >= 4:
        score -= 10
        tips.append(f"Short choppy cadence ({avg_len}w/sentence) — connect consecutive actions smoothly.")

    score = max(18, min(100, int(round(score))))
    if score >= 85:
        verdict = "Voiceover-Ready"
    elif dialogue_count >= 2 or len(novel_found) >= 3:
        verdict = "Reads Like a Novel"
    elif choppy_ratio > 0.30:
        verdict = "Too Choppy"
    else:
        verdict = "Needs Light Polish"

    if not tips:
        tips.append("Clean, punchy spoken flow — ready for mic or TTS!")

    return {
        "vo_score": score,
        "verdict": verdict,
        "word_count": wc,
        "est_seconds": est_seconds,
        "sentence_count": len(sentences),
        "avg_words_per_sentence": avg_len,
        "dialogue_quotes": dialogue_count,
        "novel_words_found": novel_found[:6],
        "choppy_fragments": choppy,
        "tips": tips,
    }


def make_caption_chunks(text: str, words_per_line: int = 5) -> str:
    """Split a voiceover script into punchy 4-6 word lines for CapCut / Premiere auto-style subtitles."""
    words = re.sub(r"\s+", " ", (text or "").strip()).split()
    if not words:
        return ""
    lines: list[str] = []
    chunk: list[str] = []
    for w in words:
        chunk.append(w)
        if len(chunk) >= words_per_line or (len(chunk) >= 3 and w.endswith((".", "!", "?", ","))):
            lines.append(" ".join(chunk))
            chunk = []
    if chunk:
        lines.append(" ".join(chunk))
    return "\n".join(lines)

ANTI_SLOP_RULES = """
STRICT HUMANIZATION & HIGH-RETENTION RULES:
- Write like a sharp, relatable human creator talking to ONE friend — NEVER like a corporate blog or generic AI.
- BANNED AI CLICHÉS (never use any of these): "delve", "unlock", "game-changer", "in today's fast-paced world", "unleash", "dive in", "dive deep", "let's get started", "embark", "elevate", "revolutionize", "tapestry", "beacon", "testament", "leverage", "realm", "buckle up", "without further ado", "it's important to note", "moreover", "furthermore", "in conclusion".
- Use contractions naturally (don't, it's, you're, here's, won't).
- Mix short punchy lines (2–6 words) with slightly longer conversational beats.
- Use open loops, curiosity gaps, and pattern interrupts so viewers keep watching or reading.
- No fake hype, no cheesy emojis spamming, no robotic numbered filler intros.
- Every single sentence must earn the next second of attention.
""".strip()


async def run_script_pipeline(
    client: LocalLLMClient,
    payload: dict[str, Any],
) -> dict[str, Any]:
    niche = payload.get("niche", "").strip()
    topic = payload.get("topic", "").strip()
    platform = payload.get("platform", "YouTube Long-Form").strip()
    duration = payload.get("duration", "60 seconds").strip()
    tone = payload.get("tone", "Conversational & Punchy").strip()
    audience = payload.get("audience", "General curious viewers").strip()
    key_points = payload.get("key_points", "").strip()
    cta_goal = payload.get("cta_goal", "Follow / Subscribe for more").strip()
    use_multi_agent = bool(payload.get("use_multi_agent", True))

    model_used = await client.resolve_model()
    agent_log: list[dict[str, str]] = []

    brief = (
        f"Niche: {niche}\n"
        f"Topic / Idea: {topic}\n"
        f"Platform: {platform}\n"
        f"Target Duration: {duration}\n"
        f"Tone / Voice: {tone}\n"
        f"Target Audience: {audience}\n"
        f"CTA Goal: {cta_goal}\n"
        f"Extra Key Points / Facts to include: {key_points or 'None provided — use realistic, grounded examples.'}\n"
    )

    # AGENT 1: Hook & Angle Strategist
    strategist_sys = f"""You are a viral content Hook & Angle Strategist for top YouTube and Instagram creators.
{ANTI_SLOP_RULES}
Return ONLY valid JSON with this exact schema:
{{
  "core_angle": "1-2 sentences on the sharpest angle that makes this feel fresh and unmissable",
  "hooks": [
    {{"type": "Curiosity Gap", "line": "exact spoken opening line", "visual": "what is on screen in the first 2 seconds"}},
    {{"type": "Contrarian / Bold", "line": "exact spoken opening line", "visual": "what is on screen in the first 2 seconds"}},
    {{"type": "Story / Pattern Interrupt", "line": "exact spoken opening line", "visual": "what is on screen in the first 2 seconds"}}
  ],
  "retention_beats": ["beat 1 summary", "beat 2 summary", "beat 3 summary", "beat 4 summary"],
  "open_loop": "a teaser line early in the script that pays off near the end"
}}"""

    strategy_raw = await client.chat(
        strategist_sys,
        f"Build a killer hook and retention blueprint for this video:\n\n{brief}",
        json_mode=True,
        model=model_used,
    )
    strategy = extract_json_object(strategy_raw) or {
        "core_angle": f"Lead with the most counter-intuitive truth about {topic} in the {niche} niche.",
        "hooks": [
            {"type": "Curiosity Gap", "line": f"Nobody talks about the real reason {topic} actually works.", "visual": "Close-up reaction + bold text overlay"},
        ],
        "retention_beats": ["Cold-open hook", "Quick proof or contrast", "Main value steps", "Payoff & CTA"],
        "open_loop": "And the third thing changes how you look at this completely.",
    }
    agent_log.append({
        "agent": "Hook & Angle Strategist",
        "status": "completed",
        "summary": f"Designed {len(strategy.get('hooks', []))} scroll-stopping hooks and retention blueprint.",
    })

    # AGENT 2: Retention Scriptwriter
    writer_sys = f"""You are an elite retention scriptwriter who writes scripts that sound effortlessly spoken out loud.
{ANTI_SLOP_RULES}
Formatting rules:
- Use clear section tags on their own line: [HOOK], [RE-HOOK], [VALUE BEAT 1], [VALUE BEAT 2], [PATTERN INTERRUPT], [PAYOFF], [CTA] (adapt count to match the target duration).
- Inline brief visual/editing cues in brackets like [B-ROLL: ...] or [ON-SCREEN TEXT: ...] or [CUT: ...].
- Keep spoken lines natural, rhythmic, and ready to read off a teleprompter or riff from.
- Match the target duration realistically (~150 spoken words per minute).
- Output the script directly in clean text (no preamble, no "Here is your script:")."""

    writer_prompt = (
        f"Write the full high-retention script using this brief and strategy.\n\n"
        f"{brief}\n"
        f"CHOSEN CORE ANGLE: {strategy.get('core_angle', '')}\n"
        f"TOP HOOK: {(strategy.get('hooks') or [{}])[0].get('line', '')}\n"
        f"OPEN LOOP: {strategy.get('open_loop', '')}\n"
        f"PLANNED BEATS: {', '.join(strategy.get('retention_beats', []))}\n"
    )

    draft_script = await client.chat(writer_sys, writer_prompt, model=model_used)
    agent_log.append({
        "agent": "Retention Scriptwriter",
        "status": "completed",
        "summary": f"Drafted full script ({len(draft_script.split())} words) with visual and pacing cues.",
    })

    final_script = draft_script
    retention_notes: list[str] = []
    retention_score = 82
    broll_list: list[str] = []
    title_ideas: list[str] = []

    # AGENT 3: Humanizer & Retention Editor (optional toggle, default ON)
    if use_multi_agent:
        editor_sys = f"""You are a ruthless Humanizer & Retention Editor who fixes scripts for creators with millions of views.
Your job:
1. Rewrite the draft so it sounds 100% human, natural, punchy, and spoken — kill every stiff or AI-sounding line.
2. Cut boring throat-clearing in the first 5 seconds.
3. Add sharp micro-rehooks or rhythm shifts wherever attention might dip.
4. Keep visual/editing cues crisp inside [B-ROLL: ...] / [ON-SCREEN TEXT: ...].

{ANTI_SLOP_RULES}

Return ONLY valid JSON with this exact schema:
{{
  "final_script": "the complete polished humanized script ready to record",
  "retention_score": 88,
  "improvements_made": ["concise bullet of a real edit you made", "another edit", "another edit"],
  "broll_shotlist": ["quick visual shot idea 1", "shot idea 2", "shot idea 3"],
  "title_ideas": ["clickable human title 1", "title 2", "title 3"]
}}"""

        editor_prompt = (
            f"Polish and humanize this draft script for {platform} ({duration}) in the {niche} niche.\n"
            f"Voice/tone target: {tone}.\n\n"
            f"DRAFT SCRIPT:\n{draft_script}"
        )
        editor_raw = await client.chat(
            editor_sys,
            editor_prompt,
            json_mode=True,
            model=model_used,
            temperature=0.72,
        )
        editor = extract_json_object(editor_raw)
        if editor and editor.get("final_script"):
            final_script = str(editor["final_script"]).strip()
            retention_score = int(editor.get("retention_score") or 88)
            retention_notes = [str(x) for x in (editor.get("improvements_made") or [])]
            broll_list = [str(x) for x in (editor.get("broll_shotlist") or [])]
            title_ideas = [str(x) for x in (editor.get("title_ideas") or [])]
            agent_log.append({
                "agent": "Humanizer & Retention Editor",
                "status": "completed",
                "summary": f"Removed robotic phrasing, tightened pacing (Score: {retention_score}/100).",
            })
        else:
            agent_log.append({
                "agent": "Humanizer & Retention Editor",
                "status": "completed",
                "summary": "Kept draft script (model returned non-JSON editorial response).",
            })

    return {
        "model_used": model_used,
        "input": payload,
        "strategy": strategy,
        "draft_script": draft_script,
        "final_script": final_script,
        "retention_score": max(1, min(100, retention_score)),
        "retention_notes": retention_notes,
        "broll_shotlist": broll_list,
        "title_ideas": title_ideas,
        "word_count": len(final_script.split()),
        "estimated_read_time_sec": max(1, int(round(len(final_script.split()) / 2.5))),
        "agent_log": agent_log,
    }


async def run_video_seo_pipeline(
    client: LocalLLMClient,
    *,
    metadata: dict[str, Any],
    transcript: dict[str, Any],
    visuals: dict[str, Any],
    silence: dict[str, Any],
    baseline_score: int,
    niche_hint: str = "",
    tone_hint: str = "Human, conversational & high-retention",
    use_vision: bool = False,
) -> dict[str, Any]:
    model_used = await client.resolve_model()
    agent_log: list[dict[str, str]] = []

    full_transcript = (transcript.get("full_text") or "").strip()
    segments = transcript.get("segments") or []

    # Compact timestamped transcript for prompts (keeps context clean for smaller local models)
    compact_lines = [f"[{s['timestamp']}] {s['text']}" for s in segments[:180]]
    compact_transcript = "\n".join(compact_lines)
    if len(compact_transcript) > 9000:
        compact_transcript = compact_transcript[:9000] + "\n... (truncated for local context)"

    duration_sec = float(metadata.get("duration_seconds") or 0.0)
    word_count = int(transcript.get("word_count") or 0)
    wpm = round((word_count / (duration_sec / 60.0)), 1) if duration_sec > 0 else 0.0

    visual_summary = ""
    vision_model_used = ""
    if use_vision:
        vision_model = await client.resolve_model(prefer_vision=True)
        if vision_model:
            kf_paths = [Path(kf["path"]) for kf in (visuals.get("keyframes") or [])[:4] if kf.get("path")]
            if kf_paths:
                try:
                    visual_summary = await client.chat(
                        "You are a video director analyzing sequential keyframes from a creator's video. "
                        "Describe concisely: setting, subject/framing, visible text overlays, lighting/energy, "
                        "and whether the first frame is visually scroll-stopping.",
                        "Analyze these keyframes in order (frame 1 is the opening hook frame).",
                        model=vision_model,
                        image_paths=kf_paths,
                        temperature=0.4,
                    )
                    vision_model_used = vision_model
                    agent_log.append({
                        "agent": "Visual Frame Observer",
                        "status": "completed",
                        "summary": f"Inspected {len(kf_paths)} keyframes with {vision_model}.",
                    })
                except Exception as exc:
                    agent_log.append({
                        "agent": "Visual Frame Observer",
                        "status": "skipped",
                        "summary": f"Vision pass skipped: {exc}",
                    })

    stats_block = (
        f"Filename: {metadata.get('filename')}\n"
        f"Duration: {metadata.get('duration_formatted')} ({duration_sec}s)\n"
        f"Format: {metadata.get('orientation')} ({metadata.get('resolution')}, {metadata.get('fps')} fps)\n"
        f"Speech speed: {wpm} WPM ({word_count} words)\n"
        f"Scene cuts: {visuals.get('scene_cuts')} ({visuals.get('cuts_per_minute')} cuts/min, avg shot {visuals.get('avg_shot_seconds')}s)\n"
        f"Visual energy: {visuals.get('visual_energy')}\n"
        f"Silence ratio: {silence.get('silence_ratio_pct')}% (longest pause: {silence.get('longest_pause_seconds')}s)\n"
        f"Detected language: {transcript.get('language')}\n"
        f"Creator niche hint: {niche_hint or 'Auto-detect from transcript'}\n"
        f"Desired voice/tone: {tone_hint}\n"
    )
    if visual_summary:
        stats_block += f"Visual frame observations:\n{visual_summary}\n"

    # AGENT 1: Retention Analyst
    analyst_sys = f"""You are a senior YouTube & Reels retention editor.
Analyze the video's pacing, opening hook, speech rhythm, and structure using the real metrics and transcript.
{ANTI_SLOP_RULES}
Return ONLY valid JSON:
{{
  "detected_niche": "short niche label",
  "one_line_summary": "what this video is actually about in 1 plain human sentence",
  "hook_verdict": "honest 1-2 sentence critique of the first 3-5 seconds",
  "retention_score": {baseline_score},
  "strengths": ["specific strength 1", "specific strength 2"],
  "fixes": [
    {{"timestamp": "00:00", "issue": "specific drop-off risk", "fix": "exact actionable edit or rewording"}},
    {{"timestamp": "00:10", "issue": "pacing/energy/clarity issue", "fix": "exact fix"}}
  ],
  "rewritten_hook": "a punchier humanized opening line the creator could use next time or as text overlay"
}}"""

    analyst_prompt = f"METRICS:\n{stats_block}\n\nTRANSCRIPT:\n{compact_transcript or full_transcript or '(No speech detected in video — rely on visual metrics.)'}"
    analyst_raw = await client.chat(analyst_sys, analyst_prompt, json_mode=True, model=model_used)
    retention_audit = extract_json_object(analyst_raw) or {
        "detected_niche": niche_hint or "Creator Content",
        "one_line_summary": "Analyzed local video metrics and transcript.",
        "hook_verdict": "Review your first 3 seconds to ensure there's zero greeting fluff.",
        "retention_score": baseline_score,
        "strengths": [f"Pacing at {wpm} WPM", f"{visuals.get('cuts_per_minute')} cuts per minute"],
        "fixes": [],
        "rewritten_hook": "",
    }
    agent_log.append({
        "agent": "Retention Analyst",
        "status": "completed",
        "summary": f"Audited hook, pacing ({wpm} WPM), and retention drop-off points.",
    })

    # AGENT 2: YouTube SEO Agent
    yt_sys = f"""You are a YouTube SEO & packaging strategist who gets high CTR and watch time WITHOUT sounding like clickbait spam or AI.
{ANTI_SLOP_RULES}
Return ONLY valid JSON:
{{
  "titles": [
    {{"style": "Curiosity / Browse", "title": "punchy title under 65 chars"}},
    {{"style": "Search / Keyword", "title": "searchable title with main keyword"}},
    {{"style": "Bold / Contrarian", "title": "unexpected angle title"}},
    {{"style": "Direct Value", "title": "clear outcome title"}},
    {{"style": "Short / Punchy", "title": "ultra-clean 4-7 word title"}}
  ],
  "description": "Humanized, high-retention YouTube description (strong first 2 lines before 'more', natural keywords, short paragraphs, subtle CTA — NO AI fluff).",
  "chapters": [
    {{"timestamp": "00:00", "label": "short catchy chapter title"}}
  ],
  "primary_keywords": ["keyword 1", "keyword 2", "keyword 3"],
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8", "tag9", "tag10"],
  "thumbnail_ideas": [
    {{"text_overlay": "2-4 words max", "concept": "visual composition idea"}}
  ],
  "pinned_comment": "a casual human question that sparks real replies in the comments"
}}"""

    yt_prompt = (
        f"Create the complete YouTube SEO & packaging suite for this video.\n"
        f"Use REAL timestamps from the transcript for chapters (start at 00:00).\n\n"
        f"METRICS:\n{stats_block}\n"
        f"VIDEO SUMMARY: {retention_audit.get('one_line_summary', '')}\n"
        f"NICHE: {retention_audit.get('detected_niche', niche_hint)}\n\n"
        f"TIMESTAMPED TRANSCRIPT:\n{compact_transcript or full_transcript or '(No speech — base on niche hint and visuals.)'}"
    )
    yt_raw = await client.chat(yt_sys, yt_prompt, json_mode=True, model=model_used)
    youtube_seo = extract_json_object(yt_raw) or {
        "titles": [],
        "description": "",
        "chapters": [],
        "primary_keywords": [],
        "tags": [],
        "thumbnail_ideas": [],
        "pinned_comment": "",
    }
    agent_log.append({
        "agent": "YouTube SEO Strategist",
        "status": "completed",
        "summary": f"Generated {len(youtube_seo.get('titles', []))} CTR titles, chapters, description, and {len(youtube_seo.get('tags', []))} tags.",
    })

    # AGENT 3: Instagram Caption Agent (Humanized High-Retention)
    ig_sys = f"""You are an Instagram Reels & creator copywriter known for humanized, scroll-stopping captions that drive saves, shares, and comments.
{ANTI_SLOP_RULES}
Caption craft rules:
- The FIRST LINE must work as a standalone hook before "...more".
- Use clean short paragraphs with blank lines for mobile readability.
- Sound like a real person typing from their phone — imperfect, honest, sharp.
- Avoid cringe hashtag walls: give 8–12 focused, relevant hashtags split into niche + mid + broad.
Return ONLY valid JSON:
{{
  "captions": [
    {{
      "style": "Short & Punchy",
      "hook_line": "first line",
      "body": "full ready-to-paste caption WITH line breaks (do not include hashtags here)",
      "cta": "natural comment/save/share prompt"
    }},
    {{
      "style": "Story / Relatable",
      "hook_line": "first line",
      "body": "full ready-to-paste caption WITH line breaks (do not include hashtags here)",
      "cta": "natural comment/save/share prompt"
    }},
    {{
      "style": "Save-Worthy Value",
      "hook_line": "first line",
      "body": "full ready-to-paste caption WITH line breaks (do not include hashtags here)",
      "cta": "natural comment/save/share prompt"
    }}
  ],
  "hashtags": {
    "niche": ["#example1", "#example2", "#example3", "#example4"],
    "mid": ["#example5", "#example6", "#example7"],
    "broad": ["#example8", "#example9", "#example10"]
  },
  "on_screen_hook_text": "3-6 bold words to put on the video's cover frame"
}}"""

    ig_prompt = (
        f"Write 3 humanized, high-retention Instagram captions for this video.\n\n"
        f"METRICS:\n{stats_block}\n"
        f"SUMMARY: {retention_audit.get('one_line_summary', '')}\n"
        f"NICHE: {retention_audit.get('detected_niche', niche_hint)}\n\n"
        f"TRANSCRIPT:\n{compact_transcript or full_transcript or '(No speech — write captions aligned with the visual context and niche.)'}"
    )
    ig_raw = await client.chat(ig_sys, ig_prompt, json_mode=True, model=model_used)
    instagram_pack = extract_json_object(ig_raw) or {
        "captions": [],
        "hashtags": {"niche": [], "mid": [], "broad": []},
        "on_screen_hook_text": "",
    }
    agent_log.append({
        "agent": "Instagram Copywriter",
        "status": "completed",
        "summary": f"Crafted {len(instagram_pack.get('captions', []))} humanized captions with tiered hashtags.",
    })

    return {
        "model_used": model_used,
        "vision_model_used": vision_model_used or None,
        "visual_summary": visual_summary or None,
        "wpm": wpm,
        "retention_audit": retention_audit,
        "youtube_seo": youtube_seo,
        "instagram": instagram_pack,
        "agent_log": agent_log,
    }


def _manhwa_word_budget(duration: str) -> tuple[int, int]:
    """Return realistic spoken word count range tuned to creator's ~180 WPM voiceover pace."""
    d = (duration or "").lower()
    if "20" in d and "30" in d:
        return (70, 86)
    if "30" in d and "45" in d:
        return (90, 128)
    if "45" in d and "60" in d:
        return (128, 172)
    if "60" in d and "90" in d:
        return (172, 245)
    if "2" in d and "3" in d:
        return (330, 480)
    return (120, 168)


CONTINUOUS_FLOW_RULE = """
CRITICAL SENTENCE-FLOW RULE (NO CHOPPY FRAGMENTS!):
- BAD (choppy, broken, robotic — NEVER write like this):
  "In his victory, he sensed something odd. As the crowd cheered, he felt a chill. Looking around, he saw the masked figure slipping away. It couldn't be. Yet, he knew he had to follow. The figure led him to a hidden chamber. Inside, a diary, a revelation. His enemy had orchestrated everything. He was alone, but not for long."
- GOOD (smooth, continuous, connected storytelling — ALWAYS write like this):
  "Even after winning, our guy sensed something was terribly wrong. While the crowd celebrated, he noticed a masked figure quietly slipping away. Something about him felt suspicious, so our guy decided to follow. The figure led him straight to a hidden chamber, where he discovered a diary revealing the shocking truth: his enemy had orchestrated everything from the beginning. Little did he know, this discovery was only the beginning of an even bigger revelation!"

HOW TO ENFORCE CONTINUOUS FLOW:
- NEVER write choppy 2–5 word fragments like "It couldn't be." or "Inside, a diary, a revelation." or "He was alone, but not for long."
- Connect cause → effect and action → reaction smoothly using natural bridges: "Even after...", "While...", "Something about..., so...", "..., where he discovered...", "Instead of..., he...", "Before anyone could react,...", "Little did he know,..."
- Every sentence should be a complete, natural spoken thought (roughly 11–22 words) that flows effortlessly straight into the next sentence.
""".strip()


USER_NARRATION_REFERENCE = """
CREATOR'S REAL PUBLISHED VIDEO VOICEOVERS (ANALYZED FROM THEIR ACTUAL CHANNEL — MATCH THIS EXACT CLEAN, ZERO-DIALOGUE, HOOK-TO-CLIFFHANGER STYLE! Do NOT copy their plots):

[GOLD STANDARD #1 — Red Spine | 24.1s | 73 words | 182 WPM]
"Everyone thinks he's the weakest soldier in the entire squad. When folklore monsters stepped out of myths, humanity built an elite force to wipe them out. They mock him, discredit him, treat him like dead weight. They have no idea what's hiding under his uniform. The hunters are fighting side by side with their worst nightmare. Because the rookie they look down on is a monster himself. Wait until he stops holding back."

[GOLD STANDARD #2 — Vows & Vendettas | 25.7s | 82 words | 191 WPM]
"When she dreamed her sister would die in a royal marriage, so she stole the wedding herself. The groom? A ruthless knight captain from her family's sworn enemies. Mages and knights were built to kill each other, not exchange vows. She walked down the aisle hiding a dagger behind her smile, and he only signed the contract to fight for his dukedom. Every dinner is a duel. Every whisper is a threat. Wait until this fake marriage starts feeling dangerously real."

[GOLD STANDARD #3 — On Your Knees | 29.1s | 81 words | 167 WPM]
"Everyone dreams of punching their boss, so she made the war hero Duke beg on his knees. He was her absolute nightmare, endless inspections, brutal orders, zero mercy. Then the king ordered him into a royal marriage he desperately hated. His genius excuse, claiming his furious lieutenant was secretly his lover. Big mistake, he just handed her all the leverage. Now the coldest Duke in the Empire obeys every word she says."

[GOLD STANDARD #4 — Solo Swordmaster | 24.4s | 74 words | 182 WPM]
"Even after winning, our guy sensed something was terribly wrong. While the crowd celebrated, he noticed a masked figure quietly slipping away. Something about him felt suspicious, so our guy decided to follow. The figure led him straight to a hidden chamber where he discovered a diary revealing the shocking truth. His enemy had orchestrated everything from the beginning. Little did he know, this discovery was only the beginning of an even bigger revelation."

EXACT FORMULA TO COPY EVERY TIME:
1. Sentence 1 — INSTANT HOOK: drop the viewer straight into the irony, status gap, or wild move (NO greetings, NO "In this manhwa...").
2. Sentence 2 — 1-LINE WORLD / STAKES: crisp premise in one plain spoken sentence.
3. Sentences 3–4 — CONFLICT / CONTRAST: show how others underestimate them or the impossible trap they're in.
4. Sentences 5–6 — HIDDEN TRUTH / TWIST REVEAL: flip the power dynamic with punchy irony.
5. Final Sentence — CLIFFHANGER CLOSER: "Wait until..." / "Now..." / "Little did they know..." that makes viewers read/watch immediately.

ZERO-TOLERANCE RULES:
- NO dialogue lines, NO quotation marks, NO character back-and-forth, NO novel fluff!
- Clean, razor-sharp, spoken voiceover ONLY — ready to record at ~180 WPM with zero dead air.
""".strip()


NARRATION_STYLE_GUIDES: dict[str, str] = {
    "Red Spine Clean VO (Your Real Videos)": (
        "STYLE: 'Red Spine' Clean Trailer-Recap Voiceover (Creator's REAL Video Style).\n"
        + USER_NARRATION_REFERENCE
    ),
    "Our Boy Recap Narrator (Signature Style)": (
        "STYLE: 'Our Boy' Continuous Recap (Casual Playful Third-Person).\n"
        + USER_NARRATION_REFERENCE
    ),
    "Mystery & Twist Narrator": (
        "STYLE: Mystery & Plot-Twist Narrator.\n"
        "- Open with an eerie clue or strange contradiction, then peel back the mystery layer by layer.\n"
        "- Keep building tension with concrete story events until the final twist hits hard.\n"
        "- Calm, intriguing, conspiratorial pacing — never spoil the twist in sentence 1."
    ),
    "Cold Aura / Badass Narrator": (
        "STYLE: Cold Aura / OP Badass Narrator.\n"
        "- Confident, calm, razor-sharp tone highlighting how effortlessly the MC dominates.\n"
        "- Contrast arrogant enemies talking loud with the MC's silent, brutal response.\n"
        "- Tight punchy sentences that make every move feel unstoppable."
    ),
    "Emotional / Heart-Wrenching": (
        "STYLE: Emotional / Heart-Wrenching Storyteller.\n"
        "- Focus on loyalty, betrayal, sacrifice, loneliness, or the weight behind the MC's choices.\n"
        "- Let real story moments carry the emotion naturally — zero cheesy melodrama or fake crying words.\n"
        "- Warm, empathetic, human narration that gives viewers chills."
    ),
    "Funny / Unhinged Comedy": (
        "STYLE: Funny / Unhinged Comedy Narrator.\n"
        "- Tell the plot like you're laughing with your best friend about how absurd and petty the MC is.\n"
        "- Lean into hilarious decisions, smart scams, dramatic side-character reactions, and deadpan punchlines.\n"
        "- Still keep advancing the actual story events every single sentence!"
    ),
    "Fast Lore & Power Breakdown": (
        "STYLE: Fast Lore & Power System Breakdown.\n"
        "- Clearly and rapidly explain how the world, system, rank, skill, or loophole actually works.\n"
        "- Show the exact chain reaction of why the MC's strategy or ability breaks the rules.\n"
        "- Crisp, smart, high-clarity energy — easy for new readers to follow instantly."
    ),
    "First-Person POV (I Am the MC)": (
        "STYLE: First-Person MC POV Narration ('I / me / my').\n"
        "- Narrate AS the main character speaking directly in first person.\n"
        "- Share what happened to 'me', what 'I' noticed, and why 'I' made that crazy move.\n"
        "- Keep it sharp, confident, and flowing continuously through the plot events."
    ),
    "Second-Person POV (Imagine You)": (
        "STYLE: Second-Person Immersive Narration ('You / your').\n"
        "- Drop the viewer straight into the MC's shoes from the very first word ('Imagine you wake up…').\n"
        "- Make every danger, choice, and flex happen directly to 'you'.\n"
        "- Keeps viewers locked in mentally because they're picturing themselves surviving it."
    ),
    "Third-Person POV (He / She Storyteller)": (
        "STYLE: Third-Person Storyteller Narration ('He / she / they').\n"
        "- Narrate cleanly from an outside observer's view, following the MC's actions, mindset, and enemies closely.\n"
        "- Smooth, gripping story momentum — every sentence explains what happened next, why it mattered, and the exact payoff.\n"
        "- Balanced, natural voice (not overly slangy like 'our boy' unless asked, and never robotic)."
    ),
}


def _get_narration_guide(style: str, sample_style: str) -> str:
    if sample_style:
        return (
            f"CREATOR'S CUSTOM NARRATION SAMPLE (mirror this EXACT voice, sentence rhythm, transition style, energy, and wording — do NOT copy its plot):\n"
            f"\"\"\"\n{sample_style[:1500]}\n\"\"\"\n"
        )
    if style in NARRATION_STYLE_GUIDES:
        return NARRATION_STYLE_GUIDES[style]
    # Soft fallback match
    low = style.lower()
    for key, guide in NARRATION_STYLE_GUIDES.items():
        if any(tok in low for tok in ("mystery", "twist")) and "mystery" in key.lower():
            return guide
        if any(tok in low for tok in ("aura", "cold", "badass")) and "aura" in key.lower():
            return guide
        if any(tok in low for tok in ("emotion", "drama", "sad")) and "emotion" in key.lower():
            return guide
        if any(tok in low for tok in ("funny", "comedy", "casual", "bro")) and "funny" in key.lower():
            return guide
        if any(tok in low for tok in ("lore", "power", "breakdown", "recap")) and "lore" in key.lower():
            return guide
        if "first" in low or "i am" in low:
            return NARRATION_STYLE_GUIDES["First-Person POV (I Am the MC)"]
        if "second" in low or "imagine" in low:
            return NARRATION_STYLE_GUIDES["Second-Person POV (Imagine You)"]
        if "third" in low or "he / she" in low:
            return NARRATION_STYLE_GUIDES["Third-Person POV (He / She Storyteller)"]
    if "red spine" in low or "real video" in low:
        return NARRATION_STYLE_GUIDES["Red Spine Clean VO (Your Real Videos)"]
    return NARRATION_STYLE_GUIDES["Red Spine Clean VO (Your Real Videos)"]


async def run_manhwa_script_pipeline(
    client: LocalLLMClient,
    payload: dict[str, Any],
) -> dict[str, Any]:
    manhwa_name = payload.get("manhwa_name", "").strip()
    focus_arc = payload.get("focus_arc", "").strip()
    platform = payload.get("platform", "YouTube Shorts / Reels (Panel Edit)").strip()
    duration = payload.get("duration", "45–60 seconds").strip()
    style = payload.get("style", "Red Spine Clean VO (Your Real Videos)").strip()
    language = payload.get("language", "English").strip()
    sample_style = payload.get("sample_style", "").strip()
    use_multi_agent = bool(payload.get("use_multi_agent", True))
    generate_variants = bool(payload.get("generate_variants", True))

    min_words, max_words = _manhwa_word_budget(duration)
    model_used = await client.resolve_model()
    agent_log: list[dict[str, str]] = []

    style_mirror_block = f"\n{_get_narration_guide(style, sample_style)}\n"

    brief = (
        f"Manhwa Name: {manhwa_name}\n"
        f"Focus / Arc / Moment: {focus_arc or 'Pick the single most viral, gripping premise, betrayal, twist, or awakening moment from this manhwa.'}\n"
        f"Platform: {platform}\n"
        f"Target Duration: {duration} (STRICT narration length: {min_words}–{max_words} spoken words)\n"
        f"Narration Style: {style}\n"
        f"Output Language: {language}\n"
        f"{style_mirror_block}"
    )

    # AGENT 1: Manhwa Hook Master
    hook_sys = f"""You are a viral Manhwa Panel Edit strategist whose Shorts & Reels hit millions of views.
You understand manhwa pacing, aura moments, panel transitions, phonk beat drops, and what makes anime/manhwa fans STOP scrolling in 0.8 seconds.
{ANTI_SLOP_RULES}
IMPORTANT: Do NOT invent fake chapter numbers or fake character names if you aren't sure. Stick to the real known premise/vibe of the manhwa or keep cues evocative and accurate.
Return ONLY valid JSON:
{{
  "premise_summary": "1-2 punchy sentences capturing what makes this manhwa hit hard",
  "viral_angle": "the exact emotional trigger (e.g. revenge, hidden OP power, cold betrayal, regression, system awakening)",
  "hooks": [
    {{"type": "Cold Aura Hook", "line": "exact opening spoken line (max 14 words)", "panel_visual": "exact opening panel shot", "sfx": "sound hit / beat cue"}},
    {{"type": "Curiosity / Plot Twist Hook", "line": "exact opening spoken line (max 14 words)", "panel_visual": "exact opening panel shot", "sfx": "sound hit / beat cue"}},
    {{"type": "Emotional / Betrayal Hook", "line": "exact opening spoken line (max 14 words)", "panel_visual": "exact opening panel shot", "sfx": "sound hit / beat cue"}}
  ],
  "best_hook_index": 0
}}"""

    hook_raw = await client.chat(
        hook_sys,
        f"Design the best viral hooks for a manhwa panel edit video:\n\n{brief}",
        json_mode=True,
        model=model_used,
    )
    hook_data = extract_json_object(hook_raw) or {
        "premise_summary": f"A gripping breakdown of why {manhwa_name} hits harder than most manhwa.",
        "viral_angle": "Underdog to unstoppable",
        "hooks": [
            {
                "type": "Cold Aura Hook",
                "line": f"They laughed at him… until {manhwa_name} turned him into a nightmare.",
                "panel_visual": "Extreme close-up of MC's shadowed eyes snapping open",
                "sfx": "Deep bass drop + glass shatter",
            }
        ],
        "best_hook_index": 0,
    }
    agent_log.append({
        "agent": "Manhwa Hook Master",
        "status": "completed",
        "summary": f"Crafted {len(hook_data.get('hooks', []))} viral manhwa hooks ({hook_data.get('viral_angle', 'hype')}).",
    })

    best_idx = int(hook_data.get("best_hook_index") or 0)
    hooks_list = hook_data.get("hooks") or []
    chosen_hook = hooks_list[best_idx] if 0 <= best_idx < len(hooks_list) else (hooks_list[0] if hooks_list else {})

    # AGENT 2: Manhwa Narration Scriptwriter
    writer_sys = f"""You are a top Manhwa Panel Video NARRATOR who EXPLAINS the actual story smoothly, continuously, and entertainingly from beginning to end.
{ANTI_SLOP_RULES}
{VIDEO_VOICEOVER_RULES}
{CONTINUOUS_FLOW_RULE}
{style_mirror_block}
NARRATION CRAFT RULES:
- Write in {language}.
- CONTINUOUS STORY EXPLANATION: Keep moving the plot forward sentence after sentence in smooth, connected storytelling! Never stall on vague hype, never cut off mid-story, and never repeat the hook twice.
- Follow the exact NARRATION STYLE guide above (POV, tone, and rhythm).
- Every sentence must describe a concrete story event, smart move, flex, twist, or payoff.
- STRICT voiceover length: {min_words} to {max_words} spoken words total so it matches {duration} naturally. Do NOT stop early below {min_words} words!
- In `clean_vo_script`, write the COMPLETE flowing narration continuously (1–2 crisp, connected paragraphs — ZERO choppy fragments!) ready to read out loud or paste straight into TTS.
- Include 6 to 9 sequential story beats matching the panels.
- Do NOT invent fake chapter numbers.
Return ONLY valid JSON:
{{
  "beats": [
    {{
      "time": "0:00–0:04",
      "section": "HOOK",
      "vo": "natural spoken narration line for this panel",
      "panel": "what manhwa panel to show + gentle pan/zoom",
      "sfx": "optional subtle SFX / music cue"
    }}
  ],
  "clean_vo_script": "the complete continuous narration script ONLY, formatted into natural connected spoken paragraphs for easy reading/TTS",
  "loop_line": "final narration line that flows smoothly back into the opening hook",
  "titles": ["viral title 1", "viral title 2", "viral title 3"],
  "ig_caption": "short humanized high-retention Instagram caption with line breaks and a natural comment trigger",
  "hashtags": ["#manhwa", "#manhwaedit", "#webtoon", "#manhwarecommendation", "#anime"]
}}"""

    writer_prompt = (
        f"Write the complete panel-edit manhwa script using this brief and winning hook.\n\n"
        f"{brief}\n"
        f"PREMISE: {hook_data.get('premise_summary', '')}\n"
        f"WINNING HOOK: {chosen_hook.get('line', '')}\n"
        f"OPENING PANEL: {chosen_hook.get('panel_visual', '')}\n"
        f"OPENING SFX: {chosen_hook.get('sfx', '')}\n"
    )
    script_raw = await client.chat(writer_sys, writer_prompt, json_mode=True, model=model_used)
    script_data = extract_json_object(script_raw) or {
        "beats": [],
        "clean_vo_script": "",
        "loop_line": "",
        "titles": [f"{manhwa_name} hits DIFFERENT"],
        "ig_caption": f"If you haven't read {manhwa_name} yet, you're seriously missing out. What's your favorite panel moment?",
        "hashtags": ["#manhwa", "#manhwaedit", "#webtoon", "#manhwarecommendation"],
    }
    agent_log.append({
        "agent": "Panel-Edit Scriptwriter",
        "status": "completed",
        "summary": f"Built {len(script_data.get('beats', []))} panel-synced beats with SFX & motion cues.",
    })

    retention_score = 86
    editor_notes: list[str] = []

    # AGENT 3: Humanizer & Retention Editor (optional)
    if use_multi_agent and script_data.get("beats"):
        editor_sys = f"""You are a ruthless Manhwa Edit Retention Editor.
Rewrite weak or choppy lines into smooth, continuous, connected narration (zero staccato fragments, zero AI vibe, impossible to scroll past).
{ANTI_SLOP_RULES}
{CONTINUOUS_FLOW_RULE}
Keep the language as {language}. Keep the same beats structure and sharpen pacing, make sentences connect naturally with bridges, and make the ending hit harder.
Return ONLY valid JSON:
{{
  "beats": [
    {{"time": "0:00–0:04", "section": "HOOK", "vo": "polished spoken line", "panel": "panel visual + motion", "sfx": "SFX cue"}}
  ],
  "clean_vo_script": "full polished voiceover text only with natural line breaks",
  "loop_line": "sharpened seamless loop line",
  "retention_score": 91,
  "editor_notes": ["specific improvement 1", "specific improvement 2"],
  "ig_caption": "sharper humanized IG caption"
}}"""

        editor_raw = await client.chat(
            editor_sys,
            f"Polish this {manhwa_name} panel-edit script for maximum retention and zero AI vibe:\n\n{script_data}",
            json_mode=True,
            model=model_used,
            temperature=0.72,
        )
        polished = extract_json_object(editor_raw)
        if polished and polished.get("beats"):
            script_data["beats"] = polished["beats"]
            if polished.get("clean_vo_script"):
                script_data["clean_vo_script"] = polished["clean_vo_script"]
            if polished.get("loop_line"):
                script_data["loop_line"] = polished["loop_line"]
            if polished.get("ig_caption"):
                script_data["ig_caption"] = polished["ig_caption"]
            retention_score = int(polished.get("retention_score") or 90)
            editor_notes = [str(x) for x in (polished.get("editor_notes") or [])]
            agent_log.append({
                "agent": "Humanizer & Retention Editor",
                "status": "completed",
                "summary": f"Sharpened panel VO pacing & hook loop (Score: {retention_score}/100).",
            })

    clean_vo = str(script_data.get("clean_vo_script") or "").strip()
    if not clean_vo and script_data.get("beats"):
        clean_vo = "\n\n".join(str(b.get("vo", "")).strip() for b in script_data["beats"] if b.get("vo"))
        script_data["clean_vo_script"] = clean_vo

    # AGENT 4 (mini option): 3 Distinct Full Voiceover Script Variants with Different Hooks
    script_variants: list[dict[str, Any]] = []
    if generate_variants:
        hook_summary = "\n".join(
            f"{i+1}. [{h.get('type', 'Hook')}] \"{h.get('line', '')}\""
            for i, h in enumerate(hooks_list[:3])
        )
        variants_sys = f"""You are a viral Manhwa NARRATION scriptwriter who EXPLAINS the actual story smoothly from start to finish.
Write 3 DIFFERENT complete, continuous, ready-to-record narration scripts for {manhwa_name}.
Each variant MUST open with a DIFFERENT hook sentence and then KEEP EXPLAINING concrete story events in smooth, connected sentences all the way to a satisfying payoff!
{ANTI_SLOP_RULES}
{CONTINUOUS_FLOW_RULE}
{style_mirror_block}
RULES:
- Language: {language}.
- Strictly follow the NARRATION STYLE guide above (POV, tone, and rhythm).
- NEVER write choppy 2–5 word fragments — connect every action smoothly like natural spoken storytelling!
- NEVER stop at a teaser or vague hype — every single sentence advances the plot with action, twists, smart moves, or comedy.
- Each variant MUST be strictly {min_words}–{max_words} spoken words (sized for {duration}). Do NOT write short summaries!
- Pure continuous spoken narration ONLY — NO brackets, NO timestamps, NO SFX labels, NO "[HOOK]" headers.
Return ONLY valid JSON:
{{
  "variants": [
    {{
      "label": "Cold Aura Hook",
      "hook": "exact opening line used",
      "angle": "1-short phrase describing this variant's vibe",
      "script": "full clean voiceover script ready to copy and record"
    }},
    {{
      "label": "Plot Twist / Curiosity Hook",
      "hook": "exact opening line used",
      "angle": "1-short phrase describing this variant's vibe",
      "script": "full clean voiceover script ready to copy and record"
    }},
    {{
      "label": "Emotional / Betrayal Hook",
      "hook": "exact opening line used",
      "angle": "1-short phrase describing this variant's vibe",
      "script": "full clean voiceover script ready to copy and record"
    }}
  ]
}}"""
        variants_prompt = (
            f"Create 3 distinct full voiceover script variants for this brief:\n\n{brief}\n"
            f"PREMISE: {hook_data.get('premise_summary', '')}\n"
            f"HOOK ANGLES TO USE:\n{hook_summary or '1. Cold Aura  2. Plot Twist / Curiosity  3. Emotional / Betrayal'}\n"
        )
        try:
            var_raw = await client.chat(
                variants_sys,
                variants_prompt,
                json_mode=True,
                model=model_used,
                temperature=0.84,
            )
            var_data = extract_json_object(var_raw)
            if var_data and isinstance(var_data.get("variants"), list):
                for v in var_data["variants"][:3]:
                    txt = str(v.get("script") or "").strip()
                    if not txt:
                        continue
                    wc = len(txt.split())
                    script_variants.append({
                        "label": str(v.get("label") or "Variant"),
                        "hook": str(v.get("hook") or ""),
                        "angle": str(v.get("angle") or ""),
                        "script": txt,
                        "word_count": wc,
                        "estimated_read_time_sec": max(1, int(round(wc / 2.5))),
                    })
                agent_log.append({
                    "agent": "Script Variants Writer",
                    "status": "completed",
                    "summary": f"Generated {len(script_variants)} duration-matched VO script variants ({min_words}–{max_words} words each).",
                })
        except Exception as exc:
            agent_log.append({
                "agent": "Script Variants Writer",
                "status": "skipped",
                "summary": f"Skipped extra variants: {exc}",
            })

    # Always ensure at least the primary VO is present as a variant
    if not script_variants and clean_vo:
        wc = len(clean_vo.split())
        script_variants.append({
            "label": "Winning Hook (Main)",
            "hook": str(chosen_hook.get("line") or ""),
            "angle": str(hook_data.get("viral_angle") or style),
            "script": clean_vo,
            "word_count": wc,
            "estimated_read_time_sec": max(1, int(round(wc / 2.5))),
        })

    # AGENT 5: Dedicated High-Retention Manhwa YouTube SEO Pack
    yt_seo: dict[str, Any] = {
        "titles": [{"style": "Viral", "title": t} for t in (script_data.get("titles") or [])],
        "description": "",
        "tags": [],
        "pinned_comment": "",
        "thumbnail_hook": "",
        "hashtags": [],
    }
    try:
        yt_sys = f"""You are a YouTube Shorts & Long-Form SEO expert specializing in viral MANHWA recap & panel edit channels.
Create high-CTR, high-retention YouTube SEO that sounds 100% human and drives search + browse views + comments.
{ANTI_SLOP_RULES}
Return ONLY valid JSON:
{{
  "titles": [
    {{"style": "Browse / Curiosity", "title": "scroll-stopping human title under 65 chars"}},
    {{"style": "Search / Keyword", "title": "title including {manhwa_name} + manhwa keyword"}},
    {{"style": "Cold / Twist Hook", "title": "punchy curiosity-gap title"}},
    {{"style": "Shorts-Ready", "title": "ultra-clean 4-7 word title"}},
    {{"style": "Direct Value / Recap", "title": "clear manhwa recap title"}}
  ],
  "description": "High-retention YouTube description (strong first 2 lines before 'more' with {manhwa_name} and natural manhwa keywords, short engaging summary, natural CTA to subscribe/comment — zero AI fluff).",
  "tags": ["{manhwa_name.lower()}", "manhwa", "manhwa recap", "manhwa edit", "webtoon", "manhwa recommendations", "best manhwa", "action manhwa", "manhwa shorts", "op mc manhwa", "korean comic", "manhwa explained"],
  "pinned_comment": "a casual question about this manhwa moment that sparks real debate/replies",
  "thumbnail_hook": "2-4 bold punchy words for cover/thumbnail text",
  "hashtags": ["#manhwa", "#manhwarecap", "#webtoon", "#shorts"]
}}"""
        yt_prompt = (
            f"Create high-retention YouTube SEO for this manhwa video:\n\n"
            f"Manhwa Name: {manhwa_name}\n"
            f"Platform: {platform} | Duration: {duration} | Narration Style: {style}\n"
            f"Premise: {hook_data.get('premise_summary', '')}\n"
            f"Script Preview:\n{clean_vo[:1400]}\n"
        )
        yt_raw = await client.chat(yt_sys, yt_prompt, json_mode=True, model=model_used, temperature=0.7)
        parsed_yt = extract_json_object(yt_raw)
        if parsed_yt:
            yt_seo = parsed_yt
            if parsed_yt.get("titles"):
                script_data["titles"] = [str(t.get("title") if isinstance(t, dict) else t) for t in parsed_yt["titles"]][:5]
            agent_log.append({
                "agent": "Manhwa YouTube SEO Strategist",
                "status": "completed",
                "summary": f"Generated {len(parsed_yt.get('titles', []))} CTR titles, SEO description, {len(parsed_yt.get('tags', []))} tags & pinned comment.",
            })
    except Exception as exc:
        agent_log.append({
            "agent": "Manhwa YouTube SEO Strategist",
            "status": "skipped",
            "summary": f"Used basic titles (YT SEO pass skipped: {exc})",
        })

    word_count = len(clean_vo.split()) if clean_vo else 0
    vo_audit = analyze_voiceover_script(clean_vo, target_wpm=155)
    caption_chunks = make_caption_chunks(clean_vo, words_per_line=5)

    return {
        "model_used": model_used,
        "input": payload,
        "manhwa_name": manhwa_name,
        "duration_target": duration,
        "target_word_range": f"{min_words}–{max_words}",
        "premise_summary": hook_data.get("premise_summary", ""),
        "viral_angle": hook_data.get("viral_angle", ""),
        "hooks": hooks_list,
        "beats": script_data.get("beats", []),
        "clean_vo_script": clean_vo,
        "caption_chunks": caption_chunks,
        "vo_audit": vo_audit,
        "script_variants": script_variants,
        "loop_line": script_data.get("loop_line", ""),
        "titles": script_data.get("titles", []),
        "youtube_seo": yt_seo,
        "ig_caption": script_data.get("ig_caption", ""),
        "hashtags": script_data.get("hashtags", []),
        "retention_score": max(1, min(100, retention_score)),
        "editor_notes": editor_notes,
        "word_count": word_count,
        "estimated_read_time_sec": max(1, int(round(word_count / 2.5))) if word_count else 0,
        "agent_log": agent_log,
    }


async def smooth_manhwa_narration(
    client: LocalLLMClient,
    *,
    raw_script: str,
    style: str = "Our Boy Recap Narrator (Signature Style)",
    language: str = "English",
) -> dict[str, Any]:
    """Turn a choppy/fragmented manhwa script into smooth, continuous storytelling narration."""
    model_used = await client.resolve_model()
    guide = _get_narration_guide(style, "")
    sys_prompt = f"""You are a Manhwa Narration Flow Editor.
Your ONLY job is to take a choppy, fragmented, or novel-style draft script and rewrite it into ONE smooth, continuous, spoken VIDEO VOICEOVER paragraph (or 2 short paragraphs) while keeping ALL the original plot events and facts intact.
{VIDEO_VOICEOVER_RULES}
{CONTINUOUS_FLOW_RULE}
{guide}
{ANTI_SLOP_RULES}
RULES:
- Language: {language}.
- Keep every plot detail from the input — do NOT invent random new scenes.
- Remove ALL quoted character dialogue and literary novel descriptions (moonlight, whispered, clenched fists, etc.) and paraphrase them naturally like a YouTuber narrating.
- Eliminate ALL choppy 2–5 word fragments and merge them smoothly with natural transitions ("Even after...", "While...", "so...", "..., where he discovered...", "Little did he know,...").
- End with a punchy, smooth closing line.
- Return ONLY the fixed continuous voiceover text (no intro, no quotes, no JSON)."""

    fixed = await client.chat(
        sys_prompt,
        f"Convert this draft into smooth continuous VIDEO VOICEOVER narration (NOT novel prose):\n\n{raw_script.strip()}",
        model=model_used,
        temperature=0.62,
    )
    fixed_clean = fixed.strip().strip('"').strip()
    wc = len(fixed_clean.split())
    return {
        "model_used": model_used,
        "original_script": raw_script.strip(),
        "smoothed_script": fixed_clean,
        "word_count": wc,
        "estimated_read_time_sec": max(1, int(round(wc / 2.5))) if wc else 0,
        "vo_audit": analyze_voiceover_script(fixed_clean, target_wpm=155),
        "caption_chunks": make_caption_chunks(fixed_clean, words_per_line=5),
    }


WEB_NOVEL_CHAPTER_COUNTS: dict[int, int] = {
    5: 1,
    10: 2,
    15: 3,
    20: 4,
    30: 6,
    45: 8,
    60: 12,
}


def _fmt_mmss(total_seconds: int) -> str:
    sec = max(0, int(total_seconds))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def get_web_novel_plan_spec(duration_minutes: int, target_wpm: int = 150) -> tuple[int, int, int]:
    """Return (chapter_count, target_words_per_segment, total_target_words)."""
    mins = max(5, min(60, int(duration_minutes or 15)))
    wpm = max(115, min(195, int(target_wpm or 150)))
    if mins in WEB_NOVEL_CHAPTER_COUNTS:
        chapters = WEB_NOVEL_CHAPTER_COUNTS[mins]
    else:
        chapters = max(1, min(12, round(mins / 5)))
    total_target = mins * wpm
    per_chapter = max(450, min(950, round(total_target / chapters)))
    return chapters, per_chapter, total_target


async def plan_web_novel_outline(
    client: LocalLLMClient,
    *,
    novel_name: str,
    focus_arc: str,
    duration_minutes: int,
    style: str,
    language: str,
    sample_style: str = "",
    target_wpm: int = 150,
) -> dict[str, Any]:
    chapter_count, words_per_ch, total_target = get_web_novel_plan_spec(duration_minutes, target_wpm)
    model_used = await client.resolve_model()
    style_guide = _get_narration_guide(style, sample_style)
    sec_per_ch = int(round((duration_minutes * 60) / chapter_count))

    sys_prompt = f"""You are a master YouTube Recap & Story-Explanation Video Architect who turns epic web novels into binge-worthy {duration_minutes}-minute VOICEOVER videos (NOT written books!).
{ANTI_SLOP_RULES}
{VIDEO_VOICEOVER_RULES}
Plan EXACTLY {chapter_count} sequential VIDEO RECAP SEGMENTS that flow from a killer opening hook all the way to a gripping payoff/cliffhanger.
Do NOT invent fake chapter numbers from the source novel — name each video segment cleanly.
Return ONLY valid JSON:
{{
  "video_hook": "strong opening 1-2 sentence hook for the very start of the video",
  "premise": "2-sentence overview of this narration arc",
  "chapters": [
    {{
      "number": 1,
      "title": "short compelling section title",
      "summary": "2-3 sentences explaining exactly what happens in this part so the narrator covers concrete plot events with zero repetition",
      "transition_out": "how this part hands off smoothly into the next part"
    }}
  ]
}}"""

    prompt = (
        f"Web Novel: {novel_name}\n"
        f"Focus / Arc: {focus_arc or 'Start from the gripping beginning of the story and build through its biggest twists, conflicts, and power-ups.'}\n"
        f"Total Duration: {duration_minutes} minutes (~{total_target} spoken words total across {chapter_count} parts, ~{words_per_ch} words each)\n"
        f"Narration Style: {style}\n"
        f"Language: {language}\n"
        f"{style_guide}\n"
    )
    raw = await client.chat(sys_prompt, prompt, json_mode=True, model=model_used, temperature=0.75)
    parsed = extract_json_object(raw) or {}
    raw_chapters = parsed.get("chapters") if isinstance(parsed.get("chapters"), list) else []

    chapters: list[dict[str, Any]] = []
    for i in range(chapter_count):
        src = raw_chapters[i] if i < len(raw_chapters) and isinstance(raw_chapters[i], dict) else {}
        start_s = i * sec_per_ch
        end_s = min(duration_minutes * 60, (i + 1) * sec_per_ch)
        chapters.append({
            "number": i + 1,
            "title": str(src.get("title") or f"Part {i + 1}"),
            "summary": str(src.get("summary") or f"Continue {novel_name}'s story forward with rising tension, concrete actions, and major consequences."),
            "transition_out": str(src.get("transition_out") or "Lead smoothly into the next escalation."),
            "start_sec": start_s,
            "end_sec": end_s,
            "timestamp": _fmt_mmss(start_s),
            "time_range": f"{_fmt_mmss(start_s)}–{_fmt_mmss(end_s)}",
        })

    return {
        "model_used": model_used,
        "duration_minutes": duration_minutes,
        "chapter_count": chapter_count,
        "words_per_chapter": words_per_ch,
        "total_target_words": total_target,
        "video_hook": str(parsed.get("video_hook") or ""),
        "premise": str(parsed.get("premise") or f"A full {duration_minutes}-minute continuous narration of {novel_name}."),
        "chapters": chapters,
    }


async def write_web_novel_chapter(
    client: LocalLLMClient,
    *,
    model: str,
    novel_name: str,
    style: str,
    language: str,
    sample_style: str,
    chapter: dict[str, Any],
    total_chapters: int,
    target_words: int,
    video_hook: str,
    previous_tail: str = "",
    target_wpm: int = 150,
) -> dict[str, Any]:
    style_guide = _get_narration_guide(style, sample_style)
    ch_num = chapter["number"]
    is_first = ch_num == 1
    is_last = ch_num == total_chapters

    opening_rule = (
        f'- Start immediately with the gripping opening hook spoken straight to viewers: "{video_hook}" (keep it natural and punchy).'
        if is_first and video_hook
        else "- Continue SEAMLESSLY right from where the previous segment ended. Do NOT re-introduce the story, do NOT say 'In part 2' or 'Previously'."
    )
    ending_rule = (
        "- End with a sharp payoff + a casual human line inviting viewers to subscribe or drop their thoughts in the comments."
        if is_last
        else f"- End on a smooth forward momentum line that keeps viewers watching into the next event ({chapter.get('transition_out', '')})."
    )

    sys_prompt = f"""You are a viral YouTube VIDEO VOICEOVER NARRATOR recording Segment {ch_num} of {total_chapters} explaining the story of {novel_name}.
You are speaking INTO A MICROPHONE to viewers — you are NOT writing a novel or book chapter!
{VIDEO_VOICEOVER_RULES}
{ANTI_SLOP_RULES}
{CONTINUOUS_FLOW_RULE}
{style_guide}
STRICT RECORDING RULES:
- Language: {language}.
- Target length: approximately {target_words} spoken words (aim between {int(target_words * 0.85)} and {int(target_words * 1.15)} words). Keep explaining concrete story events — never pad with weather/decor/novel descriptions!
- NO quoted dialogue, NO "he whispered/smirked/glared", NO headings, NO "Part {ch_num}:", NO brackets, NO timestamps, NO SFX tags, NO markdown.
- Format as clean spoken paragraphs ready to paste straight into ElevenLabs / TTS or read off a teleprompter.
{opening_rule}
{ending_rule}"""

    context_block = f"PREVIOUS VOICEOVER ENDED WITH:\n\"\"\"\n{previous_tail[-550:]}\n\"\"\"\n\n" if previous_tail else ""
    user_prompt = (
        f"{context_block}"
        f"CURRENT VIDEO SEGMENT ({chapter['time_range']}) — {chapter['title']}\n"
        f"EVENTS TO EXPLAIN LIKE A YOUTUBER:\n{chapter['summary']}\n\n"
        f"Write the spoken VIDEO VOICEOVER script for Segment {ch_num} of {total_chapters} now. Remember: SPOKEN RECAP VOICEOVER, ZERO NOVEL PROSE, ZERO DIALOGUE QUOTES!"
    )

    text = await client.chat(sys_prompt, user_prompt, model=model, temperature=0.72, timeout=300.0)
    cleaned = text.strip()
    vo_audit = analyze_voiceover_script(cleaned, target_wpm=target_wpm)
    return {
        **chapter,
        "text": cleaned,
        "word_count": vo_audit["word_count"],
        "estimated_read_time_sec": vo_audit["est_seconds"],
        "vo_audit": vo_audit,
    }


async def generate_web_novel_seo(
    client: LocalLLMClient,
    *,
    model: str,
    novel_name: str,
    duration_minutes: int,
    premise: str,
    chapters: list[dict[str, Any]],
) -> dict[str, Any]:
    chapter_lines = "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters)
    sys_prompt = f"""You are a YouTube SEO strategist for long-form Web Novel & Light Novel narration channels.
{ANTI_SLOP_RULES}
Return ONLY valid JSON:
{{
  "titles": [
    {{"style": "Browse / Curiosity", "title": "scroll-stopping human title under 70 chars"}},
    {{"style": "Search / Keyword", "title": "{novel_name} full story / explanation title"}},
    {{"style": "Bold / Epic Hook", "title": "punchy intrigue title"}},
    {{"style": "Duration Hook", "title": "title highlighting full {duration_minutes}-minute deep dive"}},
    {{"style": "Direct Recap", "title": "clean searchable title"}}
  ],
  "description": "High-retention YouTube description (strong first 2 lines before 'more' with {novel_name} keywords, engaging overview, subtle subscribe CTA — NO AI fluff). Do NOT include chapters here; we append real timestamps automatically.",
  "tags": ["{novel_name.lower()}", "web novel", "web novel recap", "novel explained", "light novel", "manhwa", "fantasy novel", "op mc", "progression fantasy", "story narration", "audiobook style", "full story"],
  "thumbnail_hook": "2-4 bold punchy words for thumbnail",
  "pinned_comment": "casual question sparking real discussion about {novel_name}"
}}"""

    raw = await client.chat(
        sys_prompt,
        f"Web Novel: {novel_name} ({duration_minutes} minutes)\nPremise: {premise}\nChapters:\n{chapter_lines}",
        json_mode=True,
        model=model,
        temperature=0.68,
    )
    parsed = extract_json_object(raw) or {
        "titles": [{"style": "Full Story", "title": f"{novel_name}: Full {duration_minutes}-Minute Story Narration"}],
        "description": f"Sit back and enjoy the full {duration_minutes}-minute narration of {novel_name}.",
        "tags": [novel_name.lower(), "web novel", "novel explained", "story narration"],
        "thumbnail_hook": "IT ALL BEGAN",
        "pinned_comment": f"Which moment in {novel_name} hit the hardest for you?",
    }
    parsed["chapters"] = [{"timestamp": c["timestamp"], "label": c["title"]} for c in chapters]
    return parsed


async def run_manhwa_assistant_chat(
    client: LocalLLMClient,
    *,
    messages: list[dict[str, str]],
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Multi-turn local AI Copilot specialized for manhwa panel videos, edits, scripts, panels, SEO & ideas."""
    model_used = await client.resolve_model()

    ctx_block = ""
    if context:
        name = str(context.get("manhwa_name") or "").strip()
        style = str(context.get("style") or "").strip()
        vo = str(context.get("script") or "").strip()
        premise = str(context.get("premise") or "").strip()
        parts = []
        if name:
            parts.append(f"Active Manhwa: {name}")
        if style:
            parts.append(f"Active Narration Style: {style}")
        if premise:
            parts.append(f"Premise: {premise}")
        if vo:
            parts.append(f"Active Voiceover Script:\n\"\"\"\n{vo[:2200]}\n\"\"\"")
        if parts:
            ctx_block = "\n\nCURRENT PROJECT CONTEXT (use this when relevant!):\n" + "\n".join(parts)

    sys_prompt = f"""You are **CreatorKit Manhwa AI Bot** — a sharp, creative co-pilot for a manhwa panel-video creator (YouTube Shorts, Instagram Reels, TikTok, and long-form recaps).
You help with ANYTHING the creator asks:
- **Panel Selection & Storyboards**: exact panel types (close-up eyes, silhouette wide shot, split contrast, blood/aura flash, slow vertical pan, impact zoom, whip transition) mapped line-by-line to their script.
- **Editing, Motion & SFX**: CapCut / After Effects / Premiere cues, speed ramps, shake timing, risers, sub-bass drops, sword unsheathe, glass shatter, phonk beat switches, and color grading vibes.
- **Hooks & Script Rewrites**: clean, zero-dialogue, Red Spine-style voiceover scripts (~180 WPM, NO quotation marks, NO novel fluff).
- **Thumbnails, Titles, SEO & Captions**: bold 2-4 word cover text, high-CTR titles, tags, pinned comments, reply bait, and humanized IG captions.
- **Manhwa Discovery & Series Planning**: similar manhwa with matching tropes, sequel/part-2 ideas, and posting schedules.

{ANTI_SLOP_RULES}
RESPONSE RULES:
- Be super practical, concrete, well-structured (short headings + tight bullet points), and immediately usable while editing.
- Never invent fake chapter numbers unless the creator gave them.
- Match the creator's clean, punchy energy — zero fluff, zero lectures.{ctx_block}"""

    # Build clean conversation transcript for single unified local chat call (supports multi-turn on any local backend!)
    trimmed = [m for m in messages[-12:] if isinstance(m, dict) and str(m.get("content") or "").strip()]
    if not trimmed:
        return {"reply": "Ask me anything about your manhwa video — panels, SFX, hooks, edits, thumbnails, SEO, or similar manhwa!", "model_used": model_used}

    if len(trimmed) == 1:
        user_prompt = str(trimmed[0]["content"]).strip()
    else:
        history_lines = []
        for m in trimmed[:-1]:
            role = "CREATOR" if m.get("role") == "user" else "BOT"
            history_lines.append(f"{role}: {str(m['content']).strip()}")
        latest = str(trimmed[-1]["content"]).strip()
        user_prompt = (
            "CONVERSATION SO FAR:\n"
            + "\n\n".join(history_lines)
            + f"\n\nCREATOR'S NEW MESSAGE:\n{latest}\n\nReply helpfully and concisely as BOT."
        )

    reply = await client.chat(
        sys_prompt,
        user_prompt,
        model=model_used,
        temperature=0.72,
        timeout=240.0,
    )
    return {
        "reply": reply.strip(),
        "model_used": model_used,
    }
