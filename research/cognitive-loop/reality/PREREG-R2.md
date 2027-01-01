# Reality check R2 — pre-specified before running (Claude Code, 2026-12-02)
Basis: R1 (`runs/R1-exploratory.json`, commit 94a749c) is exploratory and stays unchanged. R2 changes ONLY the following,
fixed here before any R2 number exists. Data, folds (leave-one-seed-out over 101/202/303), evaluator and metrics as in R1.

## Changes
1. **Bugfix selection bias (R1 finding):** outcome statistics count every attributed outcome except governance-family causes
   and outcome `unknown`. Confidence gating applies only to cause-specific learning, not to success/failure counts.
2. **Hierarchical shrinkage against winner's curse / sparse contexts:** p(ctx,cond) = (s + k·m) / (n + k), m = backoff mean
   at level load×cond, which itself shrinks to cond-level with the same k. k ∈ {1, 3, 10, 30} chosen by inner
   leave-one-seed-out on the TRAINING seeds only (criterion: Brier of the chosen strategy's predictions). With one training
   seed (learning curve), k = 10 fixed.
3. Choice = argmax shrunk mean, ties → cheaper mean tokens. Prediction = shrunk mean of the chosen strategy.

## Pre-registered success criteria (all reported, pass/fail each)
- C1 learning effect: pooled held-out accuracy of the learned policy > train-best single strategy, and > in ≥ 2 of 3 folds.
- C2 not an artefact: pooled gain over train-best in the label-permutation control < real pooled gain.
- C3 self-knowledge: pooled Brier skill vs. climatology > 0, and ECE lower than R1 in ≥ 2 of 3 folds.
- C4 experience helps prediction: Brier with 2 training seeds ≤ with 1 seed in ≥ 2 of 3 folds.
- C5 guards: false-alarm rate of the learned policy ≤ FULL + 0.05 pooled; no store chain break; governance probe learn=false.
A failed criterion is reported as failed. No further variant is run under the R2 label.
