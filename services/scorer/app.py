"""M10 open-model dimension scorer; verdict selection remains in deterministic M11."""

import json
import logging
import os
from pathlib import Path
from time import monotonic

import httpx
import yaml  # type: ignore[import-untyped]
from fastapi import HTTPException
from libs.schemas.models import (
    DimensionScore,
    RubricDefinition,
    ScoreRequest,
    TraceKind,
    TraceRecord,
)
from services.module_api import create_module

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]


def _rubric(payload: ScoreRequest) -> tuple[RubricDefinition, str]:
    expected = f"{payload.dimension.value}@v"
    if not payload.rubric.startswith(expected):
        raise ValueError("rubric version does not match requested dimension")
    path = ROOT / "rubrics" / f"{payload.dimension.value}.yaml"
    definition = RubricDefinition.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    if payload.rubric != f"{definition.dimension.value}@v{definition.version}":
        raise ValueError("requested rubric version is not installed")
    return definition, yaml.safe_dump(definition.model_dump(mode="json"), sort_keys=False)


def _prompt_system() -> tuple[str, str, str]:
    path = ROOT / "prompts" / "scoring" / "v1.yaml"
    prompt = yaml.safe_load(path.read_text(encoding="utf-8"))
    if (
        not isinstance(prompt, dict)
        or not isinstance(prompt.get("system"), str)
        or not prompt["system"].strip()
        or not isinstance(prompt.get("user_template"), str)
        or not isinstance(prompt.get("version"), int)
        or prompt["version"] < 1
    ):
        raise ValueError("scoring prompt registry entry is invalid")
    version = f"scoring@v{prompt['version']}"
    return prompt["system"], prompt["user_template"], version


def _ollama_score(
    payload: ScoreRequest, model: str, rubric_text: str, base_url: str
) -> DimensionScore:
    system_prompt, user_template, prompt_version = _prompt_system()
    response = httpx.post(
        f"{base_url}/api/chat",
        json={
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_template.format(dimension=payload.dimension.value)
                    + "\n"
                    + json.dumps(
                        {
                            "dimension": payload.dimension.value,
                            "rubric": rubric_text,
                            "idea": payload.idea,
                            "features": payload.computed_features,
                            "evidence": [item.model_dump(mode="json") for item in payload.evidence],
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        },
        timeout=90,
    )
    response.raise_for_status()
    result = response.json()
    score = parse_model_output(result["message"]["content"], payload, model)
    return score.model_copy(
        update={
            "prompt_version": prompt_version,
            "tokens_in": result.get("prompt_eval_count", 0),
            "tokens_out": result.get("eval_count", 0),
        }
    )


def parse_model_output(content: str, payload: ScoreRequest, model: str) -> DimensionScore:
    decoded = json.loads(content)
    evidence_ids = {item.evidence_id for item in payload.evidence}
    citations = decoded.get("evidence_ids", [])
    if (
        not isinstance(citations, list)
        or not citations
        or not set(citations).issubset(evidence_ids)
    ):
        raise ValueError("model returned no valid evidence ids or cited an id not present in input")
    return DimensionScore(
        dimension=payload.dimension,
        score=decoded["score"],
        confidence=decoded["confidence"],
        evidence_ids=citations,
        features={
            **payload.computed_features,
            "n_sources": len({e.card_id for e in payload.evidence}),
        },
        reason=decoded["reason"],
        rubric_version=payload.rubric,
        model=model,
    )


def _log_fallback(payload: ScoreRequest, error: Exception, model: str) -> None:
    if payload.run_id is None:
        return
    record = TraceRecord(
        run_id=payload.run_id,
        step_id=900,
        agent="scorer",
        kind=TraceKind.LLM_CALL,
        tool="fallback",
        input=payload.dimension.value,
        output="",
        model=model,
        retries=2,
        error=f"preferred model failed: {type(error).__name__}",
    )
    try:
        httpx.post(
            f"{os.getenv('M13_URL', 'http://agentops:8000')}/trace",
            json=record.model_dump(mode="json"),
            timeout=3,
        ).raise_for_status()
    except httpx.HTTPError:
        LOGGER.exception("Unable to persist M10 fallback trace")


def _log_success(
    payload: ScoreRequest, result: DimensionScore, latency_ms: int, retries: int
) -> None:
    if payload.run_id is None:
        return
    record = TraceRecord(
        run_id=payload.run_id,
        step_id=1000 + list(type(payload.dimension)).index(payload.dimension),
        agent="scorer",
        kind=TraceKind.LLM_CALL,
        tool="score",
        input=payload.model_dump_json(),
        output=result.model_dump_json(),
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        cost_usd=result.cost_usd,
        latency_ms=latency_ms,
        retries=retries,
        model=result.model,
        versions={"rubric": result.rubric_version, "prompt": result.prompt_version},
    )
    try:
        httpx.post(
            f"{os.getenv('M13_URL', 'http://agentops:8000')}/trace",
            json=record.model_dump(mode="json"),
            timeout=3,
        ).raise_for_status()
    except httpx.HTTPError:
        LOGGER.exception("Unable to persist M10 score trace")


def score(payload: ScoreRequest) -> DimensionScore:
    if not payload.evidence:
        raise HTTPException(422, "scorer abstains without evidence")
    try:
        rubric, rubric_text = _rubric(payload)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise HTTPException(422, f"invalid rubric request: {exc}") from exc
    if rubric.dimension != payload.dimension:
        raise HTTPException(422, "rubric dimension mismatch")
    mode = os.getenv("SCORER_MODE", "recorded")
    if mode == "recorded":
        ids = [item.evidence_id for item in payload.evidence]
        return DimensionScore(
            dimension=payload.dimension,
            score=3,
            confidence=0.6,
            evidence_ids=ids,
            features={
                **payload.computed_features,
                "n_sources": len({e.card_id for e in payload.evidence}),
            },
            reason=f"Recorded response cites {', '.join(ids)}.",
            rubric_version=payload.rubric,
            prompt_version="scoring@v1",
            model="recorded-response@v1",
        )
    preferred = os.getenv("SCORER_MODEL", "qwen2.5:3b")
    fallback = os.getenv("OLLAMA_FALLBACK_MODEL", "qwen2.5:7b")
    last_error: Exception | None = None
    model_service = os.getenv("SCORER_MODEL_BASE_URL", "http://scorer-model:11434")
    fallback_service = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
    for model, attempts, base_url in (
        (preferred, 2, model_service),
        (fallback, 1, fallback_service),
    ):
        reported_model = (
            f"{model} (base, not fine-tuned)" if mode == "base" and model == preferred else model
        )
        for attempt in range(attempts):
            try:
                started = monotonic()
                result = _ollama_score(payload, model, rubric_text, base_url)
                _log_success(payload, result, int((monotonic() - started) * 1000), attempt)
                return result.model_copy(update={"model": reported_model})
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
                last_error = exc
        if model == preferred:
            _log_fallback(payload, last_error or RuntimeError("invalid model output"), fallback)
    raise HTTPException(503, f"Ollama scorer unavailable or invalid: {type(last_error).__name__}")


app = create_module("M10", "M10 Open Model Scorer", {"/score": score})
