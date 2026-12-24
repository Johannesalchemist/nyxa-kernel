/**
 * NYXA CEE-01 / ACS — Counterfactual Estimation & Adaptive Counterfactual Simulation (2026-11-28 Europe/Berlin).
 * Owner: Johannes Suess. Generated with Claude Code. Research module; no store, no authority, no effects.
 *
 * Question: what would outcome y have been for context x under action a' (counterfactual), given confounded
 * observational logs and a costly, imperfect simulator?
 *   - three counterfactual models: additive, weighted (action-specific slopes + inverse-propensity weights),
 *     learned (weighted + local residual learner)
 *   - ACS: per query, choose mathematical reconstruction (cheap) or targeted simulation (1 compute unit)
 *     by expected error reduction, with a calibrated error model for both routes; may leave budget unspent
 *   - mutual improvement: real observations calibrate the simulator (bias model), corrected simulations
 *     train the counterfactual models (reliability-weighted pseudo-observations)
 * Everything here is deterministic given a seed. Results are SYNTHETIC unless an external data source is used.
 */
export const ROUTES = Object.freeze(["reconstruct", "simulate"]);
export const MODELS = Object.freeze(["additive", "weighted", "learned"]);
export const COST = Object.freeze({ simulate: 1, predict: 0.001, fitPerRow: 0.0001 }); // compute units (sim call = 1)

export function rng(seed) { let s = seed >>> 0; return () => { s = s + 0x6D2B79F5 >>> 0; let t = Math.imul(s ^ s >>> 15, 1 | s);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
export const gauss = (r) => { const u = Math.max(r(), 1e-12), v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
const mean = (a) => a.reduce((s, v) => s + v, 0) / (a.length || 1);

/** Weighted ridge regression: solve (X'WX + lambda I) b = X'Wy with Gaussian elimination (small dims). */
export function ridge(X, y, w, lambda = 1e-3) {
  const p = X[0].length, A = Array.from({ length: p }, () => new Float64Array(p + 1));
  for (let i = 0; i < X.length; i++) { const xi = X[i], wi = w ? w[i] : 1;
    for (let j = 0; j < p; j++) { const v = wi * xi[j]; A[j][p] += v * y[i]; for (let k = j; k < p; k++) A[j][k] += v * xi[k]; } }
  for (let j = 0; j < p; j++) { A[j][j] += lambda; for (let k = 0; k < j; k++) A[j][k] = A[k][j]; }
  for (let c = 0; c < p; c++) { let piv = c; for (let r = c + 1; r < p; r++) if (Math.abs(A[r][c]) > Math.abs(A[piv][c])) piv = r;
    [A[c], A[piv]] = [A[piv], A[c]]; const d = A[c][c] || 1e-12;
    for (let r = 0; r < p; r++) if (r !== c) { const f = A[r][c] / d; if (f) for (let k = c; k <= p; k++) A[r][k] -= f * A[c][k]; } }
  return Array.from({ length: p }, (_, j) => A[j][p] / (A[j][j] || 1e-12));
}
const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
const dist2 = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += (a[i] - b[i]) ** 2; return s; };

function features(kind, x, a, K) {
  const oh = Array.from({ length: K - 1 }, (_, i) => (a === i + 1 ? 1 : 0));
  if (kind === "additive") return [1, ...x, ...oh];
  const inter = []; for (let i = 1; i < K; i++) for (const v of x) inter.push(a === i ? v : 0);
  return [1, ...x, ...oh, ...inter];
}
/** kNN propensity of the logging policy: P(a | x) from the action mix of the k nearest observed contexts. */
export function propensity(rows, K, k = 30) {
  return rows.map((r) => { const nn = rows.map((o) => [dist2(o.x, r.x), o.a]).sort((p, q) => p[0] - q[0]).slice(0, k);
    return Math.min(1, Math.max(0.05, nn.filter((n) => n[1] === r.a).length / nn.length)); });
}

/**
 * Fit one counterfactual model. rows: [{x, a, y, w?, source: "real"|"sim"}]. Returns {predict(x, a)}.
 *  additive: y = b0 + w.x + c_a                    (shared slopes; confounding left uncorrected)
 *  weighted: y = b0 + w.x + c_a + v_a.x, IPW       (action-specific effects, logging bias reweighted)
 *  learned : weighted + kNN residual learner per action (captures non-linear effects the linear part misses)
 */
export function fitModel(kind, rows, { K, lambda = 1e-2, k = 12, ipw } = {}) {
  if (!MODELS.includes(kind)) throw Error("model_unknown");
  const fk = kind === "additive" ? "additive" : "weighted";
  const ip = kind === "additive" ? null : (ipw ?? propensity(rows.filter((r) => r.source !== "sim"), K));
  let ri = 0; const w = rows.map((r) => (r.w ?? 1) * (r.source === "sim" || !ip ? 1 : Math.min(10, 1 / ip[ri++])));
  const X = rows.map((r) => features(fk, r.x, r.a, K)); const b = ridge(X, rows.map((r) => r.y), w, lambda);
  const lin = (x, a) => dot(b, features(fk, x, a, K));
  if (kind !== "learned") return { kind, predict: lin, cost: rows.length * COST.fitPerRow };
  const byA = Array.from({ length: K }, () => []);
  rows.forEach((r, i) => byA[r.a].push({ x: r.x, res: r.y - lin(r.x, r.a), w: w[i] }));
  const predict = (x, a) => { const pool = byA[a]; if (!pool.length) return lin(x, a);
    const nn = pool.map((p) => [dist2(p.x, x), p]).sort((p, q) => p[0] - q[0]).slice(0, k);
    let s = 0, ws = 0; for (const [d, p] of nn) { const wt = p.w / (0.25 + d); s += wt * p.res; ws += wt; }
    const shrink = nn.length / (nn.length + 4); return lin(x, a) + shrink * (s / ws); };
  return { kind, predict, cost: rows.length * COST.fitPerRow * 2 };
}

/** Bootstrap ensemble -> prediction + uncertainty (std across members). */
export function ensemble(kind, rows, { K, members = 5, seed = 1 }) {
  const r = rng(seed); const ms = []; let cost = 0;
  for (let m = 0; m < members; m++) { const boot = rows.map(() => rows[Math.floor(r() * rows.length)]); const f = fitModel(kind, boot, { K }); cost += f.cost; ms.push(f); }
  return { cost, predict(x, a) { const ps = ms.map((f) => f.predict(x, a)); const mu = mean(ps);
    return { mu, sd: Math.sqrt(mean(ps.map((p) => (p - mu) ** 2))) }; } };
}

/** Choose the model by validation error on held-aside REAL observations (never simulated, never holdout). */
export function selectModel(rows, { K, valFrac = 0.2, seed = 1, candidates = MODELS }) {
  const real = rows.filter((x) => x.source !== "sim"); const r = rng(seed ^ 0x9e37);
  const idx = real.map((_, i) => [r(), i]).sort((p, q) => p[0] - q[0]).map((p) => p[1]);
  const nVal = Math.max(5, Math.round(real.length * valFrac)); const val = new Set(idx.slice(0, nVal));
  const train = rows.filter((x) => x.source === "sim" || !val.has(real.indexOf(x)));
  const scores = candidates.map((kind) => { const f = fitModel(kind, train, { K });
    return { kind, mae: mean([...val].map((i) => Math.abs(f.predict(real[i].x, real[i].a) - real[i].y))) }; });
  return scores.sort((p, q) => p.mae - q.mae);
}

/** Simulator calibration from overlap points (real y and sim at the same (x, a)): delta = y - sim per action. */
export function fitSimCorrection(overlap, { K, lambda = 0.5 }) {
  if (overlap.length < 3) return { correct: (s) => s, sd: Infinity, n: overlap.length };
  const X = overlap.map((o) => features("weighted", o.x, o.a, K)); const d = overlap.map((o) => o.y - o.sim);
  const b = ridge(X, d, null, lambda); const res = overlap.map((o, i) => d[i] - dot(b, X[i]));
  const sd = Math.sqrt(mean(res.map((v) => v * v)) * overlap.length / Math.max(1, overlap.length - 2));
  return { correct: (s, x, a) => s + dot(b, features("weighted", x, a, K)), sd, n: overlap.length };
}

/**
 * Calibrated reconstruction error: map ensemble sd -> expected |error| using out-of-bag residuals on REAL rows
 * (isotonic-free linear fit through bins, monotone by construction: slope >= 0).
 */
export function calibrateReconstruction(points) {
  if (points.length < 8) return (sd) => 0.5 + 2 * sd;
  const xs = points.map((p) => p.sd), ys = points.map((p) => p.err); const mx = mean(xs), my = mean(ys);
  let num = 0, den = 0; for (let i = 0; i < xs.length; i++) { num += (xs[i] - mx) * (ys[i] - my); den += (xs[i] - mx) ** 2; }
  const slope = Math.max(0, den ? num / den : 0); const icpt = Math.max(0, my - slope * mx); return (sd) => icpt + slope * sd;
}

/**
 * ACS route decision for a batch of queries under a budget. Expected abs-error of the simulate route is
 * sqrt(2/pi)*sd_corr (calibrated simulator residual); reconstruct route from calibrated ensemble sd.
 * Simulate only where the expected reduction exceeds `minGain` per compute unit; may leave budget unspent.
 */
export function decideRoutes(queries, { predict, expectedRecErr, simSd, budget, minGain = 0.02 }) {
  const simErr = Number.isFinite(simSd) ? Math.sqrt(2 / Math.PI) * simSd : Infinity;
  const scored = queries.map((q, i) => { const p = predict(q.x, q.a); const er = expectedRecErr(p.sd);
    return { i, mu: p.mu, sd: p.sd, expRec: er, gain: er - simErr }; });
  const pick = scored.filter((s) => s.gain > minGain).sort((p, q) => q.gain - p.gain).slice(0, budget);
  const sim = new Set(pick.map((p) => p.i));
  return scored.map((s) => ({ ...s, route: sim.has(s.i) ? "simulate" : "reconstruct" }));
}

/** Evidence Passport: the minimal, verifiable record that must travel with every CEE claim. */
export function evidencePassport({ claim, metric, effect, ci, seeds, scenarios, dataProvenance, preregistrationSha256, codeSha256, evaluator, author, limits, uncertainty }) {
  if (!claim || !metric || !Number.isFinite(effect) || !Array.isArray(ci) || ci.length !== 2) throw Error("passport_incomplete");
  if (!Array.isArray(seeds) || seeds.length < 3) throw Error("passport_needs_multiple_seeds");
  if (!evaluator || evaluator === author) throw Error("passport_self_evaluation");
  if (!/^[0-9a-f]{64}$/.test(preregistrationSha256 ?? "") || !/^[0-9a-f]{64}$/.test(codeSha256 ?? "")) throw Error("passport_digests");
  if (!["synthetic", "external", "mixed"].includes(dataProvenance)) throw Error("passport_provenance");
  return { schema: "nyxa-evidence-passport-v1", claim, metric, effect, ci, seeds, scenarios, dataProvenance, preregistrationSha256, codeSha256, evaluator, author,
    limits, uncertainty, productionEligible: dataProvenance !== "synthetic" }; // synthetic evidence never suffices for production
}

/**
 * CEE-01b revision (after the failed CEE-01 confirmatory run): low-dimensional, gated simulator correction.
 * Features: intercept + shared slopes + per-action offsets (8 params at D=4, K=4) with ridge scaled by p/n.
 * Applied only if 5-fold CV shows the corrected simulator beats the raw simulator by >= `minRel` on overlap points;
 * otherwise identity. sd is always the CV residual of the chosen variant (honest reliability estimate).
 */
export function fitSimCorrectionGated(overlap, { K, folds = 5, minRel = 0.05, obsNoiseVar = 0 }) {
  const n = overlap.length; if (n < 4) return { correct: (s) => s, sd: Infinity, n, gated: "insufficient" };
  const p = 1 + overlap[0].x.length + (K - 1), lambda = 0.5 * p / n;
  const fit = (rows) => { const X = rows.map((o) => features("additive", o.x, o.a, K)); return ridge(X, rows.map((o) => o.y - o.sim), null, lambda); };
  let eRaw = 0, eCor = 0;
  for (let f = 0; f < Math.min(folds, n); f++) { const tr = overlap.filter((_, i) => i % folds !== f), te = overlap.filter((_, i) => i % folds === f);
    if (tr.length < 3) continue; const b = fit(tr);
    for (const o of te) { eRaw += (o.y - o.sim) ** 2; eCor += (o.y - o.sim - dot(b, features("additive", o.x, o.a, K))) ** 2; } }
  const useCorr = eCor < (1 - minRel) * eRaw; const b = fit(overlap);
  // overlap residuals are measured against NOISY real outcomes: remove the declared measurement-noise variance
  const mse = (useCorr ? eCor : eRaw) / n;
  return { correct: useCorr ? (s, x, a) => s + dot(b, features("additive", x, a, K)) : (s) => s, sd: Math.sqrt(Math.max(1e-4, mse - obsNoiseVar)), n, gated: useCorr ? "applied" : "identity" };
}

/** CEE-01b: reconstruction error model in variance space: E[(mu - y)^2] = a + b*sd^2 + obsNoiseVar, de-noised. */
export function calibrateReconstructionVar(points, { obsNoiseVar = 0 } = {}) {
  if (points.length < 8) return (sd) => Math.sqrt(2 / Math.PI) * Math.sqrt(0.25 + 4 * sd * sd);
  const xs = points.map((p) => p.sd * p.sd), ys = points.map((p) => p.sq - obsNoiseVar); const mx = mean(xs), my = mean(ys);
  let num = 0, den = 0; for (let i = 0; i < xs.length; i++) { num += (xs[i] - mx) * (ys[i] - my); den += (xs[i] - mx) ** 2; }
  const b = Math.max(0, den ? num / den : 0), a = Math.max(1e-4, my - b * mx);
  return (sd) => Math.sqrt(2 / Math.PI) * Math.sqrt(a + b * sd * sd);
}
