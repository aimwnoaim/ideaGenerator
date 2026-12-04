# Persist orchestration as explicit workflow states

**Status:** Accepted; Validate and Discover have explicit state flows, Redis checkpoints and cumulative accounting. M4 is requested only when M6 returns fewer than the configured minimum evidence count. Validation checkpoints are reloadable after gateway/orchestrator restart; multi-replica coordination and changed-input partial reruns remain open.

**Context:** M3 must express the Discover and Validate flows as testable transitions and enforce cumulative per-run limits. The existing implementation checked mostly per-call values and allowed no explicit representation of waiting or budget stop.

**Options:** (1) keep orchestration as one implicit function, (2) encode state transitions in a persisted enum and enforce shared cumulative counters, (3) add a workflow engine dependency.

**Decision:** Use an internal `WorkflowState` enum with a strict transition table and a serializable `RunState` containing run id, flow, state, steps, pages, tokens and spend. Use a separate `BudgetLimits` value object to enforce every cumulative dimension. Keep the flow implementation in FastAPI and persist this state through the existing Redis service. Before an on-demand M4 deep search, compare its configurable local-compute estimate with the configured approval threshold, publish the estimate to the run stream, and wait for approve/decline or timeout through the existing gateway key.

**Why:** This makes illegal skips testable and state data portable across pod restarts without introducing an additional runtime dependency. Redis is already part of the platform and stores run status and events.

**Verification:** `tests/test_orchestrator_state.py` passed 5 tests on 2026-12-04, including invalid transitions, bounded debate cycling, cumulative page-budget enforcement, budget-stop state and checkpoint round-trip. Approval tests cover immediate approval, timeout, decline without calling M4, and approved M4 ingestion. A recovery test asserts completed scorer/verdict stages are reused without more service calls. These async M3 tests are skipped by this Windows runner because pytest's asyncio proactor hangs while creating its socketpair. The complete Python suite passed 92 tests with 8 skips. Ruff and mypy passed locally across the service tree. No Redis or Kubernetes runtime was available, so live approval, ingestion, persistence and restart recovery remain unverified; Linux CI must execute the async cases.

**Measured impact:** 5 deterministic state tests passed; 5 M3 async tests are committed but not locally executed. `deep_search_cost_estimate_usd` defaults to 0.12 and `approval_required_above_usd` to 0.10 in `config/budgets.json`; the former is an editable starting estimate, not a measured hardware cost. Calibrate it on the deployment hardware before treating it as a cost measurement. No runtime latency or cost claim is made.

**AI use:** Drafted by Codex from the supplied project specification. Review the transition graph and budget-stop semantics before merge.
