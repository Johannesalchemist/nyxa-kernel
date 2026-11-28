/**
 * CEE-01 harness (pre-registered, see criteria.json + PRE-REGISTRATION.sha256). SYNTHETIC world, labelled as such.
 * Per seed and scenario, all methods get IDENTICAL information (same initial logs, same per-cycle real logs, same
 * work queries) and the SAME simulation budget per cycle. The holdout query set is never simulated and never trained on.
 * Raw per-query logs are written so an independent evaluator can recompute every metric (evaluate.mjs).
 */
import { rng, gauss, fitModel, ensemble, selectModel, fitSimCorrection, fitSimCorrectionGated, calibrateReconstruction, calibrateReconstructionVar, decideRoutes, COST } from "../../modules/cognition/counterfactual/cee.mjs";

export const D = 4, K = 4;
const mean = (a) => a.reduce((s, v) => s + v, 0) / (a.length || 1);

/** Ground-truth world. Scenario flags: simError, perturbation (unknown to sim + initial logs), shift (test contexts). */
export function makeWorld(seed, sc) {
  const r = rng(seed * 7919 + 13);
  const alpha = [0, 0.8, -0.4, 0.5].map((v) => v + 0.2 * gauss(r)), beta = Array.from({ length: K }, (_, a) => Array.from({ length: D }, () => a ? 0.6 * gauss(r) : 0));
  const tau = (x, a, cycle) => alpha[a] + beta[a].reduce((s, b, i) => s + b * x[i], 0) + (a ? 0.5 * Math.sin(2 * x[a % D]) : 0)
    + (sc.perturbation && a === 3 && cycle >= 1 ? 0.7 : 0);
  const g = (x, a, cycle = 99) => 1.0 * x[0] - 0.5 * x[1] + 0.3 * x[2] * x[3] + tau(x, a, cycle);
  const simBias = (x, a) => sc.simError ? (a === 1 || a === 2 ? 0.45 * x[1] + 0.25 : 0.1) : 0;
  return {
    truth: g,
    // the simulator models the world as specified at design time: it never knows the unknown perturbation
    simulate: (x, a, rs) => g(x, a, 0) + simBias(x, a) + 0.08 * gauss(rs),
    observe: (x, a, rs, cycle) => g(x, a, cycle) + 0.3 * gauss(rs),
    context: (rs, test) => Array.from({ length: D }, () => gauss(rs) + (test && sc.shift ? 0.9 : 0)),
    // confounded logging policy: favours action 1 when x0 high, action 2 when x1 high
    logAction: (x, rs) => { const z = [0, 1.2 * x[0], 1.2 * x[1], -0.3].map(Math.exp); const t = z.reduce((s, v) => s + v, 0); let u = rs() * t;
      for (let a = 0; a < K; a++) { u -= z[a]; if (u <= 0) return a; } return K - 1; },
  };
}

/** Methods with identical inputs. `cfg` = {model, select, feedback, correct, calibrate, budgetUse}. */
export const METHODS = Object.freeze({
  R0_reconstruct_only:   { model: "best", select: "none" },
  B1_sim_first_nofb:     { model: "best", select: "first" },
  B2_random_sim_fb:      { model: "best", select: "random", feedback: true },
  B3_uncert_sim_nofb:    { model: "best", select: "uncertainty" },
  ACS:                   { model: "best", select: "acs", feedback: true, correct: true, calibrate: true },
  ACS_v2:                { model: "best", select: "acs", feedback: true, correct: "gated", calibrate: "simpairs", calib: [0.2, 0.05] }, // CEE-01b revision
  ABL_acs_no_correction: { model: "best", select: "acs", feedback: true, correct: false, calibrate: false },
  ABL_acs_additive_only: { model: "additive", select: "acs", feedback: true, correct: true, calibrate: true },
});

export function runOne({ seed, scenario, method, cycles = 5, nInit = 300, nRealPerCycle = 40, nWork = 150, nHoldout = 300, budget = 30 }) {
  const sc = scenario.flags, W = makeWorld(seed, sc), cfg = METHODS[method];
  // identical streams for every method: each stream has its own seeded RNG
  const rData = rng(seed * 31 + 1), rWork = rng(seed * 31 + 2), rHold = rng(seed * 31 + 3), rSim = rng(seed * 31 + 4), rPick = rng(seed * 31 + 5);
  const obs = (cycle, n) => Array.from({ length: n }, () => { const x = W.context(rData, false); const a = W.logAction(x, rData); return { x, a, y: W.observe(x, a, rData, cycle), source: "real", cycle }; });
  const holdout = Array.from({ length: nHoldout }, () => { const x = W.context(rHold, true); return { x, a: Math.floor(rHold() * K) }; });
  let rows = obs(0, nInit); const overlap = []; const simPairs = []; /* (pre-simulation prediction, corrected simulation) on work-like queries */ const log = { seed, scenario: scenario.id, method, budget, cycles: [] }; let compute = 0;
  for (let c = 1; c <= cycles; c++) {
    rows = rows.concat(obs(c, nRealPerCycle)); // new real evidence (incl. the unknown perturbation, if any)
    const ranking = cfg.model === "best" ? selectModel(rows, { K, seed: seed + c }) : [{ kind: cfg.model }];
    const kind = ranking[0].kind; compute += rows.length * COST.fitPerRow * 3 * 2;
    const ens = ensemble(kind, rows, { K, members: 5, seed: seed * 100 + c }); compute += ens.cost;
    const work = Array.from({ length: nWork }, () => { const x = W.context(rWork, true); return { x, a: Math.floor(rWork() * K) }; });
    // simulator calibration (ACS only): spend a small part of the budget on overlap points with real outcomes
    let calibUsed = 0;
    if (cfg.correct) { const [f1, fN] = cfg.calib ?? [0.3, 0.1]; const nCal = c === 1 ? Math.round(budget * f1) : Math.round(budget * fN);
      const recent = rows.filter((r) => r.source === "real" && r.cycle === c - 1 || r.source === "real" && r.cycle === c);
      for (let i = 0; i < nCal && i < recent.length; i++) { const p = recent[Math.floor(rPick() * recent.length)]; overlap.push({ x: p.x, a: p.a, y: p.y, sim: W.simulate(p.x, p.a, rSim) }); calibUsed++; } }
    const OBS_VAR = 0.09; // declared measurement-noise specification of the real outcome sensor (assumption, documented)
    const corr = cfg.correct === "gated" ? fitSimCorrectionGated(overlap, { K, obsNoiseVar: OBS_VAR }) : cfg.correct ? fitSimCorrection(overlap, { K }) : { correct: (s) => s, sd: 0.08 };
    // reconstruction error calibration on held-aside real rows (out-of-sample for this ensemble)
    let expectedRecErr = (sd) => 0.3 + 3 * sd;
    if (cfg.calibrate) { const real = rows.filter((r) => r.source === "real" && r.cycle === c).slice(0, 40); const sub = ensemble(kind, rows.filter((r) => !(r.source === "real" && r.cycle === c)), { K, members: 5, seed: seed + c });
      const pts = real.map((r) => { const p = sub.predict(r.x, r.a); return { sd: p.sd, err: Math.max(0, Math.abs(p.mu - r.y) - 0.24) }; }); // remove obs-noise share (E|N(0,.3)|)
      expectedRecErr = cfg.calibrate === "simpairs" ? (simPairs.length >= 8 ? calibrateReconstructionVar(simPairs.slice(-120), { obsNoiseVar: Number.isFinite(corr.sd) ? corr.sd ** 2 : 0 }) : () => Infinity)
        : cfg.calibrate === "var" ? calibrateReconstructionVar(real.map((r) => { const p = sub.predict(r.x, r.a); return { sd: p.sd, sq: (p.mu - r.y) ** 2 }; }), { obsNoiseVar: OBS_VAR })
        : calibrateReconstruction(pts); compute += sub.cost; }
    const left = budget - calibUsed; const predict = (x, a) => ens.predict(x, a);
    let routes;
    if (cfg.select === "acs") routes = decideRoutes(work, { predict, expectedRecErr, simSd: corr.sd, budget: left });
    else { const base = work.map((q, i) => { const p = predict(q.x, q.a); return { i, mu: p.mu, sd: p.sd, route: "reconstruct" }; });
      let chosen = [];
      if (cfg.select === "first") chosen = base.slice(0, left); else if (cfg.select === "random") chosen = [...base].sort(() => rPick() - 0.5).slice(0, left);
      else if (cfg.select === "uncertainty") chosen = [...base].sort((p, q) => q.sd - p.sd).slice(0, left);
      const ids = new Set(chosen.map((s) => s.i)); routes = base.map((s) => ({ ...s, route: ids.has(s.i) ? "simulate" : "reconstruct" })); }
    const answers = routes.map((rt) => { const q = work[rt.i]; let ans = rt.mu, simRaw = null;
      if (rt.route === "simulate") { simRaw = W.simulate(q.x, q.a, rSim); ans = cfg.correct ? corr.correct(simRaw, q.x, q.a) : simRaw; }
      if (rt.route === "simulate" && cfg.calibrate === "simpairs") simPairs.push({ sd: rt.sd, sq: (rt.mu - ans) ** 2 });
      return { x: q.x, a: q.a, route: rt.route, answer: ans, truth: W.truth(q.x, q.a, c), simRaw }; });
    const simsUsed = calibUsed + answers.filter((a) => a.route === "simulate").length; compute += simsUsed * COST.simulate + answers.length * COST.predict * 5;
    if (cfg.feedback) { const wS = cfg.correct && Number.isFinite(corr.sd) ? 0.09 / (0.09 + corr.sd ** 2) : 1; // sim rows vs. real rows (obs noise 0.09)
      for (const a of answers) if (a.route === "simulate") rows.push({ x: a.x, a: a.a, y: a.answer, w: wS, source: "sim", cycle: c }); }
    // holdout: model quality only (never simulated, never trained on); refit after feedback for the next cycle
    const post = fitModel(kind, rows, { K }); const hold = holdout.map((h) => Math.abs(post.predict(h.x, h.a) - W.truth(h.x, h.a, c)));
    log.cycles.push({ cycle: c, model: kind, simsUsed, calibUsed, compute: +compute.toFixed(4), simCorrSd: corr.sd,
      workAbsErr: answers.map((a) => +Math.abs(a.answer - a.truth).toFixed(5)), workRoutes: answers.map((a) => a.route), holdoutAbsErr: hold.map((v) => +v.toFixed(5)),
      workMAE: +mean(answers.map((a) => Math.abs(a.answer - a.truth))).toFixed(5), holdoutMAE: +mean(hold).toFixed(5) });
  }
  return log;
}

export const SCENARIOS = Object.freeze([
  { id: "S0_clean", flags: {} },
  { id: "S1_sim_model_error", flags: { simError: true } },
  { id: "S2_unknown_perturbation", flags: { perturbation: true } },
  { id: "S3_distribution_shift", flags: { shift: true } },
  { id: "S4_combined", flags: { simError: true, perturbation: true, shift: true } },
]);
