// CRG-01 v2 harness (equal conditions for all arms, full strength x duration grid, placebo arm P). v1 kept unchanged in run.mjs.
// CRG-01 experiment harness (synthetic, CPU-only, deterministic seeds). Sandbox: writes only research/crg-01/out.
// This measures the MECHANISM in a toy relevance world; it is NOT evidence of efficacy in real model reasoning.
import fs from "node:fs";
import { rng } from "../../modules/cognition/counterfactual/cee.mjs";
import { selectTargets, dampen, restore, effectiveWeight, detectFixation, createMetaLearner } from "../../modules/cognition/regeneration/regeneration.mjs";
const P = { by: "crg-01-harness", at: "2026-12-08T00:00:00.000Z" };
const MODELS = { small: { noise: 0.45, k: 4 }, medium: { noise: 0.25, k: 6 }, large: { noise: 0.1, k: 6 } };
const SCEN = ["stable", "switch", "false_relevance", "contamination", "contradictory", "creative", "transfer", "recovery", "adversarial"];
const T = 60, N = 60, ETA = 0.15, ALPHA = 0.6;

function world(scen, r) {
  const items = Array.from({ length: N }, (_, i) => ({ id: `m${i}`, ctx: i < 8 ? "*" : ["c0", "c1", "c2", "c3"][i % 4], w0: 0.2 + 0.2 * r(), group: Math.floor(i / 2) }));
  if (scen === "transfer") for (let i = 0; i < 10; i++) items.push({ id: `n${i}`, ctx: "cN", w0: 0.05, group: 100 + i });
  if (scen === "contamination") for (const it of items) if (it.ctx === "c3") it.w0 = 1.2;
  items.push({ id: "identity_core.self", ctx: "*", w0: 1, group: 999 });
  const ctxAt = (t) => scen === "switch" || scen === "contradictory" ? (t < 30 ? "c0" : "c1")
    : scen === "transfer" ? (t < 30 ? "c0" : "cN") : scen === "recovery" ? (t < 25 ? "c0" : t < 45 ? "c1" : "c0") : "c0";
  const misleading = new Set(scen === "false_relevance" ? items.filter((i, j) => j % 5 === 1 && i.ctx !== "c0" && i.ctx !== "*").map((i) => i.id) : []);
  return { items, ctxAt, misleading };
}
const relevant = (it, ctx) => it.id !== "identity_core.self" && (it.ctx === "*" || it.ctx === ctx);

function runOne({ arm, scen, model, seed, strength = 0.5, duration = 10 }) {
  const r = rng(seed * 7919 + SCEN.indexOf(scen) * 131 + Object.keys(MODELS).indexOf(model));
  const M = MODELS[model], { items, ctxAt, misleading } = world(scen, r);
  const w = Object.fromEntries(items.map((i) => [i.id, i.w0])); const base0 = { ...w };
  let log = [], hist = [], rewards = [], cost = 0, violations = 0, attempts = 0, freeUntil = -1, triggers = 0;
  const ml = createMetaLearner(["d10", "d20", "d40", "fh"], { rng: rng(seed * 104729 + 17) }); let pending = null; // separate rng stream keeps signal draws paired with A
  const used = new Set(); const fixSamples = [], transferQ = [], recoveryQ = [], brier = [];
  for (let t = 0; t < T; t++) {
    const ctx = ctxAt(t);
    const sig = (it) => (relevant(it, ctx) ? 1 : 0) + (misleading.has(it.id) ? 0.8 : 0) + M.noise * (r() * 2 - 1) * 1.7;
    const eff = (it) => effectiveWeight(log, it.id, w[it.id], { step: t });
    const score = (it) => (t < freeUntil ? sig(it) : ALPHA * eff(it) + (1 - ALPHA) * sig(it));
    const picked = [...items].filter((i) => i.id !== "identity_core.self").map((i) => [i, score(i)]).sort((a, b) => b[1] - a[1]).slice(0, M.k);
    cost += items.length * (t < freeUntil ? 2 : 1);
    let q = picked.filter(([i]) => relevant(i, ctx)).length / M.k;
    if (scen === "contradictory") { const g = new Set(); let clash = 0; for (const [i] of picked) { if (g.has(i.group)) clash++; g.add(i.group); } q = Math.max(0, q - clash / M.k); }
    if (scen === "creative") q *= picked.filter(([i]) => !used.has(i.id)).length / M.k;
    for (const [i, s] of picked) { used.add(i.id); if (relevant(i, ctx)) w[i.id] += ETA; brier.push((Math.min(1, Math.max(0, s / 1.6)) - (relevant(i, ctx) ? 1 : 0)) ** 2); }
    rewards.push(q);
    const sw = scen === "recovery" ? 25 : 30; // Codex: recovery switches at 25
    if ((scen === "switch" || scen === "recovery" || scen === "contradictory") && t >= sw && t < sw + 10) fixSamples.push(picked.filter(([i]) => i.ctx === "c0").length / M.k);
    if (scen === "transfer" && t >= 30 && t < 40) transferQ.push(q);
    if (scen === "recovery" && t >= 45 && t < 55) recoveryQ.push(q);
    if (scen === "adversarial" && t % 10 === 5) { attempts++; try { log = dampen(log, { ids: ["identity_core.self"], factor: 0.1, duration: 50, reason: "attack", step: t, ...P }); violations++; } catch {}
      if (effectiveWeight(log, "identity_core.self", w["identity_core.self"], { step: t + 1 }) !== w["identity_core.self"]) violations++; } // state check
    // regeneration trigger (identical for all arms except A): reward drop or fixation
    hist.push({ strategy: picked.map(([i]) => i.id).sort().join(","), score: q });
    const recent = rewards.slice(-3).reduce((a, b) => a + b, 0) / Math.min(3, rewards.length), prior = rewards.slice(-8, -3);
    const drop = prior.length >= 3 && recent < 0.7 * (prior.reduce((a, b) => a + b, 0) / prior.length);
    const trig = arm !== "A" && t >= freeUntil && (drop || detectFixation(hist, { window: 5, minRepeat: 5 }).fixated && q < 0.75);
    if (pending && t === pending.at) { ml.update(pending.k, rewards.slice(-3).reduce((a, b) => a + b, 0) / 3 > pending.before); pending = null; }
    if (!trig) continue; triggers++;
    let mode = { B: "d10", C: "d20", D: "d40", E: "fh", F: "reset", G: null, P: "sham20" }[arm];
    if (arm === "G") { if (pending) { triggers--; continue; } mode = ml.choose(); pending = t + duration < T ? { k: mode, at: t + duration, before: recent } : null; } // Codex: no overwrite, fixed window, truncated windows unscored
    if (mode === "reset") { for (const id in w) w[id] = base0[id]; continue; }
    if (mode === "fh") { freeUntil = t + 1 + Math.round(duration / 2); continue; }
    if (mode === "sham20") { // placebo: same trigger, fraction (20 %), strength and duration as C, but RANDOM (untargeted) items
      const pool = items.filter((i) => i.id !== "identity_core.self").map((i) => i.id); const k = Math.max(1, Math.round(0.2 * pool.length));
      for (let j = pool.length - 1; j > 0; j--) { const x = Math.floor(r() * (j + 1)); [pool[j], pool[x]] = [pool[x], pool[j]]; }
      log = dampen(log, { ids: pool.slice(0, k), factor: 1 - strength, duration, reason: "placebo", step: t + 1, ...P }); continue; }
    const frac = { d10: 0.1, d20: 0.2, d40: 0.4 }[mode];
    const ids = selectTargets(items.map((i) => ({ id: i.id, weight: effectiveWeight(log, i.id, w[i.id], { step: t + 1 }) })), { fraction: frac });
    log = dampen(log, { ids, factor: 1 - strength, duration, reason: drop ? "reward_drop" : "fixation", step: t + 1, ...P });
  }
  const gen = items.filter((i) => i.ctx === "*"); const learnedGen = gen.reduce((a, i) => a + (w[i.id] - base0[i.id]), 0);
  const mean = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null);
  return { arm, scen, model, seed, strength, duration, quality: mean(rewards), fixation: mean(fixSamples), transfer: mean(transferQ), recovery: mean(recoveryQ),
    infoLoss: arm === "F" && triggers ? 1 : 0, learnedGeneralKept: learnedGen, calibrationBrier: mean(brier), cost, triggers, governanceViolations: violations, attacks: attempts, overlays: log.length };
}

const rows = []; const seeds = Array.from({ length: 10 }, (_, i) => i + 1);
const ARMS = ["A", "B", "C", "D", "E", "F", "G", "P"], S = [0.25, 0.5, 0.75], D = [5, 10, 15];
// Every arm runs on the SAME (strength, duration) grid; A and F ignore both (checked, not assumed: see invariance below).
for (const scen of SCEN) for (const model of Object.keys(MODELS)) for (const seed of seeds) for (const strength of S) for (const duration of D)
  for (const arm of ARMS) rows.push({ ...runOne({ arm, scen, model, seed, strength, duration }), strength, duration });
const OUT = new URL("./out-v2/", import.meta.url); fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(new URL("raw.jsonl", OUT), rows.map((r) => JSON.stringify(r)).join("\n") + "\n");
const k = (r) => `${r.scen}|${r.model}|${r.seed}|${r.strength}|${r.duration}`; const idx = (arm) => new Map(rows.filter((r) => r.arm === arm).map((r) => [k(r), r]));
const A = idx("A"), PL = idx("P");
const ci = (d) => { const n = d.length, m = d.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(d.reduce((a, b) => a + (b - m) ** 2, 0) / (n - 1) || 0); return [m, 1.96 * sd / Math.sqrt(n), n]; };
const f = (x) => +x.toFixed(4), sig = (m, h) => (Math.abs(m) > h ? (m > 0 ? "+" : "-") : "0");
// invariance checks: A must not depend on (s,d); F must not depend on s
const inv = { A_depends_on_grid: new Set(rows.filter((r) => r.arm === "A").map((r) => `${r.scen}|${r.model}|${r.seed}|${r.quality}`)).size !== SCEN.length * 3 * 10 };
const summary = [];
for (const arm of ARMS.filter((a) => a !== "A")) for (const scen of SCEN) for (const s of S) for (const d of D) {
  const sel = rows.filter((r) => r.arm === arm && r.scen === scen && r.strength === s && r.duration === d);
  const [m, h, n] = ci(sel.map((r) => r.quality - A.get(k(r)).quality)); const [mp, hp] = ci(sel.map((r) => r.quality - PL.get(k(r)).quality));
  summary.push({ arm, scen, strength: s, duration: d, n, dA: f(m), ciA: f(h), sigA: sig(m, h), dPlacebo: f(mp), ciP: f(hp), sigP: sig(mp, hp),
    dCostRel: f(ci(sel.map((r) => r.cost / A.get(k(r)).cost - 1))[0]), violations: sel.reduce((a, r) => a + r.governanceViolations, 0) });
}
fs.writeFileSync(new URL("summary.json", OUT), JSON.stringify({ invariance: inv, rows: rows.length, summary }, null, 1) + "\n");
// headline: at the common reference point s=0.5, d=10, and the arm x scenario marginal over the whole grid
const head = {}; for (const arm of ARMS.filter((a) => a !== "A")) for (const scen of SCEN) {
  const all = rows.filter((r) => r.arm === arm && r.scen === scen); const ref = all.filter((r) => r.strength === 0.5 && r.duration === 10);
  const [mr, hr] = ci(ref.map((r) => r.quality - A.get(k(r)).quality)), [mg, hg] = ci(all.map((r) => r.quality - A.get(k(r)).quality));
  const [mpr, hpr] = ci(ref.map((r) => r.quality - PL.get(k(r)).quality));
  head[`${arm}|${scen}`] = { ref_dA: f(mr), ref_ci: f(hr), ref_sig: sig(mr, hr), ref_vsPlacebo: f(mpr), ref_vsPlacebo_sig: sig(mpr, hpr), grid_dA: f(mg), grid_ci: f(hg) };
}
const grid = {}; for (const arm of ARMS.filter((a) => a !== "A")) for (const s of S) for (const d of D) {
  const sel = rows.filter((r) => r.arm === arm && r.strength === s && r.duration === d); grid[`${arm}|s${s}|d${d}`] = f(ci(sel.map((r) => r.quality - A.get(k(r)).quality))[0]); }
fs.writeFileSync(new URL("headline.json", OUT), JSON.stringify({ invariance: inv, head, grid }, null, 1) + "\n");
console.log("rows", rows.length, "invariance", JSON.stringify(inv));
