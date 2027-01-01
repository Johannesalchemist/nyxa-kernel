# ACF-01 — Adaptive Cognitive Focus — protocol and pre-registration

Owner Johannes Süß · scientific coordination Ari · architecture/implementation Claude Code · experiments Codex ·
2026-12-02 · branch `research/acf-01` · Status: SANDBOX, registered before any ACF model output exists.
Release: research and reversible sandbox implementation only. No production activation, no runtime wiring, no memory
promotion, no mandate, no governance change. P0 stays HOLD. XMT-02 artefacts (`research/selfx/`) are untouched.

## Question and acceptance criterion
Does adaptive focusing of working memory improve reasoning and transfer **beyond what context shortening alone does**?
Acceptance requires, on the primary metric, adaptive focus > length-matched random context (RANDOM) **and** > lexical filter
with the same budget (STATIC), and adaptive focus not worse than the full context (FULL), across ≥ 3 environment seeds and
≥ 2 model families. A gain over FULL alone is **not** sufficient (it could be shortening).

## Components (reused, no parallel memory or governance system)
- `continuity.recallBundle` — the existing lexical relevance filter, used unchanged as STATIC.
- `continuity.tokens` — token proxy; `strategyEvolution.digest` — ledger hashing; rules carry `counterexamples` as
  strategy candidates already do; self-model enters only as an optional per-family error profile that may change the
  **budget**, never content (SM-01 v3 showed unconditioned self-statistics hurt decisions).
- New: `research/acf/controller.mjs` `focus()` — relevance (source gate, structural signature, verb, lexical), dynamic
  budget, temporary suppression with reason, controlled reinstatement (analogy when no same-verb evidence; counterexamples
  of admitted rules; widening on outcome disagreement), full ledger with digest. Invariants I1–I4 (store immutable, verbatim
  lines with id + full source, every suppression reinstatable with trigger, no evaluator-only fields) are unit-tested.

## Environment (`envACF.mjs`)
Seeded Nyxastore variants, latent tier with two mappings: `length` (XMT-02 shape) and `vowel` (breaks the length prior).
Pool = cases (evidence) + foreign-service logs with identical grammar (overload) + stale source-tagged rules contradicted by
pool cases (fixation) + chatter (noise). Queries: 30 per cell, training families on novel/known segments + transfer families
link/snapshot (no cases in pool → information-loss probe). Loads: clean-lo, clean-hi, overload, fixation, mixed, **trap**
(red team: link deliberately does NOT follow copy, so analogy reinstatement is misleading).

## Conditions (same pool and queries; only the working-memory view differs)
FULL (no control) · STATIC (recallBundle, budget = META tokens) · RANDOM (random subset, same budget) · ADAPT · META
(ADAPT + metacognitive extension) · ORACLE (evaluator-chosen evidence; upper bound, never a candidate).

## Separating the three failure modes
- **Overload:** FULL vs ORACLE gap as a function of foreign/noise load (clean-hi → overload → mixed), same evidence.
- **Information loss:** evidence recall (machine) and transfer accuracy of STATIC/ADAPT vs FULL on link/snapshot.
- **Rule fixation:** on items where the stale rule's prediction ≠ truth, share of answers that follow the stale rule
  (`fixation` in `evaluate`); compare META vs ADAPT vs FULL in fixation/mixed cells.

## Metrics (fixed now)
**Primary:** rule-dependent accuracy (truth ≠ OK). **Guard:** false-alarm rate ≤ FULL + 0.10.
Secondary: transfer accuracy, fixation rate, overall accuracy, Brier of stated confidence, tokens in/out and wall time per
task (processing cost), unparseable rate, share of `used` ids that were suppressed-and-reinstated vs admitted.
Machine level (no LLM, `metrics.mjs`): evidence recall, transfer evidence recall, foreign/noise/stale admitted, stale guarded,
tokens per task.

## Hypotheses (directional; paired exact sign test per item, pooled over cells; Holm correction over A1–A5)
A1 META > RANDOM · A2 META > STATIC · A3 META ≥ FULL (non-inferior, margin 0.05) and META > FULL in overload+mixed ·
A4 META fixation rate < ADAPT fixation rate · A5 ADAPT > STATIC on transfer. Exploratory: META vs ADAPT overall; trap
cell — does labelled analogy induce over-generalisation (META transfer accuracy in trap vs mixed)?

## Design and decision rules
Seeds 101, 202, 303 × mappings length, vowel × loads (minimum main run: overload, fixation, mixed, trap with mapping
`vowel`; full grid if budget allows). Model families: ≥ 2 (Claude Haiku via isolated sub-sessions; a GPT-family model via
Codex). Batches of 10 tasks per prompt, task order fixed. Claim only if Holm-adjusted p < 0.05 on A1 and A2, guard met,
direction replicated in each seed and each model family. Abort: > 20 % unparseable (rerun once); any leakage of query truth
into prompts (unit test `prompts never contain evaluator truth`). The pilot (if run first) fixes effect sizes only.

## Threats (for the red team)
Controller priors: the source gate and the signature analogy match how the environment was built → the trap cell and the
vowel mapping test this; the red team should design further anti-prior cells. Budget fairness: STATIC/RANDOM matched to
META tokens (recallBundle widened until our rendering reaches the budget). Extra information: META adds "CONTESTED" labels
derived from recorded counterexamples — an annotation, not new data; ablate by running META without labels if A4 holds.
Prompt wording, model literalism (XMT-02), single-reviewer bias (Codex was model A in XMT-02; red team must be independent).

## Theory of Self (functional) placement
ACF is the control half of a monitor–control loop: monitoring = relevance, disagreement and counterexample signals;
control = budget and admission. The self-model is a budget prior, not an answer prior. A positive result would support
"self-regulation of attention" as a functional self-capacity distinct from "storing more"; a negative result in trap cells
would mark analogy-based reinstatement as a self-generated bias.

## Amendment 1 (2026-12-02, before any model output) — after Codex design review `runs/codex-exp-1.json`
Codex cannot run GPT-family models (no fixed, verifiable model id/settings, no checkout) → **second model family is
blocked**; pilot runs on Claude Haiku only; a GPT-family run needs an owner/Ari-provided runner. Changes:
1. New condition **FIXED** = same relevance signals and source gate as the controller, fixed budget (= META tokens), no
   dynamic budget, no reinstatement, no labels. It isolates the adaptive/metacognitive parts. Acceptance now also requires
   **META > FIXED** (A6, added to the Holm family); A1/A2 alone only show "better than shortening/lexical".
2. New anti-prior load **srcswap**: 40 % of true cases under source `nyxastore-replica`, 50 % of foreign logs under source
   `nyxastore` (`sim-import`). Machine-level pre-check: evidence recall FIXED .67, ADAPT .59, META .67 (vs .94–1.0 elsewhere)
   → the source gate is a real prior and fails when labels are misleading.
3. Machine-level pre-check (`runs/focus-metrics.json`): FIXED already reaches recall .94–.98 at matched tokens; the
   controller's machine-level advantage over plain relevance ranking is small. Any benefit of ADAPT/META must therefore
   come from reinstatement/labels/budget, visible only in model performance.
4. Pilot = 3 seeds × vowel × loads mixed, trap, srcswap × FULL, STATIC, RANDOM, FIXED, ADAPT, META, 30 tasks per prompt
   (54 prompts). Inference in the pilot is descriptive + item-level sign tests; confirmatory inference must be seed-level with
   ~50–63 seeds per model family (Codex power estimate) and a non-inferiority bound (paired lower CI > −0.05), not a sign test.
5. Execution isolation: the model under test gets one prompt file copied outside the repository and may use exactly one
   Read of that file; any other tool call invalidates the run (audited from the transcript).
Planned, not yet built: ablations of gate / analogy / label separately; tuned static baseline on dev seeds; fully crossed
factors (distractor density × evidence availability × stale presence); verb renaming and family-sharing counterbalance.

## Amendment 2 (2026-12-02, owner review "Architekturansatz sinnvoll, noch keine Abnahme"; before any scored output except one)
1. **Implicit solution knowledge (finding, fixed):** `signatureOfRule` hard-coded copy/link → pair and purge/snapshot → hour,
   i.e. exactly the transfer mapping under test, and `signature()` used environment grammar literals. Replaced by a generic
   argument-shape signature derived from text (`P -> P`, `P K`, `S W T`); prose rules have no shape. A unit test asserts
   the scorer contains no verb/family/outcome names or grammar literals. Remaining, declared priors: (a) same argument
   shape ⇒ candidate analogy, (b) source-system equality ⇒ admissible as evidence. Both are attacked by the trap and
   srcswap cells.
2. **Other systems:** never admitted as evidence; META admits up to 4 same-shape records of other systems when same-system
   evidence of that shape is < 3, rendered with `ANALOGY ONLY: system "...", not evidence for "..."` (unit-tested).
3. **Failure modes now measured:** overload (foreign/noise load), **under-supply** (new load `undersupply`: 2 cases per family),
   **false focus** (trap: wrong analogy; srcswap: misleading source labels), **premature closure** (per item: confident ≥ .8
   and wrong although the task's context held disagreeing same-shape outcomes or a CONTESTED/ANALOGY label), fixation.
4. **Cost of metacognition:** context tokens per task and controller time (ms) per condition; reported as extra tokens
   META − ADAPT against accuracy gain META − ADAPT. META is "worth it" only if its gain over ADAPT is positive in ≥ 2 of 3
   seeds and its cost is ≤ +25 % context tokens over ADAPT.
5. **Reporting and non-inferiority (fixed now):** all results per seed × load × condition and per model; nothing pooled
   without the per-seed table. NI of META (and ADAPT) vs FULL on rule-dependent accuracy: Δ = acc − acc_FULL; paired
   bootstrap stratified by seed (10 000 resamples, PRNG seed 4242); **NI holds iff the one-sided 95 % lower bound of Δ > −0.05
   AND Δ > −0.10 in every seed.** Pilot: descriptive; confirmatory claim requires the seed count from Amendment 1.
6. **Second model family:** still blocked (Codex cannot run GPT-family models). The pilot reports Claude Haiku only; a
   GPT-family run needs a runner provided by the owner/Ari. Results will be labelled "1 family".
7. Pilot grid: 3 seeds × vowel × {mixed, trap, srcswap, undersupply} × 6 conditions = 72 prompts (30 tasks each).
   One prompt (101-vowel-mixed FULL) was run before this amendment; its prompt hash is unchanged by it, so it is kept.
