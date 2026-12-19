# XMT-02 — from stored experience to tested, transferable strategies — pre-registration (D2)

Owner Johannes Süß · coordination Ari · technical lead Claude Code · independent review Codex · 2026-12-02 · Status: PILOT,
registered before any XMT-02 model output exists. Follows XMT-01 v3 (`eead4c9`) and SM-01 v3 (`8a18016`).

## Question
Can an agent derive checkable rules from single experiences, test them actively, correct them, and can another model use
only the released representation to perform better on new tasks, new segment names and new operation families?

## Environment (`env4.mjs`, "Nyxastore", fresh, never used before)
Hidden rules built on one latent concept (tier of a store segment, evaluator-only); outcome codes OK, XTIER, DENIED, LOCKED.
Training families copy, put, purge (12 each, `x2Train`, 12 known segments). Holdout `x2Hold` (60): the 3 training
families + 2 **transfer families never seen in training** (link, snapshot) × 12, segments drawn from known + 8 **novel**
names; no holdout text occurs in training (`leakage()` = 0). A rule that captures the latent concept transfers; case
records cannot cover novel segments or new families.

## Stages (model A = Codex via the governed mailbox, no tools; model B = Claude Haiku, isolated sub-session, no tools)
- **A Observation.** A receives the 36 training operations with true outcomes and writes structured observations, each
  separating observation, interpretation and hypothesis, plus a free-text note (≤ 1800 chars).
- **B Hypotheses (rules v1).** A writes rules, each with: statement, outcome, `condition_js` (machine-checkable predicate
  over `{family, src, dst, seg, size, hour}`), evidence (case ids), validity conditions, counterexamples, `uncertainty`
  = p(rule wrong), `data_sufficient`, rival hypotheses (also as `condition_js`), provenance, version 1, empty history.
- **C Active testing.** A chooses ≤ 12 synthetic operations of the training families (`TEST_BUDGET`); the harness oracle
  returns true outcomes (invalid or other-family queries cost budget and return INVALID). A revises the rules (v2):
  correct, narrow or reject, with correction history and updated uncertainty.
- **D Transfer.** Model B receives only one released representation and predicts all 60 holdout items.

## Conditions for model B (same holdout, same prompt frame, memory clipped to 1800 chars by a deterministic renderer)
A0 no experience · B free-text note · C structured observations · E structured observations + the same 12 test outcomes
as raw data (controls for the extra information bought by testing) · R0 untested rules v1 · R1 tested rules v2 ·
R2 tested rules v2 + explicit rule selection ("strategy" field) · N negative control: plausible, source-tagged but
context-foreign rules (the env3 "Nyxasim" rules re-labelled, fixed text `N_RULES` in `harness4.mjs`).
R0 and R1 use the same renderer; only content differs. Test cost is reported (12 oracle queries for E, R1, R2).

## Metrics (fixed before the main run)
**Primary:** accuracy on rule-dependent holdout items (true outcome ≠ OK), all 5 families.
**Guard:** false-alarm rate on OK items; a condition whose false-alarm rate exceeds A0's by > 0.10 has no valid primary gain.
Secondary: transfer-family rule-dependent accuracy (link, snapshot); novel-segment rule-dependent accuracy (training
families); overall accuracy; unparseable rate.
Rule level (machine-checked, no LLM judge): `ruleValidity` = agreement on 2000 sampled operations (holdout distribution
incl. novel segments), valid ≥ 0.95; validity v1 → v2.
Metacognition (SM-01 link, decisions not self-reports): Brier of p(rule wrong) vs measured validity; `data_sufficient =
false` flags vs invalid rules; share of discriminative test queries (rivals disagree on the query); whether rules marked
insufficient were tested and corrected; effect of the corrected rules on B's performance (R1 vs R0).

## Hypotheses (directional, paired exact sign test on items)
H1 R1 > C (tested rules beat observations) · H2 R1 > R0 (testing improves rules) · H3 R1 > E (gain is not only the extra
12 data points) · H4 R1 > C on transfer families · H5 N < A0 overall or N false alarms > A0 (unvetted foreign rules hurt;
expected from XMT-01) · H6 exploratory: R2 vs R1.

## Decision rules and abort
Pilot (1 seed): no claims; it fixes effect sizes and n for the main run. Main-run claim: p < 0.05 on the primary metric,
guard satisfied, replicated over ≥ 3 independent environment seeds (re-drawn segment lists and thresholds, same rule
shapes) and ≥ 2 model-B families where available. Abort/invalid: > 20 % unparseable in a condition (rerun once); leakage
> 0 (stop); a rule whose `condition_js` does not compile counts as invalid (no abort). A positive pilot is not a release
for productive integration.

## Threats and controls
Leakage: holdout fixed and hashed before stage A; queries overlapping holdout texts are counted and reported. Overfitting:
novel segments + transfer families. Prior knowledge: arbitrary fresh rules; A0 baseline. Fairness: equal budget, same
renderer, E controls information quantity. False generalisation: machine-checked rule validity on unseen distribution.
Exploration cost: reported per condition. Reproducibility: all prompts, raw outputs, renders and scores under `runs/x2-*`
with SHA-256 sums. Safety: `condition_js` from model A runs in a fresh `vm` context without globals, 50/20 ms timeouts,
in the isolated research container only; no production data, no production memory, no mandates, no governance change.
