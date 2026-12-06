import json
import os

import httpx
from fastapi import HTTPException
from libs.schemas.models import IdeaGenerationRequest, IdeaGenerationResponse
from services.module_api import create_module


def generate(payload: IdeaGenerationRequest) -> IdeaGenerationResponse:
    if not payload.evidence_ids:
        return IdeaGenerationResponse(ideas=[], evidence_ids=[], rounds=0)
    model = os.getenv("OLLAMA_IDEATION_MODEL", os.getenv("OLLAMA_SMALL_MODEL", "qwen2.5:3b"))
    base_url = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434").rstrip("/")
    prompt = (
        "Generate three concise, distinct student-project ideas for this niche. "
        "Use only the supplied evidence identifiers as grounding; do not invent facts. "
        "Return a JSON object with an ideas array of strings. "
        f"Niche: {payload.niche or 'emerging opportunities'}\n"
        f"Profile skills: {', '.join(payload.profile.skills)}\n"
        f"Interests: {', '.join(payload.profile.interests)}\n"
        f"Evidence identifiers: {', '.join(payload.evidence_ids)}"
    )
    try:
        response = httpx.post(
            f"{base_url}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False, "format": "json"},
            timeout=90,
        )
        response.raise_for_status()
        content = json.loads(response.json().get("response", "{}"))
        ideas = content.get("ideas", [])
        if not isinstance(ideas, list) or any(not isinstance(item, str) for item in ideas):
            raise ValueError("model response must contain an ideas string list")
        unique = list(dict.fromkeys(item.strip() for item in ideas if item.strip()))[:3]
        return IdeaGenerationResponse(
            ideas=unique, evidence_ids=payload.evidence_ids, rounds=1 if unique else 0
        )
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(503, "local idea generation is unavailable") from exc


app = create_module("M8", "M8 Idea Generator", {"/generate": generate})
