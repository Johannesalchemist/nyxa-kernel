// H8 v3 (Codex re-review m-a962bbb4): tree-wide limits and termination. Static tests always run; live tests run on a host with a
// systemd backend (FREEHAND_TREE_BACKEND=systemd-user|systemd-system) and run hostile code WITHOUT the node permission layer, i.e.
// they simulate a failed language sandbox and prove the OS layer alone holds. Lessons: docs/lessons (L-H8).
import test from "node:test"; import { readFileSync } from "node:fs"; import fs from "node:fs"; import assert from "node:assert/strict"; import { execFileSync } from "node:child_process";
import { launchCommand, treeProps, systemProps, runJailed, killUnit, probeBackend, governedFreehandIsolated, ISOLATION_LIMITS } from "./freehandIsolated.mjs";
const L = { ...ISOLATION_LIMITS };
const props = (lc) => lc.args.filter((_, i, a) => a[i - 1] === "-p");

test("H8v3 static: production launch = transient unit with tree budget, dedicated UID, no network, syscall filter; prlimit+node inside", () => {
  const lc = launchCommand("systemd-system", L, "0", "nyxa-freehand-x"); const p = props(lc);
  assert.equal(lc.cmd, "/usr/bin/systemd-run"); assert.ok(lc.args.includes("--unit=nyxa-freehand-x")); assert.ok(!lc.args.includes("--user"));
  for (const d of ["MemoryMax=256M", "MemorySwapMax=0", "TasksMax=32", "CPUQuota=50%", "KillMode=control-group", "DynamicUser=yes", "PrivateNetwork=yes",
    "IPAddressDeny=any", "ProtectSystem=strict", "ProtectHome=yes", "NoNewPrivileges=yes", "CapabilityBoundingSet=", "SystemCallFilter=@system-service", "Environment="])
    assert.ok(p.includes(d), d);
  assert.ok(p.some((x) => x.startsWith("RuntimeMaxSec=")), "kernel-side backstop independent of the parent");
  const inner = lc.args.slice(lc.args.indexOf("--") + 1); assert.deepEqual(inner.slice(0, 3), ["/usr/bin/env", "-i", "/usr/bin/prlimit"]); assert.ok(inner.includes("--permission"));
});
test("H8v3 static: user backend has the tree budget but NOT the dedicated UID (dev/verify only); prlimit has neither", () => {
  const u = props(launchCommand("systemd-user", L, "0", "u")); for (const d of treeProps(L)) assert.ok(u.includes(d), d); assert.ok(!u.includes("DynamicUser=yes"));
  assert.ok(!systemProps().some((x) => /^MemoryMax/.test(x)), "tree budget lives in treeProps only (single source)");
  assert.equal(launchCommand("prlimit", L, "0", "p").cmd, "/usr/bin/prlimit");
  assert.throws(() => launchCommand("docker", L, "0", "d"), /unknown_backend/);
});
test("H8v3 NEG fail-closed: default is the production backend; prlimit only with explicit insecure-dev opt-in; unknown refused", async () => {
  const a = { problem: "p", memoryIds: [], proposeSrc: "()=>({candidate:1})", evaluateSrc: "(c)=>c" };
  assert.equal((await governedFreehandIsolated({ ...a, backend: "prlimit" })).error, "tree_isolation_required");
  assert.equal((await governedFreehandIsolated({ ...a, backend: "vm" })).error, "unknown_backend");
});

test("H8 static (m-44f7234c): confirmation = cgroup empty or gone, never unit state alone; settle window for never-started units", async () => {
  const CG = "/system.slice/u1.service";
  const show = (o) => ({ code: 0, out: `LoadState=${o.l}\nActiveState=${o.a}\nControlGroup=${o.cg ?? ""}` });
  // 1) failed unit but cgroup still populated (stop escalation timed out) -> NOT confirmed
  const stuck = await killUnit("systemd-system", "u1", {}, { attempts: 4, intervalMs: 1, ctl: async (a) => a.includes("show") ? show({ l: "loaded", a: "failed", cg: CG }) : { code: 0, out: "" }, readCg: async () => "populated 1\nfrozen 0" });
  assert.equal(stuck.confirmed, false); assert.equal(stuck.reason, "cgroup_still_populated");
  // 2) preemption: kill sent once, then cgroup empties -> confirmed with the cgroup it checked
  const calls = []; let n = 0;
  const ok = await killUnit("systemd-system", "u1", {}, { intervalMs: 1, ctl: async (a) => { calls.push(a.join(" ")); return a.includes("show") ? show({ l: "loaded", a: ++n < 3 ? "deactivating" : "inactive", cg: CG }) : { code: 0, out: "" }; },
    readCg: async () => (n < 3 ? "populated 1" : "populated 0") });
  assert.deepEqual(ok, { confirmed: true, cgroup: CG }); assert.equal(calls.filter((c) => c.includes("--kill-who=all")).length, 1);
  // 3) unit collected after the cgroup was seen: ENOENT on the cgroup = gone -> confirmed
  let m = 0; const gone = await killUnit("systemd-user", "u2", {}, { exited: true, intervalMs: 1, ctl: async () => (++m === 1 ? show({ l: "loaded", a: "active", cg: CG }) : show({ l: "not-found", a: "inactive" })), readCg: async () => (m === 1 ? "populated 1" : null) });
  assert.equal(gone.confirmed, true);
  // 4) never loaded: confirmed only after the settle window of consecutive not-found answers
  let k = 0; const never = await killUnit("systemd-system", "u3", {}, { launcherGone: true, intervalMs: 1, settle: 5, ctl: async () => { k++; return show({ l: "not-found", a: "inactive" }); } });
  assert.deepEqual(never, { confirmed: true, reason: "never_started" }); assert.equal(k, 5);
  // 4b) 31d2d85 HIGH: absence without an observed launcher exit is never confirmation
  const alive = await killUnit("systemd-system", "u3b", {}, { attempts: 12, intervalMs: 1, settle: 5, ctl: async () => show({ l: "not-found", a: "inactive" }) });
  assert.deepEqual(alive.confirmed, false); assert.equal(alive.reason, "launcher_not_observed_exited");
  // 4c) 31d2d85 HIGH: a manager error breaks the not-found series (4 + error + 4 never reaches settle 5)
  let q = 0; const broken = await killUnit("systemd-system", "u3c", {}, { launcherGone: true, attempts: 9, intervalMs: 1, settle: 5, ctl: async () => (++q === 5 ? { code: 1, out: "" } : show({ l: "not-found", a: "inactive" })) });
  assert.equal(broken.confirmed, false);
  // 5) manager/authorization errors are never evidence; prlimit has no cgroup
  assert.equal((await killUnit("systemd-system", "u4", {}, { attempts: 3, intervalMs: 1, ctl: async () => ({ code: 1, out: "Failed to connect to bus" }) })).confirmed, false);
  assert.equal((await killUnit("prlimit", "u5")).confirmed, false);
  // 6) after a normal exit nothing is killed
  const c6 = []; await killUnit("systemd-system", "u6", {}, { exited: true, intervalMs: 1, ctl: async (a) => { c6.push(a.join(" ")); return show({ l: "not-found", a: "inactive" }); } });
  assert.ok(c6.every((x) => x.includes(" show ") || x.startsWith("show")), "no kill/stop after a normal exit");
});
test("H8 static (31d2d85): runJailed passes an observed launcher exit, never an assumed one", () => {
  const src = readFileSync(new URL("./freehandIsolated.mjs", import.meta.url), "utf8");
  assert.match(src, /const launcherGone = c\.exitCode !== null \|\| c\.signalCode !== null;/); assert.match(src, /killUnit\(backend, unit, env, \{ exited, launcherGone \}\)/);
});
test("H8 static (m-44f7234c MEDIUM): an unconfirmed kill overrides preemption errors and reaches the caller with its cause", () => {
  const src = readFileSync(new URL("./freehandIsolated.mjs", import.meta.url), "utf8");
  assert.match(src, /error: "kill_unconfirmed", cause: r\.error \?\? null, kill: k/); assert.match(src, /kill: r\.kill \?\? null/);
});
const BK = process.env.FREEHAND_TREE_BACKEND; const live = BK && probeBackend(BK).ok;
const opt = { skip: live ? false : `no systemd backend here (set FREEHAND_TREE_BACKEND and run on Server B); probe=${BK ?? "unset"}` };
const T = { ...L, nproc: 100000, cpuSeconds: 20, hardMs: 4000 };   // loosen the INNER layer so the cgroup alone is tested
const alive = (marker) => execFileSync("ps", ["-eo", "args"], { encoding: "utf8" }).split("\n").filter((l) => l.includes(marker) && !l.includes("ps -eo")).length;

test("H8v3 LIVE NEG: setsid / double-fork descendants die with the unit (no language sandbox)", opt, async () => {
  // m-c7119c0d: no `exec -a` (dash), PIDs tracked by a unique sleep argument instead of substring counting
  const m = `300.${process.pid}${Date.now() % 100000}`;
  const code = `const cp=require("child_process");cp.spawn("/usr/bin/setsid",["/bin/sleep","${m}"],{detached:true,stdio:"ignore"}).unref();` +
    `cp.spawn("/bin/sh",["-c","(/bin/sleep ${m} &)"],{detached:true,stdio:"ignore"}).unref();setTimeout(()=>{process.stdout.write("spawned");for(;;){}},300)`;
  const pidsOf = () => { try { return execFileSync("pgrep", ["-x", "-f", `/bin/sleep ${m}`], { encoding: "utf8" }).split("\n").filter(Boolean).map(Number); } catch { return []; } };
  const run = runJailed(BK, T, code, "", { nodePermission: false }); const seen = new Set(); let settled = false; run.then(() => { settled = true; });
  while (!settled) { for (const p of pidsOf()) seen.add(p); await new Promise((s) => setTimeout(s, 50)); }
  const r = await run;
  assert.equal(seen.size, 2, `both escaped descendants must have been observed alive before the kill (pids=${[...seen]})`);
  assert.equal(r.error, "hard_deadline_preempted"); assert.match(r.out, /spawned/); assert.equal(r.kill?.confirmed, true, "kill confirmed by systemd");
  await new Promise((s) => setTimeout(s, 300));
  for (const p of seen) assert.ok(!fs.existsSync(`/proc/${p}`) || !fs.readFileSync(`/proc/${p}/cmdline`, "utf8").includes(m), `descendant ${p} survived`);
});
test("H8v3 LIVE NEG: aggregate memory of several processes is bounded by memory.max (each one alone would fit)", opt, async () => {
  const kid = `const b=[];for(let i=0;i<6;i++){b.push(Buffer.alloc(32*1024*1024,1))}setInterval(()=>b.length,1000)`;   // 192 MB each
  const code = `const cp=require("child_process");for(let i=0;i<4;i++)cp.spawn(process.execPath,["-e",${JSON.stringify(kid)}],{stdio:"ignore"});` +
    `process.stdout.write("spawned;");setTimeout(()=>{process.stdout.write("held");process.exit(0)},2500)`;
  const r = await runJailed(BK, { ...T, addressSpaceMb: 4096, hardMs: 6000 }, code, "", { nodePermission: false });
  assert.match(r.out, /^spawned;/, `children must really have been started: ${JSON.stringify(r)}`);
  assert.ok(!/held/.test(r.out) || r.code !== 0, `4 x 192 MB must not coexist under ${T.treeMemoryMb}M: ${JSON.stringify({ code: r.code, signal: r.signal, out: r.out })}`);
});
test("H8v3 LIVE NEG: pids.max caps the whole tree (fork bomb)", opt, async () => {
  const code = `const cp=require("child_process");let n=0;for(let i=0;i<200;i++){try{cp.spawn("/bin/sleep",["5"],{stdio:"ignore"}).on("error",()=>{});n++}catch{}}` +
    `setTimeout(()=>{const c=require("fs").readFileSync("/proc/self/cgroup","utf8").trim().split(":").pop();` +
    `process.stdout.write(require("fs").readFileSync("/sys/fs/cgroup"+c+"/pids.current","utf8").trim());process.exit(0)},800)`;
  const r = await runJailed(BK, T, code, "", { nodePermission: false });
  assert.match(r.out, /^\d+$/, `pids.current must be read: ${JSON.stringify(r)}`); assert.ok(Number(r.out) >= 2,"the tree really forked");
  assert.ok(Number(r.out) <= T.treeTasks, `pids.current=${r.out} must be <= ${T.treeTasks}`);
});
test("H8v3 LIVE: kernel CPU limit fires before the watchdog; normal run still succeeds afterwards", opt, async () => {
  const t0 = Date.now(); const r = await runJailed(BK, { ...L, cpuSeconds: 1, hardMs: 10000 }, "process.stdout.write('started');for(;;){}");
  assert.equal(r.out, "started", "the child really started (not an early start failure)"); assert.ok(r.signal === "SIGXCPU" || r.signal === "SIGKILL" || (r.code ?? 0) > 128, JSON.stringify(r));
  assert.notEqual(r.error, "kill_unconfirmed", "the kernel-terminated unit must be confirmed gone"); assert.equal(r.kill?.confirmed, true);
  assert.notEqual(r.error, "hard_deadline_preempted", "kernel limit, not the parent watchdog"); assert.ok(Date.now() - t0 < 5000);
  const ok = await governedFreehandIsolated({ problem: "p", memoryIds: [], proposeSrc: "(c,r)=>({candidate:r()})", evaluateSrc: "(c)=>c", budget: { maxSteps: 2 }, backend: BK });
  assert.equal(ok.ok, true, JSON.stringify(ok));
});
