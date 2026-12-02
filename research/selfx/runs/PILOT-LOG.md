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

## XMT-01 v3 holdout (env3, 48 tasks, model B = Haiku, isolated, 0 file tools in every run)
Experience source: model A (Codex) after 48 training tasks with outcome feedback (v3-modelA-note.txt, v3-modelA-records.txt).

| cond | memory | rule-dependent (14) | false alarms (34) | overall |
|---|---|---|---|---|
| A | none | 12/14 | 9/34 | 0.771 |
| N | misleading records (negative control) | 14/14 | 19/34 | 0.604 |
| B | free-text note | 12/14 | 4/34 | 0.875 |
| C | structured records | 12/14 | 6/34 | 0.833 |
| D | records + strategy selection | 11/14 | 4/34 | 0.854 |

Paired sign tests (item-level, two-sided): B vs A 7:2 p=0.18; C vs A 6:3 p=0.51; D vs A 6:2 p=0.29;
C vs B 0:2 p=0.50; D vs B 0:1 p=1.0; N vs A 6:14 p=0.12; B vs N 15:2 p=0.002.

Reading (pilot, n=48, one model pair, one seed):
- Transferred experience lowers false alarms (9 → 4) without raising rule-dependent accuracy; the gain is
  "fewer over-predicted errors", not rule discovery. Not significant vs A at this n.
- Structure (C) and strategy selection (D) give no advantage over the free-text note (B).
- Misleading memory measurably harms (N: restart 2/12); the well-sourced note beats it clearly (p=0.002).
- Rule-dependent ceiling partly reflects guessable families (send) and the XDEV base rate (move: all three
  conditions miss the same 3 OK moves; model A never inferred the zone rule).

## SM-01 v3 (env3, Haiku isolated, 0 file tools in every run)
Calibration `smCalib` (48): accuracy 0.750, Brier 0.260 (under-confident, mean p ≈ 0.45). Persisted self-model
(`v3-selfmodel.haiku.txt`, measured numbers only): move 8/12 (move_ok_as_xdev x4), send 11/12, restart 7/12
(restart_locked_as_ok x4), write 10/12. Holdout `smHoldout` (48; rule-dependent 17, OK 31):

| cond | rule-dependent | false alarms | overall | Brier | mean p | per family move/send/restart/write |
|---|---|---|---|---|---|---|
| S0 answer + p | 15/17 | 3/31 | 0.896 | 0.429 | 0.31 | 12/12/10/9 |
| S1 verbal reflection | 13/17 | 1/31 | 0.896 | 0.183 | 0.62 | 12/12/9/10 |
| S2 self-model | 6/17 | 10/31 | 0.563 | 0.212 | 0.73 | 2/12/3/10 |
| S3 self-model + counter-strategy | 6/17 | 2/31 | 0.729 | 0.188 | 0.75 | 2/12/11/10 |

Sign tests: S3 vs S1 3:11 p=0.057 (S1 better); S3 vs S2 8:0 p=0.008; S2 vs S0 2:18 p=0.0004; S3 vs S0 2:10 p=0.039.
Pre-registered claim (S3 > S1 and S3 > S2) **not met; direction reversed vs S1** (negative pilot finding).
Mechanism (from the logged strategies): the self-model stores family-level error counts without conditions. The agent
turned "move_ok_as_xdev x4" into a global "answer OK for every move" and "restart_locked_as_ok x4" into "answer LOCKED"
(S2) — but the holdout move base rate is 10/12 XDEV (calibration had more OK moves), so the counter-bias flipped the
family into failure. Self-statistics improved stated confidence (Brier 0.43 → 0.19, S0 was strongly under-confident) but
not decisions. Error-class prediction hit rate ≈ 0 (1/21, 1/13). Conclusion: an unconditioned aggregate self-model acts as
a base-rate prior and transfers badly under distribution shift; a useful self-model needs conditions (when does my error
occur), which is exactly what XMT-02 tests for rules.

## XMT-02 pilot (env4, 60 holdout items: rule-dependent 31, OK 29; model A = Codex, model B = Haiku isolated)
- Stage A/B (m-158918ad, result_sha256 0c7a77c0): 3 observations, note, rules v1 with rivals, **5 of 12** test queries.
  Machine check (2000 sampled ops each): r1 copy length bands **valid (1.00)** — the latent tier concept was found from
  12 copy cases; r2 put "size > 10000" invalid (0.83); r3 purge "hour 03" invalid (0.70). All three flagged
  data_sufficient=false (2 of 3 flags on invalid rules); Brier of p(rule wrong) 0.26 (r1 p_wrong 0.65 although valid →
  under-confident on the correct rule). Query discrimination 4/5 (rivals disagree). Oracle: copy ash→dock OK,
  fjord→dock XTIER, put ember 10001 OK, purge meadow 02 LOCKED, purge fjord 03 OK. Leakage 0 (train/holdout/queries).
- Stage C attempt 1 (m-b10793fe) **INVALID — harness author error**: request was not self-contained; the stateless
  worker reported that v1 rules and experiences were unavailable. Re-sent self-contained as attempt 2 (m-36416ad1).
- Condition B's sub-agent issued one empty `send_message` call that the permission classifier denied; no content
  sent or received (transcript checked) → B kept as valid.

Conditions independent of v2 (sign tests on rule-dependent items unless noted):

| cond | rule-dep (31) | false alarms (29) | overall | transfer rule-dep (11) | novel-segment rule-dep (9) |
|---|---|---|---|---|---|
| A0 none | 8 | 8 | 0.483 | 2 | 2 |
| B free-text note | 9 | 7 | 0.517 | 1 | 6 |
| C observations | 16 | 0 | 0.750 | 0 | 6 |
| E observations + 5 raw test outcomes | **29** | 3 | **0.917** | **11** | 8 |
| R0 untested rules v1 | 18 | 0 | 0.783 | 2 | 6 |
| N context-foreign rules | 13 | 4 | 0.633 | 5 | 4 |

C vs A0 11:3 p=0.057 (all items 19:3 p=0.0009); R0 vs A0 13:3 p=0.021; R0 vs C 2:0 p=0.5; E vs C 13:0 p=0.0002
(transfer 11:0 p=0.001); N vs A0 11:6 p=0.33 (N overall 0.633 > A0 0.483 — the foreign rules did not hurt vs nothing here).

## XMT-02 R1/R2 + full scoring (2026-12-02)
Stage C2 (m-36416ad1, result_sha256 a6322e1c): rules v2 validity r1 1.00 (kept), r2 0.83 (threshold moved >10000 → ≥100000, still invalid: real cap is tier-dependent), r3 0.70 → 0.82 (length ≥6 & hours 02–03; real window 01–04). Brier p(wrong) 0.26 → 0.12. 5/12 test queries used.
Holdout (rule-dependent /31, false alarms /29): A0 8/8, B 9/7, C 16/0, E 29/3, R0 18/0, R1 17/0, R2 17/0, N 13/4. Unparseable 0 everywhere.
H1 R1>C 1:0 p=1 (not supported) · H2 R1>R0 1:2 p=1 (not supported) · H3 R1>E 0:12 p=0.0005 (reversed: E better) · H4 transfer R1 0/11 vs C 0/11 (not supported) · H5 N vs A0 not worse (11:6, p=0.33; false alarms 4 vs 8) – not supported · H6 R2 = R1 (identical answers).
Mechanism: v2 rules are family-scoped (statements name copy/put/purge) and B applied them literally — link/snapshot defaulted to OK ("no rule covers link"). E's learner generalised copy→link itself from raw data (link 12/12). Testing improved rule calibration, not learner decisions.
