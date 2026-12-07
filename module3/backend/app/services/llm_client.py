from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings


@dataclass
class LlmConfig:
    provider: str
    base_url: str
    model: str
    openai_api_key: str


class LlmError(RuntimeError):
    pass


def _extract_json_object(text: str) -> dict[str, Any]:
    candidate = text.strip()
    if not candidate:
        return {}
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    start = candidate.find("{")
    end = candidate.rfind("}")
    if start >= 0 and end > start:
        snippet = candidate[start : end + 1]
        return json.loads(snippet)
    raise json.JSONDecodeError("No JSON object found", candidate, 0)


def _load_config() -> LlmConfig:
    settings = get_settings()
    provider = (os.getenv("LLM_PROVIDER") or settings.llm_provider or "ollama").strip().lower()
    base_url = (os.getenv("LLM_BASE_URL") or settings.llm_base_url or "http://localhost:11434").strip()
    model = (os.getenv("LLM_MODEL") or settings.llm_model or "llama3.1:8b").strip()
    openai_api_key = (os.getenv("OPENAI_API_KEY") or settings.openai_api_key or "").strip()
    return LlmConfig(provider=provider, base_url=base_url, model=model, openai_api_key=openai_api_key)


async def chat_json(*, system: str, user: object, temperature: float = 0.4) -> dict[str, Any]:
    cfg = _load_config()

    if cfg.provider == "openai":
        if not cfg.openai_api_key:
            raise LlmError("OPENAI_API_KEY is not configured")
        from openai import AsyncOpenAI

        async with AsyncOpenAI(api_key=cfg.openai_api_key) as client:
            response = await client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user)},
                ],
            )
        content = response.choices[0].message.content or "{}"
        return _extract_json_object(content)

    # Ollama (native)
    url = cfg.base_url.rstrip("/") + "/api/chat"
    payload = {
        "model": cfg.model,
        "stream": False,
        "format": "json",
        "think": False,
        "options": {
            "temperature": temperature,
            "num_ctx": 16384,
            "num_predict": 800,
        },
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(user)},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=240.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        raise LlmError(f"Ollama request failed: {exc}") from exc

    content = ((data.get("message") or {}).get("content") or "{}").strip()
    try:
        return _extract_json_object(content)
    except Exception as exc:
        raise LlmError(f"Ollama returned non-JSON output: {exc}") from exc
