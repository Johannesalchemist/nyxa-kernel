// CRG-01 v2.2 hard isolation for governed FreeHand, v2 (Codex H8 + Ari 2026-12-08): a SEPARATE CHILD PROCESS, not a thread.
// Layers, outermost first:
//  1. kernel rlimits via prlimit: address space (covers V8 heap AND external/ArrayBuffer memory), CPU seconds, process count,
//     file size 0, no core dumps, few file descriptors;
//  2. Node permission model (--permission without any --allow-*): no file system, no child processes, no worker threads,
//     no native addons; --disallow-code-generation-from-strings;
//  3. empty environment, fresh empty temporary working directory, only stdin/stdout/stderr pipes (no inherited descriptors);
//  4. inside the child: callbacks arrive as SOURCE TEXT and run in an empty vm context without codegen;
//  5. hard wall-clock deadline: the parent kills the child's whole process group (detached + kill(-pid)).
// The parent never evaluates callback code, caps stdout, and stays responsive whatever the child does.
// Provenance: Claude Code, 2026-12-08.
import { spawn } from "node:child_process"; import { readFileSync, mkdtempSync, rmSync } from "node:fs"; import os from "node:os"; import path from "node:path";
const FH_SRC = "(() => {" + readFileSync(new URL("./freehand.mjs", import.meta.url), "utf8").replace(/^export /gm, "") + "; return governedFreehand; })()";
const CHILD = String.raw`
const vm = require("node:vm"); let input = "";
process.stdin.setEncoding("utf8"); process.stdin.on("data", (d) => { input += d; });
process.stdin.on("end", () => { let out;
  try { const w = JSON.parse(input);
    const ctx = vm.createContext(Object.create(null), { codeGeneration: { strings: false, wasm: false } });
    const run = (src) => vm.runInContext("(" + src + ")", ctx);
    const propose = run(w.propose), evaluate = run(w.evaluate);
    let s = w.seed >>> 0; const rng = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32);
    const fh = vm.runInContext(w.fhSrc, vm.createContext({ structuredClone, Date, Error, Object, Number, Set }));
    out = { ok: true, out: fh({ problem: w.problem, memoryIds: w.memoryIds, propose, evaluate, rng, budget: w.budget }) };
  } catch (e) { out = { ok: false, error: String(e && e.message || e).slice(0, 200) }; }
  process.stdout.write(JSON.stringify(out));
});`;
export const ISOLATION_LIMITS = Object.freeze({ maxInputBytes: 64 * 1024, maxOutputBytes: 256 * 1024, addressSpaceMb: 768, heapMb: 32, cpuSeconds: 2, nproc: 1, nofile: 32, hardMs: 3000 });
/** The exact jail command line (exported so tests can run hostile code through the SAME outer layers without the vm). */
export function jailArgs(L, code) {
  return [`--as=${L.addressSpaceMb * 1024 * 1024}`, `--cpu=${L.cpuSeconds}:${L.cpuSeconds + 1}`, `--nproc=${L.nproc}`, "--fsize=0", "--core=0", `--nofile=${L.nofile}`, "--",
    process.execPath, "--permission", "--disallow-code-generation-from-strings", `--max-old-space-size=${L.heapMb}`, "-e", code];
}
export function governedFreehandIsolated({ problem, memoryIds, proposeSrc, evaluateSrc, seed = 1, budget = {}, limits = {} }) {
  const L = { ...ISOLATION_LIMITS, ...limits };
  if (typeof proposeSrc !== "string" || typeof evaluateSrc !== "string") return Promise.resolve({ ok: false, error: "callbacks_must_be_source" });
  const payload = JSON.stringify({ problem, memoryIds, propose: proposeSrc, evaluate: evaluateSrc, seed, budget, fhSrc: FH_SRC });
  if (Buffer.byteLength(JSON.stringify({ problem, memoryIds, proposeSrc, evaluateSrc })) > L.maxInputBytes) return Promise.resolve({ ok: false, error: "input_over_budget" });
  const cwd = mkdtempSync(path.join(os.tmpdir(), "freehand-"));
  const args = jailArgs(L, CHILD);
  return new Promise((resolve) => {
    let done = false, out = "", err = "";
    const c = spawn("prlimit", args, { cwd, env: {}, stdio: ["pipe", "pipe", "pipe"], detached: true });
    const finish = (r) => { if (done) return; done = true; clearTimeout(t); try { process.kill(-c.pid, "SIGKILL"); } catch { /* already gone */ } rmSync(cwd, { recursive: true, force: true }); resolve(r); };
    const t = setTimeout(() => finish({ ok: false, error: "hard_deadline_preempted" }), L.hardMs);
    c.stdout.on("data", (d) => { out += d; if (out.length > L.maxOutputBytes) finish({ ok: false, error: "output_over_budget" }); });
    c.stderr.on("data", (d) => { if (err.length < 4096) err += d; });
    c.stdin.on("error", () => undefined); c.on("error", () => finish({ ok: false, error: "spawn_failed" }));
    c.on("close", (code, signal) => {
      if (done) return;
      if (signal === "SIGXCPU" || (signal === "SIGKILL" && !out)) return finish({ ok: false, error: signal === "SIGXCPU" ? "cpu_budget" : "killed" });
      try { const r = JSON.parse(out); return finish(r && typeof r === "object" ? r : { ok: false, error: "child_output_invalid" }); }
      catch { return finish({ ok: false, error: /heap|memory|allocation/i.test(err) ? "memory_budget" : `child_failed:${code ?? signal}` }); }
    });
    c.stdin.end(payload);
  });
}
