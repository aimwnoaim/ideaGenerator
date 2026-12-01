# Use open models behind Ollama

**Status:** Accepted  
**Context:** The fixed project decisions prohibit hosted or paid inference.  
**Options:** (1) paid hosted provider, (2) a hosted fallback, (3) small and larger open-weight models served by Ollama.  
**Decision:** Keep all inference behind the local Ollama service; configure the 3B scorer, 7B fallback and embedding model by environment.  
**Why:** This follows the project constraint and lets M10 switch the served model without changing M11.  
**Cost:** Model download, RAM, CPU/GPU and latency must be measured on the target system.  
**AI use:** Drafted with Codex and checked against the fixed decisions.
