# Keep M8 ideas tied to the student's profile and evidence

**Status:** Accepted; idea relevance and duplicate-detection accuracy still need evaluation on the real knowledge-base snapshot.

**Context:** Discover must propose ideas shaped by the student's skills, time, team, compute, goal and interests. Every generated claim must cite supplied knowledge-base evidence, and renamed copies of existing products must be rejected. The model must not receive the account's user ID.

**Options:** (1) ask one model for free-form ideas, (2) add three named agents with unvalidated prose, (3) run Ideator, Gap Analyst and Skeptic through separate versioned prompts and Pydantic outputs, then verify citations, time budget and exact product-feature duplication in code.

**Decision:** Use separate M8 agent contracts and prompt entries; send profile fields excluding `user_id`; accept only supplied evidence IDs; ask M12 to check Skeptic objections; reject an idea above `hours_per_week * weeks_available * team_size`; reject an exact normalized product name or the same normalized customer with all listed product feature phrases reproduced in the proposed solution. Use an open small Ollama model with one retry, then the configured larger open Ollama fallback.

**Why:** The agent roles have different outputs and validation needs. Removing `user_id` avoids sending a database identifier to inference. Exact feature/customer checks avoid an uncalibrated similarity threshold; broader semantic clone detection remains a Skeptic responsibility and requires human-set evaluation.

**Verification:** Recorded-response tests cover two profiles in the same niche and return two distinct ideas; one renamed product with the same customer and listed features is rejected; an idea exceeding a 24-hour profile budget is rejected; preferred-model failure produces two small-model attempts followed by one fallback attempt. These are deterministic fixture checks, not measured real-world accuracy.

**Cost and limits:** More model calls increase latency and spend per Discover round. Model output quality, lexical duplicate recall/precision, and open-model latency/cost must be measured on the imported snapshot before release.

**AI use:** Drafted by Codex from the supplied project requirements; the student should review profile privacy, agent prompts and duplicate behavior before merge.
