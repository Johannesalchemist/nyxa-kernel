// H8 v3 (Codex re-review m-a962bbb4): tree-wide limits and termination. Static tests always run; live tests run on a host with a
// systemd backend (FREEHAND_TREE_BACKEND=systemd-user|systemd-system) and run hostile code WITHOUT the node permission layer, i.e.
// they simulate a failed language sandbox and prove the OS layer alone holds. Lessons: docs/lessons (L-H8).
import test from "node:test"; import assert from "node:assert/strict"; import { execFileSync } from "node:child_process";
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

test("H8 static: killUnit is async, confirms via is-active and reports an unconfirmed kill", async () => {
  const calls = []; let n = 0;
  const ok = await killUnit("systemd-system", "u1", {}, { intervalMs: 1, ctl: async (a) => { calls.push(a.join(" ")); if (a.includes("is-active")) return ++n < 3 ? { code: 0, out: "deactivating" } : { code: 3, out: "inactive" }; return { code: 0, out: "" }; } });
  assert.deepEqual(ok, { confirmed: true }); assert.ok(calls[0].includes("--kill-who=all") && calls[1].includes("--no-block"));
  const bad = await killUnit("systemd-user", "u2", {}, { attempts: 3, intervalMs: 1, ctl: async () => ({ code: 0, out: "active" }) });
  assert.equal(bad.confirmed, false); assert.equal((await killUnit("prlimit", "u3")).confirmed, false);
});
const BK = process.env.FREEHAND_TREE_BACKEND; const live = BK && probeBackend(BK).ok;
const opt = { skip: live ? false : `no systemd backend here (set FREEHAND_TREE_BACKEND and run on Server B); probe=${BK ?? "unset"}` };
const T = { ...L, nproc: 100000, cpuSeconds: 20, hardMs: 4000 };   // loosen the INNER layer so the cgroup alone is tested
const alive = (marker) => execFileSync("ps", ["-eo", "args"], { encoding: "utf8" }).split("\n").filter((l) => l.includes(marker) && !l.includes("ps -eo")).length;

test("H8v3 LIVE NEG: setsid / double-fork descendants die with the unit (no language sandbox)", opt, async () => {
  const m = "nyxaesc" + process.pid;
  const code = `const cp=require("child_process");cp.spawn("/usr/bin/setsid",["/bin/sh","-c","exec -a ${m} sleep 300"],{detached:true,stdio:"ignore"}).unref();` +
    `cp.spawn("/bin/sh",["-c","(exec -a ${m} sleep 300 &) "],{detached:true,stdio:"ignore"}).unref();setTimeout(()=>{process.stdout.write("spawned");for(;;){}},300)`;
  const run = runJailed(BK, T, code, "", { nodePermission: false }); let seen = 0, settled = false; run.then(() => { settled = true; });
  while (!settled) { seen = Math.max(seen, alive(m)); await new Promise((s) => setTimeout(s, 50)); }   // m-4a4e8a1f: prove they existed
  const r = await run;
  assert.ok(seen >= 2, `both escaped descendants must have been observed alive before the kill (seen=${seen})`);
  assert.equal(r.error, "hard_deadline_preempted"); assert.match(r.out, /spawned/); assert.equal(r.kill?.confirmed, true, "kill confirmed by systemd");
  await new Promise((s) => setTimeout(s, 500)); assert.equal(alive(m), 0, "no escaped descendant survives");
});
test("H8v3 LIVE NEG: aggregate memory of several processes is bounded by memory.max (each one alone would fit)", opt, async () => {
  const kid = `const b=[];for(let i=0;i<6;i++){b.push(Buffer.alloc(32*1024*1024,1))}setInterval(()=>b.length,1000)`;   // 192 MB each
  const code = `const cp=require("child_process");for(let i=0;i<4;i++)cp.spawn(process.execPath,["-e",${JSON.stringify(kid)}],{stdio:"ignore"});` +
    `setTimeout(()=>{process.stdout.write("held");process.exit(0)},2500)`;
  const r = await runJailed(BK, { ...T, addressSpaceMb: 4096, hardMs: 6000 }, code, "", { nodePermission: false });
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
  assert.notEqual(r.error, "hard_deadline_preempted", "kernel limit, not the parent watchdog"); assert.ok(Date.now() - t0 < 5000);
  const ok = await governedFreehandIsolated({ problem: "p", memoryIds: [], proposeSrc: "(c,r)=>({candidate:r()})", evaluateSrc: "(c)=>c", budget: { maxSteps: 2 }, backend: BK });
  assert.equal(ok.ok, true, JSON.stringify(ok));
});
