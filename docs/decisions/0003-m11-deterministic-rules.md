# Keep verdict selection in deterministic M11 code

**Status:** Accepted  
**Context:** The description states that models score evidence but never issue the verdict.  
**Options:** (1) ask the scorer model for a verdict, (2) combine a model recommendation with rules, (3) make M11 code the sole verdict authority.  
**Decision:** M11 applies evidence, feasibility, risk and duplicate gates before thresholds and sensitivity checks.  
**Why:** The same six scores and inputs reproduce the same result, and unit tests cover gates and thresholds.  
**Cost:** Rules need versioning and calibration against a future human-labelled set.  
**AI use:** Drafted with Codex; rule order is checked against Project.pdf Sections 5.2-5.3.
