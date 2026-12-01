# Keep verdicts deterministic and compute what-if versions in M11

Status: Accepted.

Context: Models may score evidence but cannot select or modify the verdict. Students need to see which score or gate caused the result and apply a change without overwriting history.

Options: (1) let M10 emit a verdict, (2) combine model recommendations with a rules engine, (3) keep verdict selection and what-if application in M11 code.

Decision: M11 applies the ordered evidence, feasibility, risk and duplicate gates, confidence and score thresholds, dimension floors, 14 sensitivity runs and versioned what-if inputs. It validates score citations against supplied evidence. Only supported objections with valid evidence IDs are accepted, with a total score reduction cap of 1.0 and confidence reductions of 0.1 per accepted objection.

Why: Deterministic code keeps the decision auditable. `tests/test_verdict_engine.py` covers the gates, 69.99/70/70.01 and 49.99/50 boundaries, 1.5 floor, 0.5 confidence edge, challenge cap, weight sums, profile-hours effect, 14 sensitivity alternatives, and worked example. The same fixture serialized twice produces identical verdict JSON.

Worked example arithmetic: the implementation computes 70.50 initially, 69.87 after reducing Feasibility weight by 20% with proportional redistribution, and 73.07 after raising Competition by one point under that redistributed weight set. The latter is stable GO. These values are measured by the engine test and round to the project example's 70.5, about 69.9, and about 73.1.

Cost and limits: The current what-would search tries 0.01-point improvements on the weakest dimension and does not search combinations of multiple score dimensions. Thresholds/weights still need a human-labelled held-out set before tuning.

AI use: Codex drafted implementation and tests. Human review and the labeled-set evaluation remain pending.
