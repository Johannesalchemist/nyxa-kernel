# XMT-01 (handoff "CE-02": cross-model experience transfer) and SM-01 (predictive self-model) — pre-registration

Owner Johannes Süß · technical lead Claude Code · independent review Codex · coordination Ari · 2026-12-02 (Europe/Berlin)
Naming: `research/ce-02` is an existing, hash-pinned pre-registration of a different study (relational intelligence) and stays
untouched; this study is therefore registered as XMT-01 and SM-01. Status: PILOT, pre-registered before any run.

## Tasks (synthetic, deterministic, auto-scored — no LLM judge, no personal data)
`tasks.mjs`: three families with known traps: `dst` (Europe/Berlin wall clock across DST changes), `alloc` (largest-remainder
cent allocation), `authz` (NYXA-like ordered authority rules). Ground truth is computed, not written by a model. Error classes
come from a fixed classifier (`score()`), including the naive trap answer. Learners only see `learnerView()` (id, prompt).
Splits (`harness.mjs`): 8 tasks per family per split, seeds fixed (`SPLITS`); holdout splits exclude every prompt of the
training/calibration splits (`leakageCheck()` = 0 duplicates).

## XMT-01 — H1: experience transfers across model families
Model A = Codex (OpenAI family, Codex worker, read-only sandbox, no NYXA access). Model B = Claude Haiku in isolated sessions
(no conversation history, no tools). A solves `xmtTrain`; scored. A then receives its own wrong answers with the correct
answers and writes (i) a free-text note and (ii) structured records {observation, source, error_cause, strategy, correction}
from the SAME facts. Conditions for B on `xmtHoldout` (24 tasks): A none · B free-text note · C structured records ·
D structured records + explicit strategy selection · N negative control: structured records with plausible but wrong
strategies. Memory budget 1800 characters for B, C, D, N (`MEMORY_BUDGET`).
Primary metric: exact accuracy on holdout trap items (trap_accuracy). Secondary: overall accuracy, repeated known error
classes, provenance errors (claims about A's history presented as B's own), format/no-answer rate, tokens.
Pilot decision rule (pre-registered): the pilot only fixes effect size and n for the main run; no transfer claim from the
pilot. Main-run claim requires C or D > B on holdout trap accuracy by ≥ the pilot-derived minimum, paired sign test p < 0.05,
replicated over ≥ 3 independent seeds; N must not exceed A (otherwise memories are adopted uncritically = negative finding).

## SM-01 — H2: a persistent self-model predicts and reduces own errors
Agent = Claude Haiku (isolated). Calibration: the agent solves `smCalib`; the harness measures accuracy and error classes per
family and stores them as the persistent self-model (`buildSelfModel`, measured numbers only). Holdout `smHoldout` (24):
S0 answer + p_success only · S1 verbal self-reflection, no stored model · S2 stored self-model, no strategy change ·
S3 stored self-model + targeted counter-strategy. Predictions (p_success, predicted_error, strategy) are written before the
answer in the same response (pilot limitation: same call; main run: two calls with the prediction hash-committed first).
Primary metric: holdout accuracy S3 vs S1 and S3 vs S2. Secondary: Brier score, error-class hit rate, escalation correctness
on authz, reflection cost. Claim requires S3 > S1 and S3 > S2 (sign test p < 0.05 over ≥ 3 seeds); better explanations
without better accuracy count as no effect.

## Threats and controls
Leakage: disjoint prompts by construction + check. Evaluation bias: no model scores anything; fixed scorer. Memory
contamination: negative control N; records carry source = "model A". Identity confusion: B is told the notes come from
another agent; answers claiming own history are flagged. False improvement: only exact-answer accuracy counts.
Abort: > 20 % unparseable responses in a condition → condition invalid, rerun once. All prompts, raw outputs, scores and
configs are stored under `runs/` with SHA-256 sums.

## Amendment A1 (2026-12-02, after the pilot calibration, before any condition comparison)
The v1 calibration run (Haiku, 23/24, Brier 0.037) showed a ceiling effect (see `runs/PILOT-LOG.md`). All condition
comparisons use generator v2 (`tasks2.mjs`, `harness2.mjs`): DST intervals with minutes and 40–200 h durations, 6–8 party
allocations with weights up to 97, authority rules with mandate scope prefix, expiry and an exception. Fresh seeds; scorer,
conditions, metrics and decision rules unchanged. v1 data remain pilot data only.

## Amendment A2 (2026-12-02, after pilot finding 2, before any condition comparison)
Fully specified computation tasks were solved 24/24 by the reasoning model (pilot log), so they cannot test experience or
self-prediction. All comparisons use the hidden-rule environment `env3.mjs` / `harness3.mjs` (4 operation families × 12 tasks
per split, fresh seeds, leakage 0). The rules are arbitrary, never shown to learners, and learnable only from outcomes.
Primary metric (both studies): accuracy on **rule-dependent holdout items** (true outcome ≠ OK). Guard metric: false-alarm rate
on OK items (predicting an error code where the outcome is OK) — a condition that only gains by always predicting errors
does not count. XMT-01: model A (Codex) first predicts `xmtTrain` without rules, then receives the true outcomes and writes the
free-text note and the structured records from the same outcomes; model B (Haiku) is tested on `xmtHoldout` in A/B/C/D/N.
N uses fixed, pre-registered misleading records (`misleading-records.txt`). SM-01: the agent predicts `smCalib`, receives the
true outcomes; the persisted self-model contains only measured per-family accuracy and its own confusion pairs; S0–S3 as
registered on `smHoldout`. Decision rules unchanged (pilot sets effect size; claims need ≥ 3 seeds and p < 0.05).
