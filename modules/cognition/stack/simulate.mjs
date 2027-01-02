// Ablation in simulated situations. Shows wiring and interactions under STATED assumptions, not a benefit for real agents.
import { createHash } from "node:crypto"; import fs from "node:fs"; import { createStack, orderBody, SWITCHES } from "./stack.mjs"; import { rng as mk } from "../counterfactual/cee.mjs";
const sha = (x) => createHash("sha256").update(JSON.stringify(x)).digest("hex"), OPT = ["a", "b", "c", "d", "e"], TOPICS = ["nord", "sued", "west", "ost"];
export const SCENARIOS = { stabil: {}, sitzungswechsel: { session: 15 }, welt_aendert_sich: { change: 40 }, alles_zusammen: { session: 15, change: 40 } };
const msg = (id, from, to, state, result, ref, body) => { const s = sha(id), e = []; let p = s; for (const st of ["ACCEPTED", "RUNNING", "COMPLETED"]) { const h = sha([p, st]); e.push({ seq: e.length + 1, state: st, prev_sha256: p, event_sha256: h, governance: { gamma_outcome: "ALLOW" }, result: st === state ? result : undefined }); p = h; } return { message: { id, from, to, correlation_id: ref, body, message_sha256: s }, events: e, head_sha256: p }; };
export function run({ on, scenario, seed, steps = 120, noise = 0.1, blind = 0.3, catchRate = 0.8 }) {
  const world = mk(seed), a = mk(seed + 7919), v = mk(seed + 104729), st = createStack({ on, options: OPT, rng: a }), good = Object.fromEntries(TOPICS.map((t) => [t, OPT[Math.floor(world() * 5)]])); const sc = SCENARIOS[scenario], lastBad = {}; let ok = 0, rep = 0, fd = 0;
  for (let i = 1; i <= steps; i++) {
    const topic = TOPICS[Math.floor(world() * 4)], n = world(), b = world(), c = world(), g = world(), g2 = world();
    if (sc.session && i % sc.session === 0) st.newSession(); if (sc.change && i % sc.change === 0) { const t = TOPICS[Math.floor(g * 4)], rest = OPT.filter((o) => o !== good[t]); good[t] = rest[Math.floor(g2 * 4)]; for (const o of OPT) delete lastBad[t + o]; }
    const ch = st.choose(topic), truth = ch.option === good[topic] && n >= noise, seen = truth || b < blind;
    const r = st.close(ch, seen, () => ({ order: { id: ch.id, owner: "jo", worker: "w" }, work: msg(ch.id, "jo", "w", "COMPLETED", "{}", ch.ref, orderBody(ch)), rev: msg(ch.id + "r", "jo", "r", "COMPLETED", JSON.stringify({ ref: ch.ref, topic: ch.topic, option: ch.option, outcome: !truth && c < catchRate ? "failed" : "worked", findings: !truth && c < catchRate ? [{ severity: "blocker" }] : [] }), ch.ref) }));
    if (truth) ok++; if (r.done && !truth) fd++; if (ch.option !== good[topic]) { if (lastBad[topic + ch.option]) rep++; lastBad[topic + ch.option] = 1; } st.learn(ch, r.learn); if (sc.session && (i + 1) % sc.session === 0) st.checkpoint();
  }
  return { success: ok / steps, repeated: rep / steps, falseDone: fd / steps };
}
const mean = (x) => x.reduce((p, q) => p + q, 0) / x.length;
const ci = (d, R) => { const m = []; for (let i = 0; i < 2000; i++) m.push(mean(d.map(() => d[Math.floor(R() * d.length)]))); m.sort((p, q) => p - q); return [m[50], m[1949]].map((x) => +x.toFixed(3)); };
export const ARMS = { nichts: [], alles: [...SWITCHES], ...Object.fromEntries(SWITCHES.map((k) => ["ohne_" + k, SWITCHES.filter((x) => x !== k)])), ...Object.fromEntries(SWITCHES.map((k) => ["nur_" + k, [k]])) };
if (process.argv[2]) { const N = +process.argv[2], BASE = +(process.argv[4] ?? 1000), out = {}, B = mk(1);
  for (const sc of Object.keys(SCENARIOS)) { const res = Object.fromEntries(Object.entries(ARMS).map(([k, on]) => [k, Array.from({ length: N }, (_, s) => run({ on, scenario: sc, seed: BASE + s }))])); out[sc] = {};
    for (const [k, r] of Object.entries(res)) { const ref = k.startsWith("ohne_") ? "alles" : "nichts"; out[sc][k] = Object.fromEntries(["success", "repeated", "falseDone"].map((f) => [f, { mean: +mean(r.map((x) => x[f])).toFixed(3), vs: ref, diff: +mean(r.map((x, i) => x[f] - res[ref][i][f])).toFixed(3), ci95: ci(r.map((x, i) => x[f] - res[ref][i][f]), B) }])); } }
  fs.writeFileSync(process.argv[3], JSON.stringify({ n: N, seedBase: BASE, steps: 120, out }, null, 1)); }
