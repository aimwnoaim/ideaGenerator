from fastapi.testclient import TestClient
from libs.schemas.models import Compute, Goal, IdeaGenerationRequest, StudentProfile
from services.ideation import app as ideation


def _request():
    return IdeaGenerationRequest(
        profile=StudentProfile(
            user_id="user-1",
            skills=["python"],
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
        niche="local delivery",
        evidence_ids=["chunk-1"],
    )


def test_ideation_uses_local_model_and_returns_unique_ideas(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        @staticmethod
        def json():
            return {"response": '{"ideas":["Idea A","Idea A","Idea B"]}'}

    def fake_post(url, json, timeout):
        assert url == "http://ollama:11434/api/generate"
        assert json["format"] == "json"
        assert timeout == 90
        return Response()

    monkeypatch.setattr(ideation.httpx, "post", fake_post)
    result = ideation.generate(_request())
    assert result.ideas == ["Idea A", "Idea B"]
    assert result.evidence_ids == ["chunk-1"]


def test_ideation_abstains_without_evidence():
    request = _request().model_copy(update={"evidence_ids": []})
    result = ideation.generate(request)
    assert result.ideas == []
    assert result.rounds == 0


def test_ideation_fails_closed_when_model_response_is_invalid(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        @staticmethod
        def json():
            return {"response": "not-json"}

    monkeypatch.setattr(ideation.httpx, "post", lambda *_args, **_kwargs: Response())
    result = TestClient(ideation.app).post("/generate", json=_request().model_dump(mode="json"))
    assert result.status_code == 503
