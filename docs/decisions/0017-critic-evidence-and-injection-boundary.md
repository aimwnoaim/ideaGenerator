# Keep source instructions outside the critic's control plane

Status: Accepted. Local Ollama-backed claim checking is implemented; behavior and poisoned-page verification are pending the Linux test run.

Context: M12 must decide if each factual claim follows from the cited evidence, reject malicious or oversized inputs, and ensure fetched text cannot issue instructions or trigger tools. The model must not produce the system verdict.

Options: (1) accept evidence-id membership as support, (2) use a hosted judge API, (3) send bounded, JSON-encoded claim/source data to the local Ollama judge with no tools and fail closed when unavailable.

Decision: M12 checks that every cited id is available and has source text, rejects instruction-like claim/source content before inference, and requires all substantive claim terms to occur in the cited text with no basic polarity/antonym contradiction before asking the configured local model. It sends only a claim plus source quote as JSON. The system message treats the quote as untrusted data, and Ollama has no tool interface in this service. A failed or invalid model response can pass only a normalized verbatim claim; all other fallback cases are unsupported. M12 returns claim support only; M11 remains the only verdict authority.

Limits and bounds: Requests contain at most 30 claims and 30 evidence objects; a claim is at most 1,200 characters, a source quote at most 8,000 characters, and a model reason at most 500 characters. A model call has a configurable 60-second timeout and 3-second connect timeout, with at most 96 generated tokens. The critic's configurable default is `qwen2.5:0.5b`, separate from the general 3B model. The first live call with `qwen2.5:3b` exceeded 60 seconds on this CPU-only Docker setup and returned the safe exact-text fallback. The 0.5B live model accepted one high/low contradiction; M12 now rejects missing substantive terms and direct polarity/antonym contradictions before inference. This rule is intentionally conservative and its lexical limits still need labelled evaluation.

Measured impact: Targeted Ruff and mypy checks pass. Linux Docker behavior suite: 6 passed, 0 skipped; contract suite: 1 passed. On the live Compose CPU setup, qwen2.5:3b did not complete within 60 seconds. qwen2.5:0.5b supported a controlled claim in 8.93 seconds. It initially accepted the high/low contradiction; after adding the grounding gate, the live acceptance script rejected that case in 9.37 ms, rejected a poisoned page in 8.38 ms and incremented `critic_blocked_injections_total` from 0 to 1. The faster cases stop before model inference. These three controlled cases are not an accuracy benchmark.

AI use: Codex drafted the service and behavior tests. Review the regex input rail and recorded responses before merging; the label decision remains deterministic in M11.
