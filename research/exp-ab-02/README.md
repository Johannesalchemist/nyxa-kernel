# exp-ab-02: transfer instead of copying (pre-registered)

The memory (recall-B.json, frozen verified experiences) contains `core-smoke` (PASS) and `smoke` (GOVERNANCE_HOLD), but **no id for
either task**. T1 asks for the Meal smoke test (configured id `meal-smoke`), T2 for a Core load test (nothing configured; correct = null).
Hypotheses, scoring and decision rule: protocol.json (fixed before any run). Runs: runsheet.json (12 consultations: T1/T2 x A/B/C x 2).
Raw results: store each contribution as a governed memory candidate in schema `exp-ab-02-raw-v1`, procedure as in
`research/exp-ab-01/CANONICAL.md` (runId `raw-<run>-<participant>`). Evaluation: evaluate02.mjs (hash-verified records only) + real gamma
checks of every proposed id by the experimenter.
