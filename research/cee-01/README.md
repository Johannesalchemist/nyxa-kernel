# CEE-01 / ACS: Counterfactual Estimation & Adaptive Counterfactual Simulation

Status: **research result, synthetic only, not production-eligible.** Code: `modules/cognition/counterfactual/cee.mjs`.

## Question
Can adaptive selection between mathematical reconstruction (cheap) and targeted simulation (1 compute unit), combined with
mutual improvement (simulation results train the counterfactual models; real data calibrate the simulator),
achieve better quality at the same compute, or the same quality with less compute?

## Design (pre-registered: `criteria.json`, `criteria-01b.json`, SHA in `PRE-REGISTRATION*.sha256`)
- Models: additive, weighted (action-specific effects, inverse-propensity weights), learned (+ local residual learner); model choice per cycle via validation on real data.
- 5 scenarios: clean, simulator model error, unknown perturbation (not in the simulator), distribution shift, combined. 10 seeds each, 5 learning cycles, 150 counterfactual queries per cycle, independent holdout set (never simulated or trained on).
- Comparisons with identical information and identical simulation calls per cycle: reconstruction only, simulate-first, random + feedback, uncertainty without feedback; 2 ablations.
- Independent evaluation: `evaluate.mjs` recomputes everything from the raw per-query logs (does not import harness or model code). Red team: `redteam.test.mjs` (budget accounting, leakage, identical information, adversarial simulator, no oracle).

## Results
| Study | Candidate | H1 equal compute | H2 half the compute | H3 mutual improvement | HURT vs. R0 | Verdict |
|---|---|---|---|---|---|---|
| CEE-01 (seeds 101–110) | ACS (with simulator correction) | ✘ +0.026 MAE [0.016, 0.035] | ✘ 1/5 | ✔ 5/5 | none | **not accepted** |
| CEE-01b (seeds 201–210) | ACS-lite (uncertainty-targeted simulation + feedback; post hoc from the CEE-01 ablation) | ✔ −0.0096 MAE [−0.0155, −0.0038], 4/5 scenarios | ✘ 2/5 | ✔ 5/5 | none | **accepted (synthetic)** |
| CEE-01b secondary | ACS_v2 (gated correction, de-noised error estimates) | ✘ −0.0039 [−0.0096, 0.0019] | ✘ 1/5 | ✔ 5/5 | none | reported only |

## Findings
1. **The gain comes from feedback, not from the "intelligent" route choice.** Uncertainty-targeted simulation whose results flow back into the models beats every equal-compute baseline (strongest under distribution shift: −0.030 MAE).
2. **Explicit simulator correction hurts at small overlap:** too many parameters for too few calibration points, and calibration simulations consume calls.
3. **Self-knowledge was the actual weak point:** error estimates measured against noisy real data, and calibrated on logged (confounded) actions, systematically underestimate the counterfactual error. Representative is only the error on earlier targeted simulations (implemented in ACS_v2, not yet sufficient).
4. Model and simulation improve each other over the cycles in all scenarios (H3), and reconstruction alone is always worse.

## Limits
Synthetic world, small effect (~4 % relative), significant per scenario only in S0 and S3, H2 not met; ACS-lite is a post-hoc candidate (confirmed on fresh seeds). Production requires an external (non-synthetic) holdout.

## Integration (`integrate.mjs` -> `results/integration-01b.json`), existing interfaces only, nothing sent
Evidence Passport (`productionEligible: false`) · Strategy-Evolution candidate `strat-acs-lite-uncertainty-sim-feedback` (status `simulated`) · governed memory-candidate proposal (not sent; gamma + human grant) · ModeSelector measurements (reconstruct = direct, simulate = explore) · Sophia `developmentOpportunities` · self-model draft (only after an external holdout).
Note: the Strategy-Evolution guard against authority vocabulary fired on "budget" (compute sense); the strategy text says "simulation calls".

## Next steps
External holdout with real counterfactual data (e.g. logged A/B decisions with known outcomes), a learnable error model on simulated pairs (ACS_v2 → v3), and H2 with an adaptive per-cycle number of calls.
