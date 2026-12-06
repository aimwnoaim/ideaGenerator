import httpx
import pytest
from libs.schemas.models import DimensionScore, ScoreRequest
from pydantic import ValidationError
from services.scorer import app as scorer

from tests.helpers import evidence


def request():
    return ScoreRequest(
        dimension="demand_pain",
        rubric="demand_pain@v2",
        idea="Test idea",
        evidence=evidence(),
        run_id="run_scorer",
    )


def test_base_model_retry_then_large_fallback_and_reports_untrained(monkeypatch):
    monkeypatch.setenv("SCORER_MODE", "base")
    monkeypatch.setenv("SCORER_MODEL", "small")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODEL", "large")
    calls = []

    def model(payload, name, rubric, base_url):
        calls.append((name, base_url))
        if len(calls) < 3:
            raise httpx.ReadTimeout("local model timed out")
        return DimensionScore(
            dimension=payload.dimension,
            score=3,
            confidence=0.8,
            evidence_ids=[payload.evidence[0].evidence_id],
            reason="Supported",
            rubric_version=payload.rubric,
            model=name,
        )

    monkeypatch.setattr(scorer, "_ollama_score", model)
    monkeypatch.setattr(scorer, "_log_fallback", lambda *args: None)
    monkeypatch.setattr(scorer, "_log_success", lambda *args: None)
    result = scorer.score(request())
    assert [c[0] for c in calls] == ["small", "small", "large"]
    assert result.model == "large"
    monkeypatch.setattr(
        scorer,
        "_ollama_score",
        lambda payload, name, rubric, url: DimensionScore(
            dimension=payload.dimension,
            score=3,
            confidence=0.8,
            evidence_ids=[payload.evidence[0].evidence_id],
            reason="Supported",
            rubric_version=payload.rubric,
            model=name,
        ),
    )
    monkeypatch.setattr(scorer, "_log_success", lambda *args: None)
    assert "base, not fine-tuned" in scorer.score(request()).model


def test_empty_evidence_is_rejected_by_contract():
    values = request().model_dump()
    values["evidence"] = []
    with pytest.raises(ValidationError):
        ScoreRequest.model_validate(values)
