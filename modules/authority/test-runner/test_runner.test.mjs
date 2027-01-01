import test from "node:test"; import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path"; import { createHash } from "node:crypto";
import { handle } from "./test_runner.mjs";

const dir = mkdtempSync(join(tmpdir(), "tr-")); const src = join(dir, "t.cjs"); writeFileSync(src, "ok");
const sha = createHash("sha256").update("ok").digest("hex");
const target = { id: "smoke", executable: "/usr/bin/node", args: ["t.cjs"], cwd: dir, timeoutMs: 1000, integrityFiles: [{ path: src, sha256: sha }], network: false, memoryLimitKb: 1024, nprocLimit: 8, scratchSizeKb: 64 };
const cfg = (o = {}) => { const p = join(dir, `c${Math.random()}.json`); writeFileSync(p, JSON.stringify({ enabled: true, devEnabled: true, limits: { maxOutputChars: 100 }, testTargets: [target, { id: "nocaps", executable: "/usr/bin/node", args: [], cwd: dir, timeoutMs: 1, integrityFiles: [] }], ...o })); return p; };
let calls = [];
const fake = async (o) => { calls.push(o); return { exitCode: 0, stdout: "x", stderr: "", timedOut: false, truncated: false, redactions: 0 }; };
const ctx = (o) => ({ configPath: cfg(o), runSandboxedProcess: fake, scratchRoot: dir });

test("runs only the configured target with config-defined executable/args/cwd", async () => {
  calls = []; const r = await handle(JSON.stringify({ targetId: "smoke" }), ctx());
  assert.equal(r.ok, true); assert.equal(calls.length, 1); assert.deepEqual([calls[0].executable, calls[0].args, calls[0].cwd], [target.executable, target.args, target.cwd]);
  assert.equal(calls[0].sandbox.network, false); assert.equal(calls[0].maxOutputChars, 100);
});
test("rejects anything but {targetId}: no caller-supplied executable, args, cwd or env", async () => {
  calls = [];
  for (const bad of [{ targetId: "smoke", executable: "/bin/sh" }, { targetId: "smoke", args: ["-c", "id"] }, { targetId: "../x" }, { cmd: "id" }, [], "x"])
    assert.equal((await handle(JSON.stringify(bad), ctx())).code, "request_invalid");
  assert.equal((await handle("not json", ctx())).code, "request_invalid"); assert.equal(calls.length, 0);
});
test("unknown target, disabled dev mode, integrity drift and missing capabilities are refused before execution", async () => {
  calls = [];
  assert.equal((await handle('{"targetId":"other"}', ctx())).code, "test_target_not_allowed");
  assert.equal((await handle('{"targetId":"smoke"}', ctx({ devEnabled: false }))).code, "dev_mode_disabled");
  assert.equal((await handle('{"targetId":"nocaps"}', ctx())).code, "test_target_capabilities_invalid");
  writeFileSync(src, "changed"); assert.equal((await handle('{"targetId":"smoke"}', ctx())).code, "test_integrity_mismatch"); writeFileSync(src, "ok");
  assert.equal(calls.length, 0);
});
test("sandbox errors are reported, never turned into success", async () => {
  const r = await handle('{"targetId":"smoke"}', { ...ctx(), runSandboxedProcess: async () => { throw Object.assign(Error("x"), { code: "sandbox_setup_failed", publicMessage: "ns" }); } });
  assert.deepEqual([r.ok, r.code], [false, "sandbox_setup_failed"]);
});
