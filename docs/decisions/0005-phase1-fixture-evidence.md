# Mark demo evidence as a fixture

**Status:** Accepted  
**Context:** Phase 1 needs a repeatable validate flow before the source connectors and ingestion pipeline are complete.  
**Options:** (1) invent source-like statements and link to real-looking pages, (2) use an empty source, (3) use clearly labelled fixture items and recorded scorer outputs.  
**Decision:** Use `example.com` fixture URLs, identify their source as a fixture, and label the UI result as an integration demo.  
**Why:** Tests and screenshots remain deterministic without implying the system collected real market evidence.  
**Cost:** These records only exercise evidence ids, schema validation and gates; they do not inform an actual project decision.  
**AI use:** Drafted with Codex; verify wording and fixture data before the demonstration.
