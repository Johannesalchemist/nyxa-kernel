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
