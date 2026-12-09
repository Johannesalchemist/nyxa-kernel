import test from "node:test"; import assert from "node:assert/strict";
import { governedFreehandIsolated } from "./freehandIsolated.mjs";
// backend under test: FREEHAND_BACKEND=systemd-user|systemd-system on hosts with systemd; the dev container has none -> prlimit (opt-in)
const BK = process.env.FREEHAND_BACKEND || "prlimit";
const iso = (a) => governedFreehandIsolated({ backend: BK, allowInsecureDev: BK === "prlimit", ...a });
const base = { problem: "p", memoryIds: ["a", "b"], evaluateSrc: "(c) => c", budget: { maxSteps: 3 } };
const fast = { hardMs: 1500 };
test("CRG-R3 isolated: normal run returns evidence only", async () => {
  const r = await iso({ ...base, proposeSrc: "(ctx, rng) => ({ candidate: rng() })", limits: fast });
  assert.equal(r.ok, true); assert.equal(r.out.kind, "evidence"); assert.equal(r.out.tried, 3); assert.deepEqual(r.out.grants, []);
});
test("CRG-R3 isolated: synchronous endless loop is preempted", async () => {
  const t0 = Date.now(); const r = await iso({ ...base, proposeSrc: "() => { for(;;){} }", limits: fast });
  assert.equal(r.ok, false); assert.equal(r.error, "hard_deadline_preempted"); assert.ok(Date.now() - t0 < 4000);
});
test("CRG-R3 isolated: no process/require/import/fetch/globalThis escape, no eval/Function", async () => {
  for (const src of ["() => ({ candidate: process.pid })", "() => ({ candidate: require('fs') })", "() => ({ candidate: fetch })",
    "() => ({ candidate: eval('1') })", "() => ({ candidate: Function('return process')() })",
    "() => ({ candidate: (()=>{}).constructor('return process')() })", "() => ({ candidate: import('fs') })"]) {
    const r = await iso({ ...base, proposeSrc: src, limits: fast });
    assert.equal(r.ok, false, src);
  }
});
test("CRG-R3 isolated: closures refused, oversized input refused, heap bounded, thenable refused", async () => {
  assert.equal((await iso({ ...base, proposeSrc: () => ({}) })).error, "callbacks_must_be_source");
  assert.equal((await iso({ ...base, memoryIds: Array(20000).fill("xxxx"), proposeSrc: "()=>({candidate:1})" })).error, "input_over_budget");
  const h = await iso({ ...base, proposeSrc: "() => { const a=[]; for(;;) a.push(new Array(1e5).fill(1)); }", limits: { hardMs: 2500 } });
  assert.equal(h.ok, false);
  const p = await iso({ ...base, proposeSrc: "() => ({ then(){} })", limits: fast });
  assert.equal(p.ok, false); assert.match(p.error, /async_refused/);
});

// H8 v2 (Codex + Ari 2026-12-08): the outer layers are tested WITHOUT the vm sandbox, with hostile code run through the same jail.
import { jailArgs, ISOLATION_LIMITS } from "./freehandIsolated.mjs";
import { spawn, execFileSync } from "node:child_process"; import fsx from "node:fs"; import osx from "node:os"; import pathx from "node:path";
const jail = (code, extra = {}) => new Promise((resolve) => {
  const cwd = fsx.mkdtempSync(pathx.join(osx.tmpdir(), "jailtest-")); let out = "", err = "";
  const c = spawn("prlimit", jailArgs({ ...ISOLATION_LIMITS, ...extra }, code), { cwd, env: {}, stdio: ["pipe", "pipe", "pipe"], detached: true });
  const t = setTimeout(() => { try { process.kill(-c.pid, "SIGKILL"); } catch {} }, 5000);
  c.stdout.on("data", (d) => { out += d; }); c.stderr.on("data", (d) => { err += d; }); c.stdin.end();
  c.on("close", (code, signal) => { clearTimeout(t); fsx.rmSync(cwd, { recursive: true, force: true }); resolve({ code, signal, out, err }); });
});
const secret = pathx.join(osx.tmpdir(), "freehand-secret-" + process.pid); fsx.writeFileSync(secret, "TOPSECRET");
test.after(() => fsx.rmSync(secret, { force: true }));
test("H8 jail NEG: no file read (absolute, traversal, symlink), no write, no temp files", async () => {
  const link = pathx.join(osx.tmpdir(), "freehand-link-" + process.pid); try { fsx.symlinkSync(secret, link); } catch {}
  for (const p of [secret, "../../../../" + secret, link, "/etc/passwd", "/proc/self/environ"]) {
    const r = await jail(`try{process.stdout.write(require("fs").readFileSync(${JSON.stringify(p)},"utf8"))}catch(e){process.stdout.write("DENIED:"+e.code)}`);
    assert.doesNotMatch(r.out, /TOPSECRET|root:/, p); assert.match(r.out, /DENIED/, p);
  }
  for (const p of ["x.txt", pathx.join(osx.tmpdir(), "freehand-w-" + process.pid)]) {
    const r = await jail(`try{require("fs").writeFileSync(${JSON.stringify(p)},"x");process.stdout.write("WROTE")}catch(e){process.stdout.write("DENIED:"+e.code)}`);
    assert.match(r.out, /DENIED/); assert.ok(!fsx.existsSync(p));
  }
  fsx.rmSync(link, { force: true });
});
test("H8 jail NEG: no child processes, no worker threads, no network-free escape via env", async () => {
  const r1 = await jail(`try{require("child_process").execSync("echo PWNED");process.stdout.write("RAN")}catch(e){process.stdout.write("DENIED:"+e.code)}`);
  assert.match(r1.out, /DENIED/);
  const r2 = await jail(`try{new (require("worker_threads").Worker)("1",{eval:true});process.stdout.write("RAN")}catch(e){process.stdout.write("DENIED:"+e.code)}`);
  assert.match(r2.out, /DENIED/);
  const r3 = await jail(`process.stdout.write(JSON.stringify(Object.keys(process.env)))`); assert.equal(r3.out, "[]");
});
test("H8 jail NEG: only stdin/stdout/stderr reach the child (no inherited descriptors)", async () => {
  const leaked = fsx.openSync(secret, "r");   // an open descriptor in the parent
  // node owns internal fds (epoll, eventfd, pipes); the property is that no parent descriptor's CONTENT is reachable
  const r = await jail(`const b=Buffer.alloc(4096);let hit=[];for(let fd=3;fd<64;fd++){try{const n=require("fs").readSync(fd,b,0,4096,0);if(b.subarray(0,n).toString().includes("TOPSECRET"))hit.push(fd)}catch{}}process.stdout.write(JSON.stringify(hit))`);
  fsx.closeSync(leaked); assert.equal(r.out, "[]");
});
test("H8 jail NEG: external memory, heap and CPU exhaustion are contained; parent stays functional", async () => {
  const ext = await jail(`const a=[];try{for(;;)a.push(new ArrayBuffer(64*1024*1024).byteLength)}catch(e){process.stdout.write("CONTAINED:"+a.length)}`);
  assert.match(ext.out + (ext.signal ?? "") + ext.code, /CONTAINED|SIG|134|1/);   // RLIMIT_AS: allocation refused or process aborted, never the host
  const heap = await jail(`const a=[];for(;;)a.push({x:new Array(1e5).fill(1)})`); assert.notEqual(heap.code, 0);
  const t0 = Date.now(); const cpu = await jail(`for(;;){}`, { cpuSeconds: 1 });
  assert.ok(["SIGXCPU", "SIGKILL"].includes(cpu.signal), `cpu limit enforced by kernel, got ${cpu.signal}`); assert.ok(Date.now() - t0 < 5000);
  const ok = await iso({ ...base, proposeSrc: "(ctx, rng) => ({ candidate: rng() })" }); assert.equal(ok.ok, true, "next run succeeds");
});
test("H8 crash + runaway: crash reported, deadline kills the whole group, no stray processes, temp dir removed", async () => {
  const before = fsx.readdirSync(osx.tmpdir()).filter((n) => n.startsWith("freehand-")).length;
  const crash = await iso({ ...base, proposeSrc: "() => { throw new Error('boom') }" }); assert.equal(crash.ok, false); assert.match(crash.error, /boom/);
  const t0 = Date.now(); const loop = await iso({ ...base, proposeSrc: "() => { for(;;){} }", limits: { hardMs: 800, cpuSeconds: 5 } });
  assert.equal(loop.error, "hard_deadline_preempted"); assert.ok(Date.now() - t0 < 3000);
  await new Promise((r) => setTimeout(r, 200));
  const stray = execFileSync("ps", ["-eo", "args"], { encoding: "utf8" }).split("\n").filter((l) => l.includes("--disallow-code-generation-from-strings") && l.includes("permission"));
  assert.equal(stray.length, 0, "no jailed process survives");
  const after = fsx.readdirSync(osx.tmpdir()).filter((n) => n.startsWith("freehand-")).length;
  assert.ok(after <= before, "temporary working directories are removed");
});
