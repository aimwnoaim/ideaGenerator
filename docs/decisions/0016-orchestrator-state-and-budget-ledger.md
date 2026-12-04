# Persist orchestration as explicit workflow states

**Status:** Accepted; Redis persistence and end-to-end resume wiring are planned in the M3 branch.

**Context:** M3 must express the Discover and Validate flows as testable transitions and enforce cumulative per-run limits. The existing implementation checked mostly per-call values and allowed no explicit representation of waiting or budget stop.

**Options:** (1) keep orchestration as one implicit function, (2) encode state transitions in a persisted enum and enforce shared cumulative counters, (3) add a workflow engine dependency.

**Decision:** Use an internal `WorkflowState` enum with a strict transition table and a serializable `RunState` containing run id, flow, state, steps, pages, tokens and spend. Use a separate `BudgetLimits` value object to enforce every cumulative dimension. Keep the flow implementation in FastAPI and persist this state through the existing Redis service.

**Why:** This makes illegal skips testable and state data portable across pod restarts without introducing an additional runtime dependency. Redis is already part of the platform and stores run status and events.

**Verification:** `tests/test_orchestrator_state.py` passed 4 tests on 2026-12-04, including invalid transitions, bounded debate cycling, cumulative page-budget enforcement and state round-trip. Ruff and mypy passed for the state module after formatting. No Redis or Kubernetes runtime was available in this environment, so persistence and restart recovery are not yet verified.

**Measured impact:** 4 new deterministic tests passed; no runtime latency or cost claim is made.

**AI use:** Drafted by Codex from the supplied project specification. Review the transition graph and budget-stop semantics before merge.
