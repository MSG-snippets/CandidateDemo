"""LLM-based skill extraction that complements the dictionary parser.

Uses the OpenAI REST API through the standard library so no new dependency is needed.
Any failure returns an empty list, so the dictionary result is always the fallback.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

_ENV_CANDIDATES = [
    Path(__file__).resolve().parents[1] / ".env",
    *(Path(__file__).resolve().parents[3] / f"module{n}" / "backend" / ".env" for n in (2, 3, 4)),
]
_MAX_SKILLS = 40


def _load_key() -> str:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if key:
        return key
    for env_file in _ENV_CANDIDATES:
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                name, _, value = line.partition("=")
                if name.strip() == "OPENAI_API_KEY" and value.strip():
                    return value.strip().strip("\"'")
        except OSError:
            continue
    return ""


def extract_skills_llm(text: str) -> list[str]:
    provider = (os.getenv("LLM_PROVIDER") or "ollama").strip().lower()

    if not text.strip():
        return []

    if provider != "openai":
        base_url = (os.getenv("LLM_BASE_URL") or "http://localhost:11434").strip().rstrip("/")
        model = (os.getenv("LLM_MODEL") or "llama3.1:8b").strip()

        body = {
            "model": model,
            "stream": False,
            "options": {"temperature": 0},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Extract every technical skill, programming language, framework, platform, CMS, tool, "
                        "cloud service and methodology the candidate demonstrably has experience with, from the resume. "
                        "Use the official short name (for example 'AEM' for Adobe Experience Manager, 'Kubernetes'). "
                        f"Return JSON: {{\"skills\": [..]}} with at most {_MAX_SKILLS} items, most important first. "
                        "Exclude soft skills, employers, and degrees. Do not include markdown."
                    ),
                },
                {"role": "user", "content": text[:12000]},
            ],
        }

        request = urllib.request.Request(
            f"{base_url}/api/chat",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            content = ((payload.get("message") or {}).get("content") or "{}")
            skills = json.loads(content).get("skills", [])
        except Exception as error:
            logger.warning("LLM skill extraction failed: %s", error)
            return []

        cleaned: list[str] = []
        for skill in skills:
            if isinstance(skill, str) and 1 < len(skill.strip()) <= 60:
                cleaned.append(skill.strip())
        return cleaned[:_MAX_SKILLS]

    key = _load_key()
    if not key:
        return []

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    body = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Extract every technical skill, programming language, framework, platform, CMS, tool, "
                    "cloud service and methodology the candidate demonstrably has experience with, from the resume. "
                    "Use the official short name (for example 'AEM' for Adobe Experience Manager, 'Kubernetes'). "
                    f"Return JSON: {{\"skills\": [..]}} with at most {_MAX_SKILLS} items, most important first. "
                    "Exclude soft skills, employers, and degrees."
                ),
            },
            {"role": "user", "content": text[:12000]},
        ],
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        skills = json.loads(payload["choices"][0]["message"]["content"]).get("skills", [])
    except Exception as error:
        logger.warning("LLM skill extraction failed: %s", error)
        return []
    cleaned: list[str] = []
    for skill in skills:
        if isinstance(skill, str) and 1 < len(skill.strip()) <= 60:
            cleaned.append(skill.strip())
    return cleaned[:_MAX_SKILLS]




def merge_skills(base: list[str], extra: list[str]) -> list[str]:
    seen = {skill.lower() for skill in base}
    merged = list(base)
    for skill in extra:
        if skill.lower() not in seen:
            seen.add(skill.lower())
            merged.append(skill)
    return merged
