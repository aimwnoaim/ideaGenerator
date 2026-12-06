# Replay the deterministic verdict from persisted run records

Status: Accepted. M13 persists replay contracts and a replay path; runtime verification against a real cluster is still pending.

Context: A replay must avoid re-fetching public sources or changing inputs, reproduce the verdict deterministically, and show if its output differs from the stored record.

Options: (1) rerun all live services and models, (2) display the stored output without recomputing it, (3) load the persisted M11 request built from recorded evidence and scorer outputs, call deterministic M11, and compare canonical verdict hashes.

Decision: M13 selects the final `verdict_engine` trace record, validates its serialized `VerdictRequest` and recorded `Verdict`, recomputes the result with the same deterministic `services.verdict.engine.evaluate` function, and returns both SHA-256 hashes plus an equality flag. Tool and LLM call records are counted and remain available through the trace endpoint; replay does not contact scouts, tools, or Ollama.

Measured impact: Five replay-specific tests prove equivalent hash reproduction, mismatched-output detection, missing-terminal-record rejection, CLI output, and JSONL plus mocked-repository completion behavior. Two scorer service tests also pass with successful local model calls traced. Total focused local tests: 7 passed. A prior M3 recovery branch checked one real Postgres trace-index row, but the updated M13 branch has not yet been exercised against real Postgres. This proves deterministic M11 replay, not a full rerun of M3's upstream state machine.

AI use: Codex drafted the replay endpoint, CLI, tests and contracts. Keep the distinction between deterministic verdict replay and full workflow re-execution clear in the UI and report.
