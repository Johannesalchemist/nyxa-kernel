// Honest cost comparison of both gates as Node would call them. usage: node --expose-gc bench.mjs <dist dir> [wasm]
import path from "node:path"; import { pathToFileURL } from "node:url"; import { loadGate } from "../gammaRs.mjs";
const D = path.resolve(process.argv[2]), imp = (f) => import(pathToFileURL(path.join(D, f)).href);
const { evaluateProposal: js } = await imp("governance/gamma.js"); const gate = loadGate(process.argv[3]); const now = Date.parse("2026-12-27T11:00:00Z");
const pol = { allowedInV01: true, requiresHumanApproval: false, minimumMode: "draft", capabilityClass: "I1", executionRisk: "low" }, c = { toolPolicy: pol, mode: "draft", now, effectRadius: 1 };
const p = (o) => ({ target: "mailbox:/message", estimatedIrreversibility: "I1", claims: [{ tag: "FACT", source: "Johannes, 2026-12-27" }], ...o });
const cases = { "typical mailbox message": [p(), c], "file path, 3 claims, 1 evidence": [p({ target: "governed-dev:/experiments/artifact-exchange/README.md", claims: [{ tag: "FACT", source: "repo" }, { tag: "EXTERNAL_EVIDENCE", source: "web", asOf: "2026-12-27T09:00:00.000Z" }, { tag: "CLAIM", source: "x" }] }), c],
  "denied, protected path": [p({ target: "governed-dev:/src/governance/gamma.ts" }), c], "50 claims, long sources": [p({ claims: Array.from({ length: 50 }, () => ({ tag: "FACT", source: "a source text of a realistic length ".repeat(10) })) }), c] };
const run = (f, a, n) => { let k = 0; const t = process.hrtime.bigint(); for (let i = 0; i < n; i++) k += f(a[0], a[1]).reason.length; return [Number(process.hrtime.bigint() - t) / n, k]; };
const med = (x) => x.sort((a, b) => a - b)[x.length >> 1];
console.log("ns per decision (median of 9)".padEnd(36), "original".padStart(9), "Rust".padStart(9), "ratio".padStart(7));
for (const [name, a] of Object.entries(cases)) { const n = 200000; run(js, a, n); run(gate.evaluateProposal, a, n); const j = [], r = []; for (let i = 0; i < 9; i++) { j.push(run(js, a, n)[0]); r.push(run(gate.evaluateProposal, a, n)[0]); } console.log(name.padEnd(36), med(j).toFixed(0).padStart(9), med(r).toFixed(0).padStart(9), (med(r) / med(j)).toFixed(2).padStart(7)); }
const heap = (f, a) => { globalThis.gc?.(); const h = process.memoryUsage().heapUsed; const keep = []; for (let i = 0; i < 20000; i++) keep.push(f(a[0], a[1])); return (process.memoryUsage().heapUsed - h) / 20000; };
console.log("wasm memory", gate.memoryBytes(), "bytes; heap per call original/Rust", heap(js, cases["typical mailbox message"]).toFixed(0), heap(gate.evaluateProposal, cases["typical mailbox message"]).toFixed(0));
