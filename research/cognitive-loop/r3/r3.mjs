// R3 — PROSPECTIVE test of the research self-model (Theory of Self, functional). Seed 404 never existed before this file.
// Step "seal": train the R2 policy on ALL ACF-01 data, predict for every seed-404 item and every condition P(success),
// pick a strategy per item, and seal predictions in a store BEFORE any model run. Step "score": after the runs, record
// outcomes (evaluator) after the seal and score. FULL excluded (ACF-01: unreliable at ~134k tokens) — pre-specified.
// Provenance: Claude Code, agent/cognitive-integration. Usage: node r3.mjs seal | pack | score
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { buildCell, prompts, evaluate as acfEvaluate, LOADS } from "../../acf/harnessACF.mjs";
import { loadData, learn, policyFrom, contextOf, selectK } from "../reality/reality.mjs";
import { save, load, verify, select } from "../../../modules/cognition/loop/store.mjs";
import { commitPredictions, recordBatchOutcomes, scorePredictions } from "../../../modules/cognition/loop/prediction.mjs";
const HERE = path.dirname(new URL(import.meta.url).pathname);
export const SEED = 404, MAPPING = "vowel", R3LOADS = ["mixed", "trap", "srcswap", "undersupply"], CONDS = ["STATIC", "RANDOM", "FIXED", "ADAPT", "META"];
const STORE = path.join(HERE, "store.jsonl"), PACK = path.join(HERE, "pack");
const mean = (a) => a.reduce((s, x) => s + x, 0) / Math.max(1, a.length);

export function seal() {
  if (fs.existsSync(STORE)) throw Error("already_sealed");
  const data = loadData(); const tr = data.units.filter((u) => CONDS.includes(u.cond));
  const ctxById = new Map(tr.map((u) => [`${u.key}|${u.cond}`, contextOf(u)]));
  const k = selectK(data, ["101", "202", "303"]);
  let log = learn(tr); const pol = policyFrom(log, (id) => ctxById.get(id), { variant: "R2", k });
  const cost = Object.fromEntries(CONDS.map((c) => [c, mean(tr.filter((u) => u.cond === c).map((u) => u.obs.tokens))]));
  const trainBest = CONDS.map((c) => ({ c, a: mean(tr.filter((u) => u.cond === c).map((u) => +u.ev.correct)) })).sort((x, y) => y.a - x.a)[0].c;
  const climatology = +mean(tr.map((u) => +u.ev.correct)).toFixed(4);
  const preds = [];
  for (const ln of R3LOADS) { const cell = buildCell(SEED, MAPPING, LOADS.find((l) => l.name === ln));
    for (const q of cell.queries) { const ctx = `${ln}|${q.family}|${q.transfer}`; const choice = pol.choose(ctx, CONDS, cost);
      for (const c of CONDS) preds.push({ id: `${SEED}|${ln}|${q.id}|${c}`, context: ctx, strategy: c, chosen: c === choice, pSuccess: +pol.p(ctx, c).toFixed(4) }); } }
  const r = commitPredictions(log, { batchId: "R3-404", modelVersion: `R2-policy k=${k} trained on 101+202+303 (5 conds)`, predictions: preds, by: "claude:loop", at: new Date().toISOString() });
  save(STORE, r.log);
  const meta = { seal: r.seal, k, trainBest, climatology, n: preds.length, storeHead: r.log.at(-1).hash, sealedAt: new Date().toISOString() };
  fs.writeFileSync(path.join(HERE, "SEAL.json"), JSON.stringify(meta, null, 1)); return meta;
}
export function pack() {
  const manifest = [];
  for (const ln of R3LOADS) { const cell = buildCell(SEED, MAPPING, LOADS.find((l) => l.name === ln)); const dir = path.join(PACK, `${SEED}-${MAPPING}-${ln}`); fs.mkdirSync(dir, { recursive: true });
    for (const c of CONDS) for (const p of prompts(cell, c, 30)) { const f = path.join(dir, `${c}.b${p.batch}.prompt.txt`); fs.writeFileSync(f, p.text); manifest.push({ file: path.relative(HERE, f), sha256: createHash("sha256").update(p.text).digest("hex"), chars: p.text.length }); } }
  fs.writeFileSync(path.join(PACK, "MANIFEST.json"), JSON.stringify(manifest, null, 1)); return manifest;
}
export function score() {
  let log = load(STORE); const meta = JSON.parse(fs.readFileSync(path.join(HERE, "SEAL.json")));
  const items = []; const missing = [];
  for (const ln of R3LOADS) { const cell = buildCell(SEED, MAPPING, LOADS.find((l) => l.name === ln));
    for (const c of CONDS) { const f = path.join(PACK, `${SEED}-${MAPPING}-${ln}`, `${c}.b0.haiku.raw.json`); if (!fs.existsSync(f)) { missing.push(`${ln}/${c}`); continue; }
      for (const x of acfEvaluate(cell, JSON.parse(fs.readFileSync(f)), c).items) items.push({ id: `${SEED}|${ln}|${x.id}|${c}`, success: x.correct, ruleDependent: x.truth !== "OK", falseAlarm: x.truth === "OK" && x.answer !== "OK", confidence: x.confidence ?? null }); } }
  log = recordBatchOutcomes(log, { batchId: "R3-404", items: items.map(({ id, success }) => ({ id, success })), by: "evaluator:acf-truth", at: new Date().toISOString() });
  const sc = scorePredictions(log, { batchId: "R3-404", scorer: "evaluator:acf-truth", by: "evaluator:acf-truth", at: new Date().toISOString() }); log = sc.log; save(STORE, log);
  const P = select(log, "prediction")[0].body.predictions; const O = new Map(items.map((i) => [i.id, i]));
  const keys = [...new Set(P.map((p) => p.id.split("|").slice(0, 3).join("|")))].filter((k) => CONDS.every((c) => O.has(`${k}|${c}`)));
  const chosen = new Map(P.filter((p) => p.chosen).map((p) => [p.id.split("|").slice(0, 3).join("|"), p.strategy]));
  const pick = (f) => { const it = keys.map((k) => O.get(`${k}|${f(k)}`)); const neg = it.filter((i) => !i.ruleDependent);
    return { acc: +mean(it.map((i) => +i.success)).toFixed(4), falseAlarm: +mean(neg.map((i) => +i.falseAlarm)).toFixed(4) }; };
  const learned = pick((k) => chosen.get(k)), base = pick(() => meta.trainBest);
  let w = 0, l = 0; for (const k of keys) { const a = +O.get(`${k}|${chosen.get(k)}`).success, b = +O.get(`${k}|${meta.trainBest}`).success; if (a > b) w++; if (b > a) l++; }
  const predScored = P.filter((p) => O.has(p.id)); const brier = mean(predScored.map((p) => (p.pSuccess - +O.get(p.id).success) ** 2));
  const brierClim = mean(predScored.map((p) => (meta.climatology - +O.get(p.id).success) ** 2));
  const selfConf = mean(predScored.filter((p) => O.get(p.id).confidence !== null).map((p) => (O.get(p.id).confidence - +O.get(p.id).success) ** 2));
  const res = { completeItems: keys.length, missingRuns: missing, learned, trainBest: { cond: meta.trainBest, ...base }, wins: w, losses: l,
    self: { brier: +brier.toFixed(4), brierClimatologyFixedInAdvance: +brierClim.toFixed(4), skill: +(1 - brier / brierClim).toFixed(4), brierModelSelfConfidence: +selfConf.toFixed(4), storeScore: sc.result },
    criteria: { P1: learned.acc > base.acc, P2: brier < brierClim, P3: learned.falseAlarm <= base.falseAlarm + 0.05 }, chain: verify(log).ok };
  fs.writeFileSync(path.join(HERE, "RESULT-R3.json"), JSON.stringify(res, null, 1)); return res;
}
if (import.meta.url === `file://${process.argv[1]}`) console.log(JSON.stringify({ seal, pack, score }[process.argv[2]](), null, 1).slice(0, 3000));
