# Keep verdict selection in deterministic M11 code

**Status:** Accepted  
**Context:** The description states that models score evidence but never issue the verdict.  
**Options:** (1) ask the scorer model for a verdict, (2) combine a model recommendation with rules, (3) make M11 code the sole verdict authority.  
**Decision:** M11 applies evidence, feasibility, risk and duplicate gates before thresholds and sensitivity checks.  
**Why:** The same six scores and inputs reproduce the same result, and unit tests cover gates and thresholds.  
**Cost:** Rules need versioning and calibration against a future human-labelled set.  
**AI use:** Drafted with Codex; rule order is checked against Project.pdf Sections 5.2-5.3.

## Phase 3 implementation note

M11 is now `m11@v2`. The reproducible portfolio example gives 70.50 initially. Reducing Feasibility weight 25 -> 20 and redistributing the five points proportionally over the other dimensions yields 69.87 (PIVOT). Raising Competition by 1 gives 73.50; under that same redistributed weight set it yields 73.07 (about 73.1), which remains a stable GO. The proportional redistribution formula reproduces the example within rounding and is covered by `tests/test_verdict_engine.py`.

The what-would-make-GO search changes the weakest-scoring dimension in 0.01-point steps and accepts the smallest step that produces a stable GO under all 14 sensitivity runs. This deterministic search is limited to one score dimension plus the explicitly represented gate fixes; a multi-dimensional compromise may exist for other cases and remains a known limit.
