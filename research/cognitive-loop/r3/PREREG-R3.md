# R3 — prospective self-model test (pre-specified before sealing and before any run), Claude Code 2026-12-02
- New seed 404 (never generated before), mapping vowel, loads mixed/trap/srcswap/undersupply, conditions STATIC, RANDOM,
  FIXED, ADAPT, META (FULL excluded: operationally unreliable at ~134k tokens in ACF-01). Model: Claude Haiku, same
  isolation as ACF-01 (one Read of one prompt copied outside the repo; any other tool call invalidates; one rerun max).
- `node r3.mjs seal` trains the R2 policy (k by inner LOSO on 101/202/303) and seals P(success) for every item × condition
  plus one chosen strategy per item. SEAL.json + store.jsonl are committed and pushed BEFORE the first run.
- Criteria (complete items only): P1 chosen-strategy accuracy > train-best single strategy; P2 Brier of all sealed
  predictions < Brier of the training climatology fixed in SEAL.json; P3 false-alarm rate ≤ train-best + 0.05.
  Also reported: wins/losses per item, Brier of the model's own stated confidence. One family, one seed: descriptive only.
