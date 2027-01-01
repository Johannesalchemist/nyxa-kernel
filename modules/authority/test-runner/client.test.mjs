import test from "node:test"; import assert from "node:assert/strict";
import { createServer } from "node:net"; import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path";
// the client imports ./errors.js (runtime layout); provide a minimal stand-in next to a copy of the client
const d = mkdtempSync(join(tmpdir(), "trc-")); writeFileSync(join(d, "errors.js"), "export class ConnectorError extends Error { constructor(code, m, o) { super(code); this.code = code; this.outcome = o; } }");
writeFileSync(join(d, "client.js"), (await import("node:fs")).readFileSync(new URL("./testRunnerClient.js", import.meta.url)));
const { runViaTestRunner } = await import(join(d, "client.js"));
const serve = (reply) => new Promise((res) => { const p = join(d, `s${Math.random()}.sock`); const srv = createServer((c) => c.once("data", (b) => { srv.lastReq = String(b); c.end(typeof reply === "function" ? reply(String(b)) : reply); })); srv.listen(p, () => res({ srv, p })); });

test("sends only the target id and maps a successful result", async () => {
  const { srv, p } = await serve(JSON.stringify({ ok: true, targetId: "typecheck", exitCode: 0, timedOut: false, stdout: "ok", stderr: "", truncated: false, redactions: 0 }) + "\n");
  const r = await runViaTestRunner({ id: "typecheck", timeoutMs: 1000, executable: "/bin/sh" }, p);
  assert.deepEqual(JSON.parse(srv.lastReq), { targetId: "typecheck" }); assert.equal(r.exitCode, 0); srv.close();
});
test("fail-closed: runner error, protocol mismatch, missing socket", async () => {
  let { srv, p } = await serve('{"ok":false,"code":"test_integrity_mismatch"}\n');
  await assert.rejects(runViaTestRunner({ id: "t", timeoutMs: 1000 }, p), /test_integrity_mismatch/); srv.close();
  ({ srv, p } = await serve('{"ok":true,"targetId":"other","exitCode":0,"timedOut":false}\n'));
  await assert.rejects(runViaTestRunner({ id: "t", timeoutMs: 1000 }, p), /test_runner_protocol/); srv.close();
  await assert.rejects(runViaTestRunner({ id: "t", timeoutMs: 1000 }, join(d, "missing.sock")), /test_runner_unavailable/);
});
