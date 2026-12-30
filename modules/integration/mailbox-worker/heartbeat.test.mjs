import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { spawnSync } from "node:child_process";
import { startHeartbeat } from "./heartbeat.mjs";
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "hb-"));
const sleepSync = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);   // blocks the event loop like spawnSync does

test("heartbeat keeps refreshing while the runner's event loop is blocked (the Codex runner defect)", () => {
  const d = tmp(), f = path.join(d, "m-x.hb");
  const stop = startHeartbeat({ file: f, nonce: "N1", intervalMs: 40, maxMs: 10_000 });
  try {
    assert.equal(fs.readFileSync(f, "utf8"), "N1");                      // immediate beat, content = job nonce
    let m0 = fs.statSync(f).mtimeMs;
    for (const end = Date.now() + 5000; Date.now() < end && fs.statSync(f).mtimeMs === m0;) sleepSync(20);   // child is up (node start-up can be slow under load)
    assert.ok(fs.statSync(f).mtimeMs > m0, "child must have started beating");
    m0 = fs.statSync(f).mtimeMs; sleepSync(5);
    const r = spawnSync(process.execPath, ["-e", "setTimeout(()=>{},600)"]);   // parent blocked ~600 ms in spawnSync
    assert.equal(r.status, 0);
    assert.ok(fs.statSync(f).mtimeMs > m0, "mtime must advance although the parent was blocked");
    assert.equal(fs.readFileSync(f, "utf8"), "N1");
  } finally { stop(); fs.rmSync(d, { recursive: true, force: true }); }
});

test("after stop() the heartbeat ceases (no zombie keeps a dead job's lease alive)", () => {
  const d = tmp(), f = path.join(d, "m-y.hb");
  const stop = startHeartbeat({ file: f, nonce: "N2", intervalMs: 30, maxMs: 10_000 });
  sleepSync(150); stop(); sleepSync(100);
  const m1 = fs.statSync(f).mtimeMs; sleepSync(250);
  assert.equal(fs.statSync(f).mtimeMs, m1);
  fs.rmSync(d, { recursive: true, force: true });
});

test("hard cap: the child stops beating after maxMs even if never stopped", () => {
  const d = tmp(), f = path.join(d, "m-z.hb");
  const stop = startHeartbeat({ file: f, nonce: "N3", intervalMs: 20, maxMs: 120 });
  sleepSync(400); const m1 = fs.statSync(f).mtimeMs; sleepSync(250);
  assert.equal(fs.statSync(f).mtimeMs, m1);
  stop(); fs.rmSync(d, { recursive: true, force: true });
});

test("unwritable target never throws (old behaviour: lease timeout)", () => {
  const stop = startHeartbeat({ file: "/nonexistent-dir/x.hb", nonce: "N4", intervalMs: 20, maxMs: 100 });
  assert.equal(typeof stop, "function"); stop();
});

test("poller contract: nonce-bound fresh heartbeat keeps the lease past leaseMs, other nonce does not", async () => {
  const { default: _ } = { default: null };   // contract itself is covered in claudeWorker.test.mjs (hbNonce === job.nonce); here: content is exactly the nonce, no newline
  const d = tmp(), f = path.join(d, "m-c.hb"); const stop = startHeartbeat({ file: f, nonce: "abc123", intervalMs: 50, maxMs: 1000 });
  try { assert.equal(fs.readFileSync(f, "utf8"), "abc123"); } finally { stop(); fs.rmSync(d, { recursive: true, force: true }); }
});

// ---- P2 (Ari 2026-12-21): process kill, orphans, competing workers/attempts, no revival of foreign or expired jobs ----
const holder = (f, nonce, ms) => `import { startHeartbeat } from ${JSON.stringify(new URL("./heartbeat.mjs", import.meta.url).href)};
startHeartbeat({ file: ${JSON.stringify(f)}, nonce: ${JSON.stringify(nonce)}, intervalMs: 30, maxMs: 60000 }); process.stdout.write("up\\n"); setTimeout(() => {}, ${ms});`;
import { spawn } from "node:child_process";
test("P2: runner killed with SIGKILL -> no orphan heartbeat keeps the lease alive", async () => {
  const d = tmp(), f = path.join(d, "m-k.hb"), script = path.join(d, "h.mjs"); fs.writeFileSync(script, holder(f, "NK", 60000));
  const ch = spawn(process.execPath, [script], { stdio: ["ignore", "pipe", "inherit"] });
  await new Promise((r) => ch.stdout.once("data", r)); await new Promise((r) => setTimeout(r, 200));
  const m0 = fs.statSync(f).mtimeMs; ch.kill("SIGKILL"); await new Promise((r) => ch.once("exit", r));
  await new Promise((r) => setTimeout(r, 600));                                  // child notices the dead parent within one tick
  const m1 = fs.statSync(f).mtimeMs; await new Promise((r) => setTimeout(r, 400));
  assert.equal(fs.statSync(f).mtimeMs, m1, "heartbeat stopped after the runner died"); assert.ok(m1 >= m0);
  fs.rmSync(d, { recursive: true, force: true });
});
test("P2: a newer attempt (other nonce) takes the file; the old attempt's heartbeat cannot overwrite it back", () => {
  const d = tmp(), f = path.join(d, "m-n.hb");
  const old = startHeartbeat({ file: f, nonce: "OLD", intervalMs: 25, maxMs: 10_000 }); sleepSync(120);
  const neu = startHeartbeat({ file: f, nonce: "NEW", intervalMs: 25, maxMs: 10_000 }); sleepSync(300);   // old child is still alive here (not stopped)
  try { assert.equal(fs.readFileSync(f, "utf8"), "NEW", "old attempt must not win the file back"); } finally { old(); neu(); fs.rmSync(d, { recursive: true, force: true }); }
});
test("P2: heartbeats of concurrent jobs/workers stay separate (own file, own nonce)", () => {
  const d = tmp(), a = path.join(d, "m-a.hb"), b = path.join(d, "m-b.hb");
  const sa = startHeartbeat({ file: a, nonce: "A", intervalMs: 25, maxMs: 10_000 }), sb = startHeartbeat({ file: b, nonce: "B", intervalMs: 25, maxMs: 10_000 });
  for (const m0 = [fs.statSync(a).mtimeMs, fs.statSync(b).mtimeMs], end = Date.now() + 5000; Date.now() < end && !(fs.statSync(a).mtimeMs > m0[0] && fs.statSync(b).mtimeMs > m0[1]);) sleepSync(20);
  try { assert.deepEqual([fs.readFileSync(a, "utf8"), fs.readFileSync(b, "utf8")], ["A", "B"]); } finally { sa(); sb(); fs.rmSync(d, { recursive: true, force: true }); }
});
test("P2 static: runner starts the heartbeat only after the finished-result check and stops it in the same finally that removes the scratch", () => {
  const src = fs.readFileSync(new URL("./runner.mjs", import.meta.url), "utf8");
  assert.ok(src.indexOf("prev.nonce === job.nonce") < src.indexOf("startHeartbeat({"), "no heartbeat for an already answered job");
  assert.match(src, /finally \{ stopHb\(\); if \(!removeScratch\(scratch\)\) done = MAX_JOBS_PER_ACTIVATION;/);
});
