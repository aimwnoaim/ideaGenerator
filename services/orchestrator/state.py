"""Explicit workflow states and cumulative per-run budget accounting."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class WorkflowState(StrEnum):
    QUEUED = "queued"
    INTAKE = "intake"
    EVIDENCE = "evidence"
    IDEATION = "ideation"
    GAP_ANALYSIS = "gap_analysis"
    DEBATE = "debate"
    SCORING = "scoring"
    VERDICT = "verdict"
    CHALLENGE = "challenge"
    AWAITING_ANSWER = "awaiting_answer"
    AWAITING_APPROVAL = "awaiting_approval"
    BUDGET_STOP = "budget_stop"
    COMPLETE = "complete"
    FAILED = "failed"


TRANSITIONS: dict[WorkflowState, frozenset[WorkflowState]] = {
    WorkflowState.QUEUED: frozenset({WorkflowState.INTAKE, WorkflowState.FAILED}),
    WorkflowState.INTAKE: frozenset(
        {WorkflowState.EVIDENCE, WorkflowState.AWAITING_ANSWER, WorkflowState.FAILED}
    ),
    WorkflowState.EVIDENCE: frozenset(
        {
            WorkflowState.IDEATION,
            WorkflowState.SCORING,
            WorkflowState.AWAITING_APPROVAL,
            WorkflowState.COMPLETE,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.IDEATION: frozenset({WorkflowState.GAP_ANALYSIS, WorkflowState.FAILED}),
    WorkflowState.GAP_ANALYSIS: frozenset({WorkflowState.DEBATE, WorkflowState.FAILED}),
    WorkflowState.DEBATE: frozenset(
        {
            WorkflowState.IDEATION,
            WorkflowState.SCORING,
            WorkflowState.COMPLETE,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.SCORING: frozenset({WorkflowState.VERDICT, WorkflowState.FAILED}),
    WorkflowState.VERDICT: frozenset(
        {WorkflowState.CHALLENGE, WorkflowState.COMPLETE, WorkflowState.FAILED}
    ),
    WorkflowState.CHALLENGE: frozenset({WorkflowState.COMPLETE, WorkflowState.FAILED}),
    WorkflowState.AWAITING_ANSWER: frozenset({WorkflowState.INTAKE, WorkflowState.FAILED}),
    WorkflowState.AWAITING_APPROVAL: frozenset(
        {WorkflowState.EVIDENCE, WorkflowState.BUDGET_STOP, WorkflowState.FAILED}
    ),
    WorkflowState.BUDGET_STOP: frozenset({WorkflowState.AWAITING_APPROVAL, WorkflowState.FAILED}),
    WorkflowState.COMPLETE: frozenset(),
    WorkflowState.FAILED: frozenset(),
}

for active_state in WorkflowState:
    if active_state not in {
        WorkflowState.BUDGET_STOP,
        WorkflowState.COMPLETE,
        WorkflowState.FAILED,
    }:
        TRANSITIONS[active_state] |= {WorkflowState.BUDGET_STOP}


class InvalidTransition(ValueError):
    """Raised when a workflow attempts to skip or repeat a state illegally."""


@dataclass
class RunState:
    run_id: str
    flow: str
    state: WorkflowState = WorkflowState.QUEUED
    step: int = 0
    pages: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    checkpoint: dict[str, Any] = field(default_factory=dict)

    def transition(self, target: WorkflowState) -> None:
        if target not in TRANSITIONS[self.state]:
            raise InvalidTransition(f"{self.state.value} cannot transition to {target.value}")
        self.state = target

    def as_dict(self) -> dict[str, str | int | float]:
        return {
            "run_id": self.run_id,
            "flow": self.flow,
            "state": self.state.value,
            "step": self.step,
            "pages": self.pages,
            "tokens": self.tokens,
            "cost_usd": self.cost_usd,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> RunState:
        return cls(
            run_id=str(value["run_id"]),
            flow=str(value["flow"]),
            state=WorkflowState(str(value["state"])),
            step=int(value["step"]),
            pages=int(value["pages"]),
            tokens=int(value["tokens"]),
            cost_usd=float(value["cost_usd"]),
            checkpoint=dict(value.get("checkpoint", {})),
        )


class BudgetExceeded(ValueError):
    """Raised after cumulative run usage crosses a configured limit."""

    def __init__(self, dimension: str, used: int | float, limit: int | float):
        self.dimension = dimension
        self.used = used
        self.limit = limit
        super().__init__(f"run {dimension} budget reached ({used} > {limit})")


@dataclass(frozen=True)
class BudgetLimits:
    max_pages: int
    max_steps: int
    max_tokens: int
    max_cost_usd: float

    @classmethod
    def from_mapping(cls, values: dict[str, int | float]) -> BudgetLimits:
        return cls(
            max_pages=int(values["max_pages"]),
            max_steps=int(values["max_steps"]),
            max_tokens=int(values["max_tokens"]),
            max_cost_usd=float(values["max_cost_usd"]),
        )

    def enforce(self, run: RunState) -> None:
        for name, used, limit in (
            ("steps", run.step, self.max_steps),
            ("pages", run.pages, self.max_pages),
            ("tokens", run.tokens, self.max_tokens),
            ("cost_usd", run.cost_usd, self.max_cost_usd),
        ):
            if used > limit:
                raise BudgetExceeded(name, used, limit)


def state_dict(run: RunState) -> dict[str, str | int | float]:
    """Stable serialization boundary for persisted run state."""
    return asdict(run) | {"state": run.state.value}
