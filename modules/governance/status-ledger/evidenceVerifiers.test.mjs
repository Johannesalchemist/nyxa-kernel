// ADR-0006 / m-4a4e8a1f + m-c7119c0d HIGH: claims never release anything; the gate re-reads the systems of record in their REAL
// format (mailbox via loadMessage, admin receipt files) and replays the ledger through the state machine.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { createHash } from "node:crypto";
import { transition } from "./statusLedger.mjs";
import { releaseGate, openHighOf, appendVerified, loadLedger, diskSources, replay, verifyReceipt } from "./evidenceVerifiers.mjs";
import { sendMessage, loadMessage, transition as mbx } from "../../integration/agent-mailbox/agentMailboxV1.mjs";
const C = "8990a252829c5b4116ba5721a8830eb54742404d", H = "b".repeat(64);
const MAP = { "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
const ctx = (channel, actor) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-09T12:00:00Z", proposal: { actor, n: Math.random() } });
const claude = () => ctx("data-claude-epoch-20261106", "claude"), codex = () => ctx("data-codex-worker", "codex-worker");
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "gate-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
/** a real mailbox review: claude -> codex request, codex ACCEPTED/RUNNING/COMPLETED with `result` */
async function review(dir, result, { to = "codex", complete = true } = {}) {
  const s = await sendMessage(dir, { to, task_id: "t", correlation_id: "c" + Math.random().toString(36).slice(2), kind: "request", body: "review " + C }, claude());
  if (to !== "codex") return s.id;
  for (const [state, extra] of [["ACCEPTED", {}], ["RUNNING", {}], ...(complete ? [["COMPLETED", { result }]] : [])])
    await mbx(dir, { message_id: s.id, state, expected_head_sha256: (await loadMessage(dir, s.id)).head_sha256, ...extra }, codex());
  return s.id;
}
const impl = { actor: "claude", channel: "data-claude-epoch-20261106" }, rev = { actor: "codex", channel: "data-codex-worker" };
const chainTo = (M, ev = {}) => transition(
  transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }),
  { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0, ...ev } });
test("POS: a real COMPLETED codex review naming the commit with explicit open_high: 0 passes the gate", async () => {
  const d = mk(); const M = await review(d, `Static re-review of ${C}.\nopen_high: 0 for commit ${C}.`);
  const r = await releaseGate(chainTo(M), { subject: "H8", commit: C }, diskSources({ mailbox: d })); assert.equal(r.ok, true, JSON.stringify(r));
});
test("NEG: mention of the commit is not a verdict; not completed, open HIGH, stale, wrong recipient, unreachable all block", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M, ev) => (await releaseGate(chainTo(M, ev), { subject: "H8", commit: C }, src)).why;
  assert.equal(await g(await review(d, `looked at ${C}, all fine`)), "review_without_explicit_open_high");
  assert.equal(await g(await review(d, `${C}\nopen_high: 3`)), "review_open_high:3");
  assert.equal(await g(await review(d, `${C} BLOCKED_STALE_SNAPSHOT open_high: 0`)), "review_on_stale_snapshot");
  assert.equal(await g(await review(d, "", { complete: false })), "review_state:RUNNING");
  assert.equal(await g(await review(d, "other commit open_high: 0")), "review_not_bound_to_commit");
  assert.equal(await g("m-" + "0".repeat(32)), "review_unreachable");
  assert.equal(openHighOf("open_high: 0 ... open_high: 2"), null, "ambiguous verdict is no verdict");
});
test("NEG: a self-consistent chain that skips IMPLEMENTED_TESTED (re-hashed by hand) fails replay; actor must be the reviewer", async () => {
  const d = mk(); const M = await review(d, `${C} open_high: 0`);
  const sha = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");
  const rest = { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 }, at: "x", prev_sha256: null };
  const forged = [{ ...rest, event_sha256: sha(rest) }];
  assert.equal((await releaseGate(forged, { subject: "H8", commit: C }, diskSources({ mailbox: d }))).why, "requires:IMPLEMENTED_TESTED");
  assert.throws(() => replay(forged));
});
test("NEG: production validation reads the real receipt: grant-bound, --verify rc 0, stdout hash; arbitrary ids fail", async () => {
  const G = "55ab3b8c-96d1-42df-8090-17e63b2aaf03";
  const rc = (o = {}) => ({ schema: "nyxa-admin-receipt-v1", grant_id: G, result: { ok: true, steps: [{ mode: "--apply", rc: 0, stdout_sha256: "a" }, { mode: "--verify", rc: 0, stdout_sha256: H }] }, ...o });
  const f = (r) => ({ fetchReceipt: async () => r });
  const ev = { grant_id: G, receipt_id: G, verify_stdout_sha256: H };
  assert.equal((await verifyReceipt(ev, f(rc()))).ok, true);
  assert.equal((await verifyReceipt({ ...ev, grant_id: "x" }, f(rc()))).why, "receipt_grant_mismatch");
  assert.equal((await verifyReceipt(ev, f(rc({ result: { ok: true, steps: [{ mode: "--verify", rc: 1, stdout_sha256: H }] } })))).why, "receipt_verify_failed");
  assert.equal((await verifyReceipt({ ...ev, verify_stdout_sha256: "c".repeat(64) }, f(rc()))).why, "receipt_verify_hash_mismatch");
  assert.equal((await verifyReceipt(ev, diskSources({ receipts: mk() }))).why, "receipt_not_found");
});
test("persisted ledger: locked append re-verifies at the source; concurrent appends never fork the chain; tampering detected", async () => {
  const d = mk(), f = path.join(d, "l.jsonl"), src = diskSources({ mailbox: d });
  const M = await review(d, `${C} open_high: 0`), Mbad = await review(d, `${C}\nopen_high: 1`);
  await appendVerified(f, { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }, src);
  await assert.rejects(appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: Mbad, snapshot_commit: C, open_high: 0 } }, src), /review_open_high/);
  const subj = Array.from({ length: 6 }, (_, i) => appendVerified(f, { subject: `S${i}`, commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }, src));
  await Promise.all(subj); assert.equal(loadLedger(f).length, 7, "all concurrent appends landed on one linear chain");
  await appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 } }, src);
  assert.equal((await releaseGate(loadLedger(f), { subject: "H8", commit: C }, src)).ok, true);
  const lines = fs.readFileSync(f, "utf8").split("\n"); lines[0] = lines[0].replace('"tests_passed":1', '"tests_passed":9'); fs.writeFileSync(f, lines.join("\n"));
  assert.throws(() => loadLedger(f), /chain_tampered/);
});
test("CLI gate takes no evidence argument; its sources are fixed system paths", () => {
  const src = fs.readFileSync(new URL("./releaseGate.mjs", import.meta.url), "utf8");
  assert.match(src, /const \[subject, commit, need = "INDEPENDENTLY_VERIFIED"\] = process\.argv\.slice\(2\)/); assert.match(src, /diskSources\(\)/); assert.doesNotMatch(src, /readFileSync/);
});
