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
// v3 (Codex re-review m-a962bbb4, H8 HIGH x2): rlimits are per process (NPROC per UID), the process-group kill misses setsid
// descendants. Now the OUTERMOST layer is a transient systemd unit per run = its own cgroup: memory.max (incl. external memory,
// whole tree), memory.swap.max=0, pids.max, CPU quota, RuntimeMaxSec backstop, KillMode=control-group; in production
// (backend "systemd-system") additionally a dedicated DynamicUser UID, no network, read-only/empty file system, syscall filter,
// no capabilities. Termination = kill the cgroup (catches setsid/double-fork descendants). The prlimit + node --permission
// layers stay as INNER layers; the language sandbox is never the only boundary. Without a tree-limiting backend the call is
// refused (fail closed) unless a test explicitly opts into the insecure dev backend.
// Provenance: Claude Code, 2026-12-08 / 2026-12-09.
import { spawn, spawnSync } from "node:child_process"; import { randomUUID } from "node:crypto"; import { readFileSync, mkdtempSync, rmSync } from "node:fs"; import os from "node:os"; import path from "node:path";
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
export const ISOLATION_LIMITS = Object.freeze({ maxInputBytes: 64 * 1024, maxOutputBytes: 256 * 1024, addressSpaceMb: 768, heapMb: 32, cpuSeconds: 2, nproc: 1, nofile: 32, hardMs: 3000,
  treeMemoryMb: 256, treeTasks: 32, cpuQuotaPercent: 50 });
export const BACKENDS = Object.freeze(["systemd-system", "systemd-user", "prlimit"]);
const PRLIMIT = "/usr/bin/prlimit", SYSTEMD_RUN = "/usr/bin/systemd-run", SYSTEMCTL = "/usr/bin/systemctl";
/** Inner layer: per-process rlimits + node permission model (exported so tests run hostile code through the SAME layers). */
// RLIMIT_NPROC counts threads of the REAL UID: meaningful only for a dedicated UID (systemd-system: = tree task budget, node needs
// ~10 threads) or as root-free dev fallback; under a shared login UID (systemd-user) it is omitted and pids.max is the bound.
export function jailArgs(L, code, { nodePermission = true, nproc = L.nproc } = {}) {
  return [`--as=${L.addressSpaceMb * 1024 * 1024}`, `--cpu=${L.cpuSeconds}:${L.cpuSeconds + 1}`, ...(nproc == null ? [] : [`--nproc=${nproc}`]), "--fsize=0", "--core=0", `--nofile=${L.nofile}`, "--",
    process.execPath, ...(nodePermission ? ["--permission", "--disallow-code-generation-from-strings"] : []), `--max-old-space-size=${L.heapMb}`, "-e", code];
}
/** Outer layer, both systemd backends: the cgroup budget for the WHOLE process tree. */
export function treeProps(L) {
  return [`MemoryMax=${L.treeMemoryMb}M`, "MemorySwapMax=0", `TasksMax=${L.treeTasks}`, `CPUQuota=${L.cpuQuotaPercent}%`,
    `RuntimeMaxSec=${Math.ceil(L.hardMs / 1000) + 1}`, "KillMode=control-group", "KillSignal=SIGKILL", "SendSIGKILL=yes", "OOMPolicy=kill"];
}
/** Production only (system manager): dedicated UID and OS-enforced fs/network/syscall isolation independent of node. */
export function systemProps() {
  return ["DynamicUser=yes", "PrivateNetwork=yes", "IPAddressDeny=any", "RestrictAddressFamilies=AF_UNIX", "PrivateTmp=yes", "PrivateDevices=yes", "PrivateIPC=yes",
    "ProtectSystem=strict", "ProtectHome=yes", "ProtectProc=invisible", "ProcSubset=pid", "TemporaryFileSystem=/var /srv /opt /mnt /media",
    "NoNewPrivileges=yes", "CapabilityBoundingSet=", "AmbientCapabilities=", "RestrictNamespaces=yes", "RestrictSUIDSGID=yes", "RestrictRealtime=yes",
    "LockPersonality=yes", "ProtectKernelTunables=yes", "ProtectKernelModules=yes", "ProtectKernelLogs=yes", "ProtectControlGroups=yes", "ProtectClock=yes",
    "ProtectHostname=yes", "SystemCallArchitectures=native", "SystemCallFilter=@system-service", "SystemCallFilter=~@privileged @mount @debug @module @reboot @swap @raw-io @cpu-emulation @obsolete",
    "UMask=0077", "WorkingDirectory=/tmp", "Environment="];
}
/** Full launch description for a backend; `unit` names the transient unit (= the cgroup that termination kills). */
export function launchCommand(backend, L, code, unit, { nodePermission = true } = {}) {
  const nproc = backend === "prlimit" ? L.nproc : backend === "systemd-system" ? L.treeTasks : null;
  const inner = [PRLIMIT, ...jailArgs(L, code, { nodePermission, nproc })];
  if (backend === "prlimit") return { cmd: PRLIMIT, args: inner.slice(1), env: {}, detached: true };
  const user = backend === "systemd-user"; if (!user && backend !== "systemd-system") throw new Error("unknown_backend");
  const props = [...treeProps(L), ...(user ? [] : systemProps())].flatMap((p) => ["-p", p]);
  const env = user ? { XDG_RUNTIME_DIR: process.env.XDG_RUNTIME_DIR || `/run/user/${process.getuid()}` } : {};
  // the service manager injects its own environment (PATH, INVOCATION_ID, manager vars): env -i guarantees an empty one inside
  return { cmd: SYSTEMD_RUN, args: [...(user ? ["--user"] : []), "--wait", "--pipe", "--collect", "--quiet", `--unit=${unit}`, ...props, "--", "/usr/bin/env", "-i", ...inner], env, detached: true };
}
/** Terminate the whole cgroup (every descendant, also setsid/double-forked ones) WITHOUT blocking the event loop, and confirm it:
 * resolves {confirmed:true} only once systemd reports the unit gone (inactive/failed/unknown). m-4a4e8a1f MEDIUM (H8). */
const sysctl = (args, env, timeout = 5000) => new Promise((resolve) => {
  const c = spawn(SYSTEMCTL, args, { env: { ...process.env, ...env }, stdio: ["ignore", "pipe", "ignore"] }); let o = "";
  const t = setTimeout(() => { try { c.kill("SIGKILL"); } catch { /* gone */ } resolve({ code: null, out: o }); }, timeout);
  c.stdout.on("data", (d) => { o += d; }); c.on("error", () => { clearTimeout(t); resolve({ code: null, out: o }); });
  c.on("close", (code) => { clearTimeout(t); resolve({ code, out: o.trim() }); });
});
// m-b8614b8e: with --collect a finished unit is unloaded at once; systemd then answers is-active with "inactive" (exit 3) for the
// unknown name, which IS proof that no unit and no cgroup of that name exists. After a normal exit (systemd-run --wait returned)
// nothing is killed, only confirmed; after a preemption the whole cgroup is killed first.
export async function killUnit(backend, unit, env = {}, { attempts = 20, intervalMs = 100, ctl = sysctl, exited = false } = {}) {
  if (backend === "prlimit") return { confirmed: false, reason: "no_cgroup" };
  const u = backend === "systemd-user" ? ["--user"] : [];
  if (!exited) { await ctl([...u, "kill", "--signal=SIGKILL", "--kill-who=all", unit], env); await ctl([...u, "stop", "--no-block", unit], env); }
  for (let i = 0; i < attempts; i++) {
    const r = await ctl([...u, "is-active", unit], env, 2000);
    if (r.code !== null && r.code !== 0 && /^(inactive|failed)$/.test(r.out)) return { confirmed: true };   // m-c7119c0d: empty/error output is NOT confirmation
    await new Promise((res) => setTimeout(res, intervalMs));
  }
  return { confirmed: false, reason: "unit_still_active" };
}
/** Is a tree-limiting backend usable here? (probe = a trivial transient unit; used by callers and the deploy --verify). */
export function probeBackend(backend) {
  if (backend === "prlimit") return { ok: spawnSync(PRLIMIT, ["--version"], { stdio: "ignore" }).status === 0, tree: false };
  try { const { cmd, args, env } = launchCommand(backend, { ...ISOLATION_LIMITS }, "process.stdout.write('ok')", `nyxa-freehand-probe-${randomUUID()}`);
    const r = spawnSync(cmd, args, { env, input: "", encoding: "utf8", timeout: 15000 }); return { ok: r.status === 0 && r.stdout === "ok", tree: true, stderr: String(r.stderr ?? "").slice(0, 200) };
  } catch { return { ok: false, tree: true }; }
}
export function governedFreehandIsolated({ problem, memoryIds, proposeSrc, evaluateSrc, seed = 1, budget = {}, limits = {}, backend = "systemd-system", allowInsecureDev = false }) {
  const L = { ...ISOLATION_LIMITS, ...limits };
  if (!BACKENDS.includes(backend)) return Promise.resolve({ ok: false, error: "unknown_backend" });
  // fail closed: without a cgroup there is no tree-wide budget and no reliable termination of descendants
  if (backend === "prlimit" && !allowInsecureDev) return Promise.resolve({ ok: false, error: "tree_isolation_required" });
  if (typeof proposeSrc !== "string" || typeof evaluateSrc !== "string") return Promise.resolve({ ok: false, error: "callbacks_must_be_source" });
  const payload = JSON.stringify({ problem, memoryIds, propose: proposeSrc, evaluate: evaluateSrc, seed, budget, fhSrc: FH_SRC });
  if (Buffer.byteLength(JSON.stringify({ problem, memoryIds, proposeSrc, evaluateSrc })) > L.maxInputBytes) return Promise.resolve({ ok: false, error: "input_over_budget" });
  return runJailed(backend, L, CHILD, payload).then((r) => {
    if (r.error) return { ok: false, error: r.error };
    if (r.signal === "SIGXCPU") return { ok: false, error: "cpu_budget" };
    try { const o = JSON.parse(r.out); return o && typeof o === "object" ? o : { ok: false, error: "child_output_invalid" }; }
    catch { return { ok: false, error: /heap|memory|allocation/i.test(r.err) ? "memory_budget" : r.signal === "SIGKILL" || r.code === 137 ? "killed" : `child_failed:${r.code ?? r.signal}` }; }
  });
}
/** Run `code` through the chosen backend; resolves {out, err, code, signal, error?, unit}. Exported for the tree tests. */
export function runJailed(backend, L, code, input = "", { nodePermission = true } = {}) {
  const unit = `nyxa-freehand-${randomUUID()}`; const { cmd, args, env, detached } = launchCommand(backend, L, code, unit, { nodePermission });
  const cwd = mkdtempSync(path.join(os.tmpdir(), "freehand-"));
  return new Promise((resolve) => {
    let done = false, out = "", err = "";
    const c = spawn(cmd, args, { cwd, env, stdio: ["pipe", "pipe", "pipe"], detached });
    const finish = async (r) => { if (done) return; done = true; clearTimeout(t);
      const exited = r.error === undefined;   // systemd-run --wait returned on its own: the unit has finished
      if (!exited) try { process.kill(-c.pid, "SIGKILL"); } catch { /* already gone */ }
      const k = await killUnit(backend, unit, env, { exited });
      rmSync(cwd, { recursive: true, force: true });
      // fail closed: a tree backend whose kill is not confirmed reports it, whatever the child printed
      if (backend !== "prlimit" && !k.confirmed) return resolve({ unit, out, err, ...r, error: r.error ?? "kill_unconfirmed", kill: k });
      resolve({ unit, out, err, ...r, kill: k }); };
    const t = setTimeout(() => finish({ error: "hard_deadline_preempted" }), L.hardMs);
    c.stdout.on("data", (d) => { out += d; if (out.length > L.maxOutputBytes) finish({ error: "output_over_budget" }); });
    c.stderr.on("data", (d) => { if (err.length < 4096) err += d; });
    c.stdin.on("error", () => undefined); c.on("error", () => finish({ error: "spawn_failed" }));
    c.on("close", (code, signal) => finish({ code, signal }));
    c.stdin.end(input);
  });
}
