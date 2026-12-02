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
