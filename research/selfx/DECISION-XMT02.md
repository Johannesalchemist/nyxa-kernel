# XMT-02 — D6 effect vs. baselines and D7 decision memo (pilot, 1 seed, 1 model-B family; 2026-12-02)

## D6 Effects (model B = Haiku, 60 holdout items, 31 rule-dependent; Wilson 95 % CI; paired exact sign tests)
| Cond | rule-dep | CI95 | false alarms | overall | transfer rd /11 | novel rd /9 |
|---|---|---|---|---|---|---|
| A0 none | 8/31 | .14–.43 | 8/29 | .483 | 2 | 2 |
| B free note | 9/31 | .16–.47 | 7/29 | .517 | 1 | 6 |
| C observations | 16/31 | .35–.68 | 0/29 | .750 | 0 | 6 |
| E obs + raw tests | **29/31** | .79–.98 | 3/29 | **.917** | **11** | 8 |
| R0 rules v1 | 18/31 | .41–.74 | 0/29 | .783 | 2 | 6 |
| R1 rules v2 | 17/31 | .38–.71 | 0/29 | .767 | 0 | 7 |
| R2 v2 + strategy | 17/31 | .38–.71 | 0/29 | .767 | 0 | 7 |
| N foreign rules | 13/31 | .26–.59 | 4/29 | .633 | 5 | 4 |
Significant: E>C (13:0, p=.0002), E>R1 (12:0, p=.0005; transfer 11:0, p=.001), R0>A0 (13:3, p=.02), C>A0 overall (19:3, p=.0009).
Not significant: R1 vs C, R1 vs R0, R2 vs R1 (identical), N vs A0.

## D7 Decision memo
**Shown (pilot level):** structured representations beat none/free text and cut false alarms to 0; active testing made model A's
uncertainty better calibrated (Brier .26 → .12) and corrected one rule partially (purge .70 → .82); queries were mostly discriminative.
**Refuted for this setup:** "tested rules transfer better" (H1–H4). Rules v2 were no better than v1 or plain observations and
transferred nothing to new families; the same 12 test outcomes as raw data (E) were far more useful. H5 not reproduced (foreign
rules did not hurt here). Explicit strategy selection (R2) changed nothing.
**Mechanism:** (1) the rule writer under-explored (5/12 queries) and stopped at invalid rules flagged `data_sufficient:false`;
(2) rules were scoped to the families they were learned on, and the receiver applied scope literally → zero transfer;
(3) raw cases let the receiver form its own latent abstraction (segment-length tier) and apply it across families.
Compression into rules lost exactly the information transfer needed.
**Open:** replication (≥3 env seeds, ≥2 model-B families – required before any claim); whether forcing budget exhaustion or a
"scope generalisation" step fixes (1)/(2); whether rules + supporting cases beats cases alone.
**Consequence for integration:** no productive integration is justified. The pilot argues *against* storing distilled
strategies without their evidence. The only justified next step stays research-side: the `check` predicate +
`validateOnRecords` in `strategyEvolution` (INTEGRATION-XMT02.md), extended so that a candidate always carries its source
records and an invalid check blocks adoption. Prepared as a separate approvable item; not applied. P0 stays HOLD.
## D4 Independent review (Codex, m-36dc1134, result_sha256 122a6dd3; conflict of interest: Codex was model A)
Verdict: descriptive evidence favours raw oracle outcomes (E); cause and reproducibility unresolved. Agrees: no benefit shown
for rule revision, strategy field or rule memory; calibration improved. **Corrects this memo:** the mechanism ("E found the latent
tier", "compression caused the loss") is a hypothesis, not shown by aggregate scores — analogy from copy cases is an equally good
explanation. High-severity threats: provenance/leakage audit incl. both stage-C runs; unequal evidence (E had probe outcomes, R
lossy summaries — cross probe access × representation); single seed/model, endpoint naming and multiplicity. Medium: wording/length
cue as prior; exploration cost (adaptive vs fixed probes at matched counts). Integration: keep `strategyEvolution` research-only;
source records required; check + `validateOnRecords` in evaluation; separate held-out validation before any production use —
consistent with D7. A reviewer not involved in rule generation should repeat the review.
Main-run design changes adopted from D4: 2×2 probe access × representation (incl. rules + source cases), forced budget use vs
adaptive stop, scope-neutral rule wording, a latent mapping that breaks the length heuristic, ≥3 seeds, ≥2 model-B families,
paired item outcomes published, Holm correction over H1–H4.
