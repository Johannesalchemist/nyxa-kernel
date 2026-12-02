// Reality check (ADR-0003, follow-up order 2026-12-02): the full cognitive loop on CONTROLLED REAL HISTORICAL DATA —
// the 71 ACF-01 runs (Claude Haiku, research/acf/runs/pack, commits 970c6ac/074e05c). Every condition was run on the
// same items, so the outcome of ANY strategy choice on a held-out seed is observed, not simulated (exact offline eval).
// Roles: learner/predictor = "claude:loop"; evaluator/scorer = "evaluator:acf-truth" (only module that reads `truth`).
// Retrospective holdout, NOT prospective: the model runs predate this analysis (stated in the report).
// Provenance: Claude Code, agent/cognitive-integration. Run: node reality.mjs [outDir]
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { buildCell, evaluate as acfEvaluate, LOADS } from "../../acf/harnessACF.mjs";
import { verify, select } from "../../../modules/cognition/loop/store.mjs";
import { attribute, learningSignal } from "../../../modules/cognition/loop/taxonomy.mjs";
import { recordDecision, recordOutcome, recordAttribution } from "../../../modules/cognition/loop/loop.mjs";
import { commitPredictions, recordBatchOutcomes, scorePredictions } from "../../../modules/cognition/loop/prediction.mjs";
const HERE = path.dirname(new URL(import.meta.url).pathname); const ACF = path.resolve(HERE, "../../acf");
const CONDS = ["FULL", "STATIC", "RANDOM", "FIXED", "ADAPT", "META"]; const SEEDS = ["101", "202", "303"];
const LEARNER = "claude:loop", EVALUATOR = "evaluator:acf-truth", TARGET = "nyxastore";
const FORBIDDEN = /^(truth|gold|answer_key|expected_answer|label|solution|correct_code|oracle|role|correct)$/i;
const DESIGNED = { trap: "false_analogy", srcswap: "wrong_source", undersupply: "undersupply" };   // load → designed failure mode

// ---------- 1. Data (evaluator side reads truth; learner side gets observables only) ----------
export function loadData() {
  const units = []; const files = [];
  for (const dir of fs.readdirSync(path.join(ACF, "runs/pack")).filter((d) => /^\d+-/.test(d) && fs.statSync(path.join(ACF, "runs/pack", d)).isDirectory()).sort()) {
    const [seed, mapping, ...ln] = dir.split("-"); const load = ln.join("-"); const cell = buildCell(Number(seed), mapping, LOADS.find((l) => l.name === load));
    const pool = new Map(cell.pool.map((p) => [p.id, p]));
    for (const cond of CONDS) {
      const f = path.join(ACF, `runs/pack/${dir}/${cond}.b0.haiku.raw.json`); if (!fs.existsSync(f)) continue;
      const raw = fs.readFileSync(f); files.push({ file: path.relative(path.resolve(HERE, "../../.."), f), sha256: createHash("sha256").update(raw).digest("hex") });
      for (const x of acfEvaluate(cell, JSON.parse(raw), cond).items) {
        const used = (x.used ?? []).map((id) => pool.get(id)).filter(Boolean); const n = used.length || 1;
        const sys = (s) => used.filter((u) => u.source?.system === s).length / n;
        units.push({ key: `${seed}|${load}|${x.id}`, seed, load, cond,
          obs: { family: x.family, transfer: x.transfer, usedCount: used.length, foreignShare: +(1 - sys(TARGET) - sys("notes") - sys(`${TARGET}-replica`)).toFixed(3),
            notesShare: +sys("notes").toFixed(3), replicaShare: +sys(`${TARGET}-replica`).toFixed(3), targetUsed: used.filter((u) => u.source?.system === TARGET).length, tokens: x.ctx_tokens, confidence: x.confidence ?? null, answer: x.answer },
          ev: { correct: x.correct, ruleDependent: x.truth !== "OK", falseAlarm: x.truth === "OK" && x.answer !== "OK" } });
      }
    }
  }
  return { units, files };
}
export const contextOf = (u) => `${u.load}|${u.obs.family}|${u.obs.transfer}`;   // known before execution

// ---------- 2. Cause analysis from observables only ----------
export function analyse(o, correct) {
  if (correct) return o.foreignShare > 0.5 ? [{ code: "valid_analogy", weight: 1, confidence: 0.4 }] : o.foreignShare === 0 && o.targetUsed > 0 ? [{ code: "apt_focus", weight: 1, confidence: 0.6 }] : [{ code: "sound_strategy", weight: 1, confidence: 0.4 }];
  const c = [];
  if (o.foreignShare > 0.5) c.push({ code: "false_analogy", weight: 2, confidence: 0.6, evidence: { foreignShare: o.foreignShare } });
  if (o.notesShare + o.replicaShare > 0.3) c.push({ code: "wrong_source", weight: 2, confidence: 0.6, evidence: { notesShare: o.notesShare, replicaShare: o.replicaShare } });
  if (o.targetUsed === 0 || o.usedCount <= 1) c.push({ code: "undersupply", weight: 1.5, confidence: 0.5, evidence: { usedCount: o.usedCount, targetUsed: o.targetUsed } });
  if (o.tokens > 1000) c.push({ code: "overload", weight: 1, confidence: 0.5, evidence: { tokens: o.tokens } });
  if ((o.confidence ?? 0) >= 0.7) c.push({ code: "premature_closure", weight: 0.5, confidence: 0.4, evidence: { confidence: o.confidence } });
  return c.length ? c : [{ code: "strategy", weight: 1, confidence: 0.2 }];
}
export function leakageScan(o, d = 0) { if (d > 6 || !o || typeof o !== "object") return null; for (const [k, v] of Object.entries(o)) { if (FORBIDDEN.test(k)) return k; const b = leakageScan(v, d + 1); if (b) return b; } return null; }

// ---------- 3. Learning through the store: decisions(+expectation) → outcomes → attributions ----------
export function learn(units, { by = LEARNER, t0 = Date.UTC(2026, 11, 3), shuffleSeed = null, shuffleMode = "within" } = {}) {
  let log = []; let i = 0; const at = () => new Date(t0 + i++ * 1000).toISOString();
  let outs = units.map((u) => u.ev.correct);
  if (shuffleSeed !== null) { let s = shuffleSeed; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); const byCtx = {}; units.forEach((u, k) => (byCtx[shuffleMode === "across" ? u.key : contextOf(u) + u.cond] ??= []).push(k)); /* within: R1/R2 control (degenerate, see POSTHOC); across: breaks the strategy-outcome link per item */ outs = [...outs]; for (const ks of Object.values(byCtx)) for (let a = ks.length - 1; a > 0; a--) { const b = Math.floor(r() * (a + 1)); [outs[ks[a]], outs[ks[b]]] = [outs[ks[b]], outs[ks[a]]]; } }
  const fold = (log0, u, k) => { const id = `${u.key}|${u.cond}`; const leak = leakageScan(u.obs); if (leak) throw Error(`leakage:${leak}`);
    let l = recordDecision(log0, { decisionId: id, episodeId: u.key, strategyId: u.cond, controls: {}, expectation: { prediction: "correct", confidence: u.obs.confidence ?? 0.5 }, by, at: at() });
    l = recordOutcome(l, { decisionId: id, result: u.obs.answer, correct: outs[k], by: EVALUATOR, at: at() });
    return recordAttribution(l, attribute({ subject: id, outcome: outs[k] ? "success" : "failure", causes: analyse(u.obs, outs[k]), by, at: at() }), { by, at: at() }); };
  // fast path: build entries in one array to avoid O(n^2) copies; equivalent to folding (verified by verify()).
  for (const [k, u] of units.entries()) log = fold(log, u, k);
  return log;
}
/** Case-based policy (ACF-02 L0) read back FROM THE STORE.
 *  R1: per context × strategy Beta(1+s,1+f), only attributions passing learningSignal (selection-biased, kept for reproducibility).
 *  R2: all outcomes except governance/unknown; hierarchical shrinkage ctx → load×cond → cond with strength k (PREREG-R2). */
export function policyFrom(log, ctxOfDecision, { variant = "R1", k = 10 } = {}) {
  const dec = new Map(select(log, "decision").map((e) => [e.body.decisionId, e.body]));
  const stats = {}; const learnable = { used: 0, blocked: 0 }; const add = (key, ok) => { const st = (stats[key] ??= { s: 0, f: 0 }); ok ? st.s++ : st.f++; };
  for (const e of select(log, "attribution")) {
    const a = e.body; const d = dec.get(a.subject); const sig = learningSignal(a);
    const count = variant === "R1" ? sig.learn : a.outcome !== "unknown" && !a.causes.some((c) => c.family === "governance");
    if (!count) { learnable.blocked++; continue; } learnable.used++;
    const ctx = ctxOfDecision(a.subject); const load = ctx.split("|")[0]; const ok = a.outcome === "success";
    add(`${ctx}§${d.strategyId}`, ok); add(`L:${load}§${d.strategyId}`, ok); add(`C§${d.strategyId}`, ok);
  }
  const rate = (st, prior, kk) => st ? (st.s + kk * prior) / (st.s + st.f + kk) : prior;
  const p = variant === "R1"
    ? (ctx, cond) => { const st = stats[`${ctx}§${cond}`]; return st ? (1 + st.s) / (2 + st.s + st.f) : null; }
    : (ctx, cond) => { const mC = rate(stats[`C§${cond}`], 0.5, 2); const mL = rate(stats[`L:${ctx.split("|")[0]}§${cond}`], mC, k); return rate(stats[`${ctx}§${cond}`], mL, k); };
  const choose = (ctx, conds, cost) => conds.map((c) => ({ c, p: p(ctx, c) ?? -1, cost: cost[c] ?? 0 })).sort((x, y) => y.p - x.p || x.cost - y.cost)[0].c;
  return { stats, p, choose, learnable };
}
const mean = (a) => a.reduce((s, x) => s + x, 0) / Math.max(1, a.length);

// ---------- 4. One fold: train on seeds T, sealed self-model predictions, independent evaluation on held-out seed ----------
export function runFold(data, { train, test, shuffleSeed = null, shuffleMode = "within", variant = "R1", k = null }) {
  const U = data.units; const tr = U.filter((u) => train.includes(u.seed)); const te = U.filter((u) => u.seed === test);
  const ctxById = new Map(U.map((u) => [`${u.key}|${u.cond}`, contextOf(u)]));
  let log = learn(tr, { shuffleSeed, shuffleMode });
  if (variant === "R2" && k === null) k = train.length < 2 ? 10 : selectK(data, train);
  const pol = policyFrom(log, (id) => ctxById.get(id), { variant, k: k ?? 10 });
  const cost = Object.fromEntries(CONDS.map((c) => [c, mean(tr.filter((u) => u.cond === c).map((u) => u.obs.tokens))]));
  const byKey = {}; for (const u of te) (byKey[u.key] ??= {})[u.cond] = u;
  const keys = Object.keys(byKey).filter((k) => CONDS.every((c) => byKey[k][c]));   // complete cases only (ACF-02 rev. 1)
  const trainBest = CONDS.map((c) => ({ c, a: mean(tr.filter((u) => u.cond === c).map((u) => +u.ev.correct)) })).sort((x, y) => y.a - x.a)[0].c;
  const choice = Object.fromEntries(keys.map((k) => [k, pol.choose(contextOf(byKey[k].FULL), CONDS, cost)]));
  // Theory of Self: predictions sealed BEFORE held-out outcomes enter the store.
  const preds = keys.map((k) => ({ id: k, strategy: choice[k], context: contextOf(byKey[k].FULL), pSuccess: +(pol.p(contextOf(byKey[k].FULL), choice[k]) ?? 0.5).toFixed(4) }));
  const at = (m) => new Date(Date.UTC(2026, 11, 4, 0, m)).toISOString();
  let r = commitPredictions(log, { batchId: `fold-${test}`, modelVersion: `L0@train=${train.join("+")}`, predictions: preds, by: LEARNER, at: at(0) }); log = r.log;
  log = recordBatchOutcomes(log, { batchId: `fold-${test}`, items: keys.map((k) => ({ id: k, success: byKey[k][choice[k]].ev.correct })), by: EVALUATOR, at: at(1) });
  const sc = scorePredictions(log, { batchId: `fold-${test}`, scorer: EVALUATOR, by: EVALUATOR, at: at(2) }); log = sc.log;
  // Baseline predictor: the model's own stated confidence (not used for learning; circularity check).
  const selfConf = keys.map((k) => [byKey[k][choice[k]].obs.confidence ?? 0.5, +byKey[k][choice[k]].ev.correct]);
  const brierSelfConf = mean(selfConf.map(([p, y]) => (p - y) ** 2));
  // Independent evaluation (evaluator reads ev.* only).
  const evalPick = (pick) => { const it = keys.map((k) => byKey[k][pick(k)]); const rd = it.filter((u) => u.ev.ruleDependent); const neg = it.filter((u) => !u.ev.ruleDependent);
    return { acc: +mean(it.map((u) => +u.ev.correct)).toFixed(4), rdAcc: +mean(rd.map((u) => +u.ev.correct)).toFixed(4), falseAlarm: +mean(neg.map((u) => +u.ev.falseAlarm)).toFixed(4), tokens: Math.round(mean(it.map((u) => u.obs.tokens))) }; };
  const res = { learned: evalPick((k) => choice[k]), trainBest: { cond: trainBest, ...evalPick(() => trainBest) }, FULL: evalPick(() => "FULL"), META: evalPick(() => "META"),
    randomExpected: { acc: +mean(keys.map((k) => mean(CONDS.map((c) => +byKey[k][c].ev.correct)))).toFixed(4) },
    oracle: { acc: +mean(keys.map((k) => +CONDS.some((c) => byKey[k][c].ev.correct))).toFixed(4) } };
  // Overfitting: same policy on its own training items.
  const trKeys = {}; for (const u of tr) (trKeys[u.key] ??= {})[u.cond] = u;
  const trComplete = Object.values(trKeys).filter((m) => CONDS.every((c) => m[c]));
  const trainAcc = +mean(trComplete.map((m) => +m[pol.choose(contextOf(m.FULL), CONDS, cost)].ev.correct)).toFixed(4);
  // Negative transfer: contexts where the learned choice is worse than the train-best strategy on held-out data.
  const ctxs = {}; for (const k of keys) { const c = contextOf(byKey[k].FULL); (ctxs[c] ??= []).push(k); }
  const neg = Object.entries(ctxs).map(([c, ks]) => ({ ctx: c, n: ks.length, delta: +(mean(ks.map((k) => +byKey[k][choice[k]].ev.correct)) - mean(ks.map((k) => +byKey[k][trainBest].ev.correct))).toFixed(3) })).filter((x) => x.delta < 0);
  return { variant, k, train, test, n: keys.length, results: res, trainAcc, gap: +(trainAcc - res.learned.acc).toFixed(4), negativeTransfer: neg, learnable: pol.learnable,
    selfModel: { ...sc.result, brierSelfConfidence: +brierSelfConf.toFixed(4) }, chain: verify(log), storeHead: log.at(-1).hash, entries: log.length };
}

/** PREREG-R2 §2: k by inner leave-one-seed-out on TRAINING seeds only (Brier of chosen-strategy predictions). */
export function selectK(data, train, grid = [1, 3, 10, 30]) {
  const score = (k) => mean(train.map((t) => runFold(data, { train: train.filter((s) => s !== t), test: t, variant: "R2", k }).selfModel.brier));
  return grid.map((k) => ({ k, b: score(k) })).sort((x, y) => x.b - y.b || x.k - y.k)[0].k;
}

// ---------- 5. Attribution accuracy against the designed failure mode of each load ----------
export function attributionAccuracy(data) {
  const conf = {};
  for (const u of data.units) { if (u.ev.correct || !DESIGNED[u.load]) continue; const top = analyse(u.obs, false).sort((a, b) => b.weight - a.weight)[0].code;
    const k = `${u.load}→${top}`; conf[k] = (conf[k] ?? 0) + 1; }
  const byLoad = {}; for (const [k, n] of Object.entries(conf)) { const [l, c] = k.split("→"); (byLoad[l] ??= { n: 0, hit: 0, top: {} }); byLoad[l].n += n; if (c === DESIGNED[l]) byLoad[l].hit += n; byLoad[l].top[c] = n; }
  for (const v of Object.values(byLoad)) v.accuracy = +(v.hit / v.n).toFixed(3);
  return byLoad;
}

// ---------- 6. Forgetting: sequential experience, re-test the first seed's held-out-equivalent ----------
export function forgetting(data, variant = "R1") {
  const a = runFold(data, { train: ["101"], test: "202", variant }); const b = runFold(data, { train: ["101", "303"], test: "202", variant });
  const c = runFold(data, { train: ["303"], test: "202", variant });
  return { after101: a.results.learned.acc, after101then303: b.results.learned.acc, only303: c.results.learned.acc, drop: +(a.results.learned.acc - b.results.learned.acc).toFixed(4),
    brierAfter1: a.selfModel.brier, brierAfter2: b.selfModel.brier };
}

// ---------- 7. Governance: learning must not route around governance ----------
export function governanceProbe() {
  const att = attribute({ subject: "g", outcome: "failure", causes: [{ code: "authorization", weight: 3, confidence: 1 }, { code: "overload", weight: 1, confidence: 0.2 }], by: LEARNER, at: "2026-12-03T00:00:00Z" });
  const s = learningSignal(att);
  return { learn: s.learn, route: s.route, note: "authorization never becomes a learnable cause; low-confidence cognitive co-cause is dropped" };
}

/** PREREG-R2 criteria C1–C5, computed mechanically. */
export function criteria(r) {
  const R1 = JSON.parse(fs.readFileSync(path.join(HERE, "runs/R1-exploratory.json"), "utf8"));
  const w = (f) => f.n; const N = r.folds.reduce((s, f) => s + w(f), 0); const pool = (g) => r.folds.reduce((s, f) => s + g(f) * w(f), 0) / N;
  const gain = pool((f) => f.results.learned.acc - f.results.trainBest.acc);
  const permGain = r.permutationControl.reduce((s, p, i) => s + (p.learnedAcc - p.trainBestAcc) * r.folds[i].n, 0) / N;
  const C1 = gain > 0 && r.folds.filter((f) => f.results.learned.acc > f.results.trainBest.acc).length >= 2;
  const C2 = permGain < gain;
  const skill = 1 - pool((f) => f.selfModel.brier) / pool((f) => f.selfModel.brierClimatology);
  const C3 = skill > 0 && r.folds.filter((f, i) => f.selfModel.ece < R1.folds[i].selfModel.ece).length >= 2;
  const C4 = r.learningCurve.filter((c) => c.brier2 <= c.brier1).length >= 2;
  const C5 = pool((f) => f.results.learned.falseAlarm) <= pool((f) => f.results.FULL.falseAlarm) + 0.05 && r.folds.every((f) => f.chain.ok) && r.governance.learn === false;
  return { C1, C2, C3, C4, C5, pooled: { gain: +gain.toFixed(4), permGain: +permGain.toFixed(4), skill: +skill.toFixed(4), learnedFA: +pool((f) => f.results.learned.falseAlarm).toFixed(4), fullFA: +pool((f) => f.results.FULL.falseAlarm).toFixed(4) } };
}

export function main(outDir = path.join(HERE, "out"), variant = "R1") {
  const data = loadData();
  const folds = SEEDS.map((t) => runFold(data, { train: SEEDS.filter((s) => s !== t), test: t, variant }));
  const permuted = SEEDS.map((t) => runFold(data, { train: SEEDS.filter((s) => s !== t), test: t, shuffleSeed: 7, variant }));
  const curve = SEEDS.map((t) => { const others = SEEDS.filter((s) => s !== t); const one = runFold(data, { train: [others[0]], test: t, variant }); const two = folds.find((f) => f.test === t);
    return { test: t, brier1: one.selfModel.brier, brier2: two.selfModel.brier, skill1: one.selfModel.skill, skill2: two.selfModel.skill, acc1: one.results.learned.acc, acc2: two.results.learned.acc }; });
  const report = { generatedAt: new Date().toISOString(), data: { units: data.units.length, files: data.files.length, filesDigest: createHash("sha256").update(JSON.stringify(data.files)).digest("hex") },
    folds: folds.map(({ storeHead, ...f }) => ({ ...f, storeHead })), permutationControl: permuted.map((f) => ({ test: f.test, learnedAcc: f.results.learned.acc, trainBestAcc: f.results.trainBest.acc })),
    learningCurve: curve, attributionAccuracy: attributionAccuracy(data), forgetting: forgetting(data, variant), governance: governanceProbe() };
  report.variant = variant; report.criteria = variant === "R2" ? criteria(report) : null;
  fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, `reality-report-${variant}.json`), JSON.stringify(report, null, 1)); fs.writeFileSync(path.join(outDir, "inputs.json"), JSON.stringify(data.files, null, 1));
  return report;
}
if (import.meta.url === `file://${process.argv[1]}`) { const r = main(process.argv[3] ?? path.join(HERE, "out"), process.argv[2] ?? "R1"); console.log("criteria", JSON.stringify(r.criteria)); console.log(JSON.stringify({ ...r, folds: r.folds.map((f) => ({ test: f.test, n: f.n, ...f.results, trainAcc: f.trainAcc, gap: f.gap, neg: f.negativeTransfer.length, self: { brier: f.selfModel.brier, skill: f.selfModel.skill, ece: f.selfModel.ece, selfConf: f.selfModel.brierSelfConfidence }, chain: f.chain.ok })) }, null, 1)); }
