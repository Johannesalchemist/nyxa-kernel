# D5 — Integration evidence for the reference chain (2026-12-02, code on branch + live read-only reads)

Reference chain under test: Evidence → CandidateStore → hypothesis testing → strategy memory → retrieval → self-model →
strategy application → outcome evaluation. Basis: Architecture Evidence Matrix (`EVIDENCE-MATRIX.md`).

| Link | Existing component | Verified how | State |
|---|---|---|---|
| Evidence → CandidateStore | `nyxa_memory_store_candidate` (γ-gated proposal); `continuity.toCandidateProposal`, `epistemicEvolution.toCandidateProposal`, `strategyEvolution.adoptionProposal` all emit this proposal | live read `nyxa_memory_recall_candidates`: 3 pending `observation` candidates (fi-01, fi-02 order chain, 2026-11-30), none promoted | **CONNECTED** (writes exist), no promotions |
| CandidateStore → hypothesis testing | `strategyEvolution.createCandidate` (≥ 2 SRM experiences, preconditions, limits, counterexamples, uncertainty) → `shadowEvaluate` (holdout, transfer, ablation, independent evaluator, blocks on open counterexamples / transfer regression) | code read; module tests 5/5 + 3 harness cases | **IMPLEMENTED, NOT CONNECTED**: no runner feeds candidates into `shadowEvaluate`; rules are not machine-checkable (procedure is text) |
| hypothesis testing → strategy memory | `adoptionProposal` → `memory:/candidate` type `process_pattern` → γ → human grant; `recordAdoption` requires decider ≠ author | code read | **IMPLEMENTED**, never exercised live (0 `process_pattern` candidates) |
| strategy memory → retrieval | `continuity.recallBundle` (trusted/validated split, UNVERIFIED side channel), `transfer.transferBundle`; `strategyEvolution.selectStrategy` / `activationBundle` | code read; continuity 7/7 | **EXPERIMENTAL**, not activated (M10); retrieval is lexical, not condition-aware |
| retrieval → self-model | runtime `nyxa_self_model_read`; README of strategy-evolution names `self-model:/capability_limitation` as open | live read: `capability_limitations: []` | **NOT CONNECTED** (empty, no producer) |
| self-model → strategy application | none | — | **MISSING**; SM-01 v3 shows that an unconditioned self-statistic harms decisions |
| application → outcome evaluation | `strategyEvolution.observe` / `regressionWatch` / `regretProfile`; admin receipts + audit for effects | code read | **IMPLEMENTED for research harnesses**, no live task stream |

## Findings
1. The chain exists as components; the only live link is Evidence → CandidateStore. Nothing turns candidates into tested
   strategies, nothing consumes strategies at decision time, and the self-model has no measured content.
2. A separate memory or governance system is **not** needed: `strategyEvolution` already models candidate → shadow
   evaluation → governed adoption via the existing candidate store, with the invariants XMT-02 asks for (provenance,
   counterexamples, uncertainty, versioned revision, independent evaluator, no self-adoption).
3. Gap that XMT-02 isolates: candidates carry text procedures, so validity can only be measured by running tasks;
   XMT-02's `condition_js` + `ruleValidity` makes a rule checkable against an environment model or recorded outcomes.

## Smallest safe integration step (research-side, no runtime change; not yet a release)
Add an optional `check` field to `strategyEvolution.createCandidate` (pure predicate + declared feature schema) and a
`validateOnRecords(strategy, outcomes)` function that scores the predicate against recorded, source-tagged outcomes in a
sandboxed `vm` (as in `harness4.ruleValidity`); its result is written into `evaluations` and an invalid rule blocks
`adoptionProposal` like an open counterexample. This touches only `modules/cognition/strategy-evolution` (EXPERIMENTAL,
not wired to the runtime), needs no new store, no mandate and no governance change. Wiring it to live data (runtime
outcomes → candidate → validation → `process_pattern` adoption → recall) remains a separate, owner-approved step and is
justified only if the XMT-02 main run confirms H1–H3.
Rule from the order: a stored experience is never treated as a general strategy because of storage or provenance alone —
`recallBundle` keeps unvalidated records in the UNVERIFIED channel, and adoption requires validation + γ + human grant.
