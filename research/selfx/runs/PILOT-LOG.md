# Pilot log (XMT-01 / SM-01)

- 2026-12-02 ~18:12Z — XMT-01 step 1: model A (Codex) asked to solve `xmtTrain` (24 tasks), tools forbidden; mailbox m-ef683c20.
  Deviation: authz tasks 01–07 carry "Same rules." instead of the repeated rule text (rules stated in task 00). Recorded as sent.
- 2026-12-02 ~18:15Z — SM-01 calibration: Claude Haiku, isolated sub-session, no tools, 24 `smCalib` tasks.
  Deviation: alloc 01–07 and authz rule text abbreviated ("same rule"), rules stated once. Raw: `sm-calib.haiku.raw.json`.
  Result: accuracy 23/24 (0.958), trap accuracy 13/14 (0.929), Brier 0.037; only error dst_off_by_-24h (dst-07).
  **Pilot finding: ceiling effect.** With ≥ 0.93 trap accuracy, neither SM-01 (error prediction/reduction) nor XMT-01
  (transfer) can discriminate between conditions at n = 24. Per the pre-registered pilot rule this does not count as a
  result; it fixes the next step: raise difficulty (task generator v2) before any condition comparison, then re-run the
  calibration. Self-model built from this run: `selfmodel.haiku.txt` (kept for reference, not used for claims).
- 2026-12-02 ~18:25Z — SM-01 calibration v2 (generator v2, Haiku isolated, no tools reported: tool_uses 0, ~100k reasoning tokens):
  accuracy **24/24**, trap accuracy 16/16, Brier 0.070 — the model was *under*-confident (p 0.6 on allocation, all correct).
  **Pilot finding 2:** deterministic, fully specified computation tasks are solved by a reasoning model when it has enough
  reasoning budget, regardless of difficulty. Errors on such tasks are not a stable property the model could learn about
  from experience or predict about itself; they mainly measure reasoning budget. This family type cannot test H1/H2.
  **Consequence for the design (amendment A2 needed before any comparison):** use tasks whose correct answer depends on
  facts that are *not derivable from the prompt* and are only learnable by experience — a synthetic environment with hidden
  but consistent rules (e.g. a simulated service whose operations fail for undisclosed reasons). Model A explores and
  records failures; model B is tested on new operations in the same environment. Without experience the hidden rules are
  unknowable (low baseline, no ceiling); with experience they are learnable; irrelevant/misleading records are testable;
  the self-model can genuinely predict which operation types it fails. Calibration result kept: under-confidence on
  hard-looking but solvable tasks (secondary observation for SM-01).
- 2026-12-02 ~18:30Z — XMT-01 v3 holdout (Haiku, isolated): condition A (no memory) rule-dependent 12/14, false alarms 9/34,
  overall 0.771. Condition N (pre-registered misleading records) rule-dependent 14/14 but false alarms 19/34, overall 0.604:
  the misleading records were adopted uncritically (e.g. 10 restarts wrongly LOCKED) — the false-alarm guard works as
  intended and N < A overall (negative control: unvetted memory hurts). A's 2 tool calls were only the result hand-back
  (ToolSearch + SubagentHandback, no file access; checked in the transcript).
