# AI usage log

| Date | Tool | What was asked for | What changed | Why / human verification |
|---|---|---|---|---|
| 2026-11-29 | OpenAI Codex | Read Project.pdf and Project_Guide.pdf fully, then implement the Phase 1 foundation in this repository | Added shared Pydantic contracts, FastAPI module skeletons, profile/auth storage, deterministic verdict engine, UI and delivery scaffolding | Changes are reviewed by the student; tests and acceptance checks are recorded in `docs/progress.md`. No hosted model API or secret was added. |
| 2026-11-30 | OpenAI Codex | Continue Phase 1 implementation and verify local contracts/services/UI | Hardened run IDs and internal event ownership, regenerated Kubernetes workloads, added full Jenkins rollout waits and failure rollback, and completed generated schema/test fixes | Verification results and infrastructure limits are recorded in `docs/progress.md`; review remains required before merge. |
