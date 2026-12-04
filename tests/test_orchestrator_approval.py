import sys

import pytest
from services.orchestrator import app as orchestrator
from services.orchestrator.state import RunState, WorkflowState


class ApprovalRedis:
    def __init__(self, decision: str | None):
        self.decision = decision
        self.deleted: list[str] = []

    async def delete(self, key: str) -> None:
        self.deleted.append(key)

    async def get(self, _key: str) -> str | None:
        return self.decision


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_approval_wait_consumes_decision_and_clears_key(monkeypatch):
    redis = ApprovalRedis("approve")
    monkeypatch.setattr(orchestrator, "redis", redis)

    decision = await orchestrator._wait_for_approval("run_approve", timeout_seconds=0.1)

    assert decision == "approve"
    assert redis.deleted == ["run:run_approve:approval"]


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_approval_wait_times_out_without_a_decision(monkeypatch):
    monkeypatch.setattr(orchestrator, "redis", ApprovalRedis(None))

    decision = await orchestrator._wait_for_approval("run_timeout", timeout_seconds=0.01)

    assert decision is None


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_declined_deep_search_stops_before_calling_scout(monkeypatch):
    run = RunState(run_id="run_decline", flow="validate", state=WorkflowState.EVIDENCE)
    redis = ApprovalRedis(None)
    event_records = []
    scout_calls = []

    async def move(state, target):
        state.transition(target)

    async def event(_client, _req, _agent, kind, message, **kwargs):
        event_records.append((kind, message, kwargs))

    async def decision(_run_id, _timeout):
        return "decline"

    async def post(*args, **kwargs):
        scout_calls.append((args, kwargs))
        raise AssertionError("declined search must not execute a source scout")

    async def trace(*_args, **_kwargs):
        return None

    monkeypatch.setattr(orchestrator, "redis", redis)
    monkeypatch.setattr(orchestrator, "_move", move)
    monkeypatch.setattr(orchestrator, "_event", event)
    monkeypatch.setattr(orchestrator, "_wait_for_approval", decision)
    monkeypatch.setattr(orchestrator, "_post", post)
    monkeypatch.setattr(orchestrator, "_trace", trace)

    from libs.schemas.models import Compute, Goal, RunOrchestrationRequest, StudentProfile
    from pydantic import TypeAdapter

    req = RunOrchestrationRequest(
        run_id="run_decline",
        idea_id="idea_1",
        idea="a sufficiently long idea description",
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=4,
            weeks_available=8,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
        event_callback=TypeAdapter(orchestrator.HttpUrl).validate_python(
            "http://gateway:8000/internal/runs/run_decline/events"
        ),
    )

    with pytest.raises(PermissionError, match="declined"):
        await orchestrator._run_deep_search(None, req, run, estimate_usd=0.12)

    assert run.state == WorkflowState.BUDGET_STOP
    assert event_records[0][0] == "approval_required"
    assert event_records[0][2]["estimated_cost"] == 0.12
    assert scout_calls == []


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_approved_deep_search_ingests_scout_items_within_page_budget(monkeypatch):
    from libs.schemas.models import Compute, Goal, RunOrchestrationRequest, StudentProfile
    from pydantic import TypeAdapter

    run = RunState(run_id="run_approved", flow="validate", state=WorkflowState.EVIDENCE)
    redis = ApprovalRedis(None)
    source_calls = []
    trace_calls = []
    event_records = []
    item = {
        "name": "Campus tutor matching board",
        "summary": "A tool for finding tutors by subject and availability.",
        "url": "https://news.ycombinator.com/item?id=123",
        "source": "hackernews",
        "external_id": "123",
        "published_at": 1_700_000_000,
    }

    async def move(state, target):
        state.transition(target)

    async def event(_client, _req, _agent, kind, message, **kwargs):
        event_records.append((kind, message, kwargs))

    async def decision(_run_id, _timeout):
        return "approve"

    async def post(_client, module, path, payload):
        if module == "M4" and path == "/scout":
            source_calls.append(payload["source"])
            items = [item] if payload["source"] == "hackernews" else []
            return {
                "status": "ok",
                "sources": [payload["source"]],
                "scheduled": False,
                "fetched": len(items),
                "failures": {},
                "items": items,
            }
        if module == "M6" and path == "/ingest":
            assert payload["items"][0]["source"] == "hackernews"
            return {
                "run_id": "run_approved",
                "source": "hackernews",
                "added": 1,
                "dropped": 0,
                "reasons": {},
                "stale_cards": 0,
            }
        raise AssertionError(f"unexpected tool call: {module}{path}")

    async def trace(*args, **kwargs):
        trace_calls.append((args, kwargs))

    async def save(_state):
        return None

    monkeypatch.setattr(orchestrator, "redis", redis)
    monkeypatch.setattr(orchestrator, "_move", move)
    monkeypatch.setattr(orchestrator, "_event", event)
    monkeypatch.setattr(orchestrator, "_wait_for_approval", decision)
    monkeypatch.setattr(orchestrator, "_post", post)
    monkeypatch.setattr(orchestrator, "_trace", trace)
    monkeypatch.setattr(orchestrator, "_save_state", save)

    req = RunOrchestrationRequest(
        run_id="run_approved",
        idea_id="idea_1",
        idea="a sufficiently long campus tutor matching idea",
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=4,
            weeks_available=8,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
        event_callback=TypeAdapter(orchestrator.HttpUrl).validate_python(
            "http://gateway:8000/internal/runs/run_approved/events"
        ),
    )

    await orchestrator._run_deep_search(None, req, run, estimate_usd=0.12)

    assert run.state == WorkflowState.EVIDENCE
    assert run.pages == 1
    assert run.cost_usd == 0.12
    assert source_calls == ["hackernews", "github", "producthunt"]
    assert any(record[0] == "approval_required" for record in event_records)
    assert any(args[3] == "knowledge_ingestion" for args, _ in trace_calls)
