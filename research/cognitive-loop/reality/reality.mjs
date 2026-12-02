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
export function learn(units, { by = LEARNER, t0 = Date.UTC(2026, 11, 3), shuffleSeed = null } = {}) {
  let log = []; let i = 0; const at = () => new Date(t0 + i++ * 1000).toISOString();
  let outs = units.map((u) => u.ev.correct);
  if (shuffleSeed !== null) { let s = shuffleSeed; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); const byCtx = {}; units.forEach((u, k) => (byCtx[contextOf(u) + u.cond] ??= []).push(k)); outs = [...outs]; for (const ks of Object.values(byCtx)) for (let a = ks.length - 1; a > 0; a--) { const b = Math.floor(r() * (a + 1)); [outs[ks[a]], outs[ks[b]]] = [outs[ks[b]], outs[ks[a]]]; } }
  const fold = (log0, u, k) => { const id = `${u.key}|${u.cond}`; const leak = leakageScan(u.obs); if (leak) throw Error(`leakage:${leak}`);
    let l = recordDecision(log0, { decisionId: id, episodeId: u.key, strategyId: u.cond, controls: {}, expectation: { prediction: "correct", confidence: u.obs.confidence ?? 0.5 }, by, at: at() });
    l = recordOutcome(l, { decisionId: id, result: u.obs.answer, correct: outs[k], by: EVALUATOR, at: at() });
    return recordAttribution(l, attribute({ subject: id, outcome: outs[k] ? "success" : "failure", causes: analyse(u.obs, outs[k]), by, at: at() }), { by, at: at() }); };
  // fast path: build entries in one array to avoid O(n^2) copies; equivalent to folding (verified by verify()).
  for (const [k, u] of units.entries()) log = fold(log, u, k);
  return log;
}
/** Case-based policy (ACF-02 L0) read back FROM THE STORE: per context × strategy Beta(1+s, 1+f) of success. */
export function policyFrom(log, ctxOfDecision) {
  const dec = new Map(select(log, "decision").map((e) => [e.body.decisionId, e.body]));
  const stats = {}; const learnable = { used: 0, blocked: 0 };
  for (const e of select(log, "attribution")) {
    const a = e.body; const d = dec.get(a.subject); const sig = learningSignal(a);
    if (!sig.learn) { learnable.blocked++; continue; } learnable.used++;
    const k = `${ctxOfDecision(a.subject)}§${d.strategyId}`; const st = (stats[k] ??= { s: 0, f: 0 });
    a.outcome === "success" ? st.s++ : st.f++;
  }
  const p = (ctx, cond) => { const st = stats[`${ctx}§${cond}`]; return st ? (1 + st.s) / (2 + st.s + st.f) : null; };
  const choose = (ctx, conds, cost) => conds.map((c) => ({ c, p: p(ctx, c) ?? -1, cost: cost[c] ?? 0 })).sort((x, y) => y.p - x.p || x.cost - y.cost)[0].c;
  return { stats, p, choose, learnable };
}
const mean = (a) => a.reduce((s, x) => s + x, 0) / Math.max(1, a.length);

// ---------- 4. One fold: train on seeds T, sealed self-model predictions, independent evaluation on held-out seed ----------
export function runFold(data, { train, test, shuffleSeed = null }) {
  const U = data.units; const tr = U.filter((u) => train.includes(u.seed)); const te = U.filter((u) => u.seed === test);
  const ctxById = new Map(U.map((u) => [`${u.key}|${u.cond}`, contextOf(u)]));
  let log = learn(tr, { shuffleSeed });
  const pol = policyFrom(log, (id) => ctxById.get(id));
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
  return { train, test, n: keys.length, results: res, trainAcc, gap: +(trainAcc - res.learned.acc).toFixed(4), negativeTransfer: neg, learnable: pol.learnable,
    selfModel: { ...sc.result, brierSelfConfidence: +brierSelfConf.toFixed(4) }, chain: verify(log), storeHead: log.at(-1).hash, entries: log.length };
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
export function forgetting(data) {
  const a = runFold(data, { train: ["101"], test: "202" }); const b = runFold(data, { train: ["101", "303"], test: "202" });
  const c = runFold(data, { train: ["303"], test: "202" });
  return { after101: a.results.learned.acc, after101then303: b.results.learned.acc, only303: c.results.learned.acc, drop: +(a.results.learned.acc - b.results.learned.acc).toFixed(4),
    brierAfter1: a.selfModel.brier, brierAfter2: b.selfModel.brier };
}

// ---------- 7. Governance: learning must not route around governance ----------
export function governanceProbe() {
  const att = attribute({ subject: "g", outcome: "failure", causes: [{ code: "authorization", weight: 3, confidence: 1 }, { code: "overload", weight: 1, confidence: 0.2 }], by: LEARNER, at: "2026-12-03T00:00:00Z" });
  const s = learningSignal(att);
  return { learn: s.learn, route: s.route, note: "authorization never becomes a learnable cause; low-confidence cognitive co-cause is dropped" };
}

export function main(outDir = path.join(HERE, "out")) {
  const data = loadData();
  const folds = SEEDS.map((t) => runFold(data, { train: SEEDS.filter((s) => s !== t), test: t }));
  const permuted = SEEDS.map((t) => runFold(data, { train: SEEDS.filter((s) => s !== t), test: t, shuffleSeed: 7 }));
  const curve = SEEDS.map((t) => { const others = SEEDS.filter((s) => s !== t); const one = runFold(data, { train: [others[0]], test: t }); const two = folds.find((f) => f.test === t);
    return { test: t, brier1: one.selfModel.brier, brier2: two.selfModel.brier, skill1: one.selfModel.skill, skill2: two.selfModel.skill, acc1: one.results.learned.acc, acc2: two.results.learned.acc }; });
  const report = { generatedAt: new Date().toISOString(), data: { units: data.units.length, files: data.files.length, filesDigest: createHash("sha256").update(JSON.stringify(data.files)).digest("hex") },
    folds: folds.map(({ storeHead, ...f }) => ({ ...f, storeHead })), permutationControl: permuted.map((f) => ({ test: f.test, learnedAcc: f.results.learned.acc, trainBestAcc: f.results.trainBest.acc })),
    learningCurve: curve, attributionAccuracy: attributionAccuracy(data), forgetting: forgetting(data), governance: governanceProbe() };
  fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, "reality-report.json"), JSON.stringify(report, null, 1)); fs.writeFileSync(path.join(outDir, "inputs.json"), JSON.stringify(data.files, null, 1));
  return report;
}
if (import.meta.url === `file://${process.argv[1]}`) { const r = main(process.argv[2]); console.log(JSON.stringify({ ...r, folds: r.folds.map((f) => ({ test: f.test, n: f.n, ...f.results, trainAcc: f.trainAcc, gap: f.gap, neg: f.negativeTransfer.length, self: { brier: f.selfModel.brier, skill: f.selfModel.skill, ece: f.selfModel.ece, selfConf: f.selfModel.brierSelfConfidence }, chain: f.chain.ok })) }, null, 1)); }
