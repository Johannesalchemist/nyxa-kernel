// P0 item 5: independent production prober. Deterministic per-subject probes, own principal, PASS only on measured effect.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { createHash } from "node:crypto";
import { probeJob, probe, main } from "./effectProber.mjs";
import { PROBERS } from "../../governance/status-ledger/evidenceVerifiers.mjs";
const sha = (b) => createHash("sha256").update(b).digest("hex");
const C = "a".repeat(40), G = "55ab3b8c-96d1-42df-8090-17e63b2aaf03", B = "b".repeat(64);
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "pr-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
function world({ deployedBytes = "X", contract = () => [], vec = {} } = {}) {
  const root = mk(), vectors = mk(); fs.mkdirSync(path.join(root, "opt/nyxa-mailbox-worker"), { recursive: true });
  fs.writeFileSync(path.join(root, "opt/nyxa-mailbox-worker/a.mjs"), deployedBytes);
  const vb = Buffer.from(JSON.stringify({ schema: "nyxa-shared-test-vector-v1", subject: "H6", commit: C, deployed: [["opt/nyxa-mailbox-worker/a.mjs", sha("X")]], ...vec })), V = sha(vb);
  fs.writeFileSync(path.join(vectors, `${V}.json`), vb);
  const job = { subject: "H6", commit: C, receipt: G, bundle: B, vector: V };
  return { job, opts: { vectors, root, contracts: { H6: contract }, vectorOwner: process.getuid() } };
}
const body = (o = {}) => Object.entries({ probe_subject: "H6", commit: C, receipt: G, bundle: B, test_vector: "c".repeat(64), ...o }).map(([k, v]) => `${k}: ${v}`).join("\n");
test("prober PASS only when every deployed file is measured equal AND the live contract holds", () => {
  const w = world(); const r = probe(w.job, w.opts);
  assert.match(r, new RegExp(`^probe\\[H6\\]: PASS for commit ${C}$`, "m")); assert.match(r, /measured_manifest_sha256: [0-9a-f]{64}/); assert.match(r, new RegExp(`^receipt: ${G}$`, "m"));
});
test("NEG prober: differing/missing deployed bytes, broken contract, foreign vector, unknown subject -> FAIL with reason", () => {
  assert.match(probe(world({ deployedBytes: "Y" }).job, world({ deployedBytes: "Y" }).opts), /FAIL[\s\S]*differs from tested bytes/);
  const w2 = world(); fs.rmSync(path.join(w2.opts.root, "opt/nyxa-mailbox-worker/a.mjs")); assert.match(probe(w2.job, w2.opts), /FAIL[\s\S]*missing/);
  const w3 = world({ contract: () => ["nyxa-claude-proxy.service active=active"] }); assert.match(probe(w3.job, w3.opts), /FAIL[\s\S]*active=active/);
  const w4 = world({ vec: { commit: "f".repeat(40) } }); assert.match(probe(w4.job, w4.opts), /FAIL[\s\S]*not bound/);
  const w5 = world({ vec: { deployed: [] } }); assert.match(probe(w5.job, w5.opts), /FAIL[\s\S]*without deployed/);
  const w6 = world(); assert.match(probe({ ...w6.job, vector: "d".repeat(64) }, w6.opts), /FAIL[\s\S]*not in the root-owned store/);
  const w7 = world(); assert.match(probe({ ...w7.job, subject: "H9" }, w7.opts), /FAIL[\s\S]*no probe defined/);
  const w8 = world({ vec: { deployed: [["opt/../etc/shadow", sha("X")]] } }); assert.match(probe(w8.job, w8.opts), /FAIL[\s\S]*path refused/);
});
test("NEG prober: real H6 contract reads states; empty/unknown answers are failures, not success", async () => {
  const { CONTRACTS } = await import("./effectProber.mjs");
  const silent = () => ({ stdout: "", status: 0 }); assert.ok(CONTRACTS.H6(silent).length >= 8, "no output -> every unit unknown");
  const ok = (cmd, a) => ({ stdout: cmd === "systemctl" ? (a[0] === "is-active" ? "inactive" : "disabled") : "", status: 0 });
  assert.deepEqual(CONTRACTS.H6(ok), []);
  const enabled = (cmd, a) => ({ stdout: cmd === "systemctl" ? (a[0] === "is-active" ? "inactive" : (a[1] === "nyxa-claude-worker.timer" ? "enabled" : "disabled")) : "", status: 0 });
  assert.deepEqual(CONTRACTS.H6(enabled), ["nyxa-claude-worker.timer enabled=enabled"]);
  const badVerify = (cmd, a) => (cmd === "systemd-analyze" ? { stdout: "", status: 1 } : ok(cmd, a)); assert.deepEqual(CONTRACTS.H6(badVerify), ["systemd-analyze verify exit=1"]);
});
test("NEG probe request parsing: each binding line exactly once", () => {
  assert.ok(probeJob(body()));
  for (const o of [{ receipt: "x" }, { bundle: "b" }, { test_vector: "c" }, { commit: "zz" }, { probe_subject: "H(6" }]) assert.equal(probeJob(body(o)), null, JSON.stringify(o));
  assert.equal(probeJob(body() + `\nreceipt: ${G}`), null, "duplicate line");
});
test("prober identity: own principal/channel, never the implementer or the reviewer; runner writes nonce-bound results", () => {
  for (const [s, p] of Object.entries(PROBERS)) { assert.ok(!["claude", "codex", "ari"].includes(p.principal), s); assert.ok(!/claude|codex/.test(p.channel), s); }
  const w = world(), jobs = mk(), results = mk(), id = "m-" + "1".repeat(32);
  fs.writeFileSync(path.join(jobs, `${id}.json`), JSON.stringify({ message_id: id, nonce: "n1", body: body({ test_vector: w.job.vector }) }));
  main({ jobs, results, opts: w.opts }); const r = JSON.parse(fs.readFileSync(path.join(results, `${id}.json`), "utf8"));
  assert.equal(r.nonce, "n1"); assert.match(r.result, /PASS/); assert.equal(r.result_sha256, sha(r.result));
});
