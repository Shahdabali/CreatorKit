from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import httpx

from backend.config import load_settings

VISION_HINTS = (
    "llava",
    "vision",
    "vl",
    "gemma3",
    "gemma-3",
    "minicpm-v",
    "moondream",
    "bakllava",
    "pixtral",
    "qwen2.5vl",
    "qwen2.5-vl",
    "qwen2-vl",
    "internvl",
)


def is_likely_vision_model(name: str) -> bool:
    lower = name.lower()
    return any(hint in lower for hint in VISION_HINTS)


class LocalLLMError(RuntimeError):
    """Raised when the local AI server cannot be reached or returns an error."""


class LocalLLMClient:
    """Unified client for local LLM servers (Ollama or OpenAI-compatible like LM Studio)."""

    def __init__(self, settings: dict[str, Any] | None = None):
        self.settings = settings or load_settings()

    @property
    def provider(self) -> str:
        return self.settings.get("provider", "ollama")

    @property
    def ollama_url(self) -> str:
        return (self.settings.get("ollama_url") or "http://localhost:11434").rstrip("/")

    @property
    def openai_url(self) -> str:
        return (self.settings.get("openai_url") or "http://localhost:1234/v1").rstrip("/")

    async def check_status(self) -> dict[str, Any]:
        provider = self.provider
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                if provider == "ollama":
                    resp = await client.get(f"{self.ollama_url}/api/tags")
                    resp.raise_for_status()
                    payload = resp.json()
                    models = [m.get("name", "") for m in payload.get("models", []) if m.get("name")]
                else:
                    headers = {"Authorization": f"Bearer {self.settings.get('openai_api_key', 'local')}"}
                    resp = await client.get(f"{self.openai_url}/models", headers=headers)
                    resp.raise_for_status()
                    payload = resp.json()
                    models = [m.get("id", "") for m in payload.get("data", []) if m.get("id")]

            active_model = self.settings.get("model") or (models[0] if models else "")
            vision_models = [m for m in models if is_likely_vision_model(m)]
            active_vision = self.settings.get("vision_model") or (vision_models[0] if vision_models else "")
            return {
                "connected": True,
                "provider": provider,
                "url": self.ollama_url if provider == "ollama" else self.openai_url,
                "models": models,
                "vision_models": vision_models,
                "active_model": active_model,
                "active_vision_model": active_vision,
                "error": None,
            }
        except Exception as exc:
            return {
                "connected": False,
                "provider": provider,
                "url": self.ollama_url if provider == "ollama" else self.openai_url,
                "models": [],
                "vision_models": [],
                "active_model": self.settings.get("model", ""),
                "active_vision_model": self.settings.get("vision_model", ""),
                "error": str(exc),
            }

    async def resolve_model(self, prefer_vision: bool = False) -> str:
        if prefer_vision and self.settings.get("vision_model"):
            return self.settings["vision_model"]
        if not prefer_vision and self.settings.get("model"):
            return self.settings["model"]

        status = await self.check_status()
        if not status["connected"]:
            raise LocalLLMError(
                f"Local AI server ({self.provider}) is not reachable at {status['url']}. "
                "Start Ollama or LM Studio first (see Local AI Settings for 1-click setup instructions)."
            )
        if prefer_vision:
            return status["active_vision_model"]
        model = status["active_model"]
        if not model:
            raise LocalLLMError(
                f"Connected to {self.provider}, but no models are installed yet. "
                "Pull a model such as `ollama pull llama3.2:3b` or `ollama pull qwen2.5:7b`."
            )
        return model

    async def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: str | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        image_paths: list[Path] | None = None,
        timeout: float = 240.0,
    ) -> str:
        target_model = model or await self.resolve_model(prefer_vision=bool(image_paths))
        temp = self.settings.get("temperature", 0.78) if temperature is None else temperature

        if self.provider == "ollama":
            return await self._chat_ollama(
                target_model,
                system_prompt,
                user_prompt,
                temperature=temp,
                json_mode=json_mode,
                image_paths=image_paths,
                timeout=timeout,
            )
        return await self._chat_openai(
            target_model,
            system_prompt,
            user_prompt,
            temperature=temp,
            json_mode=json_mode,
            image_paths=image_paths,
            timeout=timeout,
        )

    async def _chat_ollama(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float,
        json_mode: bool,
        image_paths: list[Path] | None,
        timeout: float,
    ) -> str:
        user_msg: dict[str, Any] = {"role": "user", "content": user_prompt}
        if image_paths:
            encoded: list[str] = []
            for p in image_paths:
                if p.exists():
                    encoded.append(base64.b64encode(p.read_bytes()).decode("ascii"))
            if encoded:
                user_msg["images"] = encoded

        body: dict[str, Any] = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                user_msg,
            ],
            "options": {
                "temperature": float(temperature),
                "num_predict": 4096,
            },
        }
        if json_mode:
            body["format"] = "json"

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.ollama_url}/api/chat", json=body)
                if resp.status_code >= 400:
                    raise LocalLLMError(f"Ollama error ({resp.status_code}): {resp.text[:400]}")
                data = resp.json()
                return (data.get("message") or {}).get("content", "").strip()
        except httpx.RequestError as exc:
            raise LocalLLMError(
                f"Could not connect to Ollama at {self.ollama_url}: {exc}"
            ) from exc

    async def _chat_openai(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float,
        json_mode: bool,
        image_paths: list[Path] | None,
        timeout: float,
    ) -> str:
        if image_paths:
            content_parts: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
            for p in image_paths:
                if p.exists():
                    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                    })
            user_content: Any = content_parts
        else:
            user_content = user_prompt

        body: dict[str, Any] = {
            "model": model,
            "temperature": float(temperature),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self.settings.get('openai_api_key', 'local')}"}
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.openai_url}/chat/completions", headers=headers, json=body)
                if resp.status_code >= 400:
                    raise LocalLLMError(f"Local server error ({resp.status_code}): {resp.text[:400]}")
                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    return ""
                return (choices[0].get("message") or {}).get("content", "").strip()
        except httpx.RequestError as exc:
            raise LocalLLMError(
                f"Could not connect to local AI server at {self.openai_url}: {exc}"
            ) from exc


def extract_json_object(raw: str) -> dict[str, Any] | None:
    """Best-effort JSON parser that handles markdown fences or extra prose around JSON."""
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        pass

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        try:
            parsed = json.loads(fence_match.group(1))
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            pass
    return None
