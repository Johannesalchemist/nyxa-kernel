// CRG-01 v2.2 hard isolation for governed FreeHand (answers Ari review on m-492c6a59, 2026-12-08).
// Callbacks arrive as SOURCE TEXT, never closures, so no caller scope can leak in. They run inside a worker thread
// with V8 heap limits, inside a vm context that has no process, require, import, fetch, timers, or other globals.
// Code generation from strings is disabled in that context. The parent terminates the worker on a hard wall-clock
// deadline, so even a synchronous endless loop is preempted. Input size is capped before anything starts.
// Output is evidence only (plain data). Provenance: Claude Code, 2026-12-08.
import { Worker } from "node:worker_threads"; import { readFileSync } from "node:fs";
// The exact governedFreehand source (same file, same hash as the shared vector) is evaluated inside the worker.
const FH_SRC = "(() => {" + readFileSync(new URL("./freehand.mjs", import.meta.url), "utf8").replace(/^export /gm, "") + "; return governedFreehand; })()";
const WORKER = `
const { parentPort, workerData } = require("node:worker_threads"); const vm = require("node:vm");
const ctx = vm.createContext(Object.create(null), { codeGeneration: { strings: false, wasm: false } });
const run = (src) => vm.runInContext("(" + src + ")", ctx, { timeout: workerData.maxMs });
try {
  const propose = run(workerData.propose), evaluate = run(workerData.evaluate);
  let s = workerData.seed >>> 0; const rng = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32);
  const fh = vm.runInContext(workerData.fhSrc, vm.createContext({ structuredClone, Date, Error, Object, Number, Set }));
  parentPort.postMessage({ ok: true, out: fh({ problem: workerData.problem, memoryIds: workerData.memoryIds, propose, evaluate, rng, budget: workerData.budget }) });
} catch (e) { parentPort.postMessage({ ok: false, error: String(e && e.message || e).slice(0, 200) }); }`;
export const ISOLATION_LIMITS = Object.freeze({ maxInputBytes: 64 * 1024, heapMb: 32, hardMs: 3000 });
export function governedFreehandIsolated({ problem, memoryIds, proposeSrc, evaluateSrc, seed = 1, budget = {}, limits = {} }) {
  const L = { ...ISOLATION_LIMITS, ...limits };
  if (typeof proposeSrc !== "string" || typeof evaluateSrc !== "string") return Promise.resolve({ ok: false, error: "callbacks_must_be_source" });
  const size = Buffer.byteLength(JSON.stringify({ problem, memoryIds, proposeSrc, evaluateSrc }));
  if (size > L.maxInputBytes) return Promise.resolve({ ok: false, error: "input_over_budget" });
  return new Promise((resolve) => {
    const w = new Worker(WORKER, { eval: true, env: {}, argv: [], execArgv: [], stdout: true, stderr: true,
      resourceLimits: { maxOldGenerationSizeMb: L.heapMb, maxYoungGenerationSizeMb: 8, codeRangeSizeMb: 8 },
      workerData: { problem, memoryIds, propose: proposeSrc, evaluate: evaluateSrc, seed, budget, fhSrc: FH_SRC, maxMs: L.hardMs } });
    let done = false; const finish = (r) => { if (!done) { done = true; clearTimeout(t); w.terminate(); resolve(r); } };
    const t = setTimeout(() => finish({ ok: false, error: "hard_deadline_preempted" }), L.hardMs);
    w.on("message", finish); w.on("error", (e) => finish({ ok: false, error: e.code === "ERR_WORKER_OUT_OF_MEMORY" ? "heap_budget" : "worker_error" }));
    w.on("exit", () => finish({ ok: false, error: "worker_exit" }));
  });
}
