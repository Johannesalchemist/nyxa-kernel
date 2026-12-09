// ADR-0006 / m-4a4e8a1f HIGH: claims in the ledger never release anything; the gate re-verifies at the source.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync } from "node:child_process";
import { transition } from "./statusLedger.mjs";
import { releaseGate, openHighOf, appendVerified, loadLedger } from "./evidenceVerifiers.mjs";
const C = "8990a252829c5b4116ba5721a8830eb54742404d", M = "m-" + "a".repeat(32), H = "b".repeat(64);
const impl = { actor: "claude", channel: "c-claude" }, rev = { actor: "codex", channel: "c-codex" };
const chainTo = (ev = { review_message: M, snapshot_commit: C, open_high: 0 }) => transition(
  transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }),
  { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: ev });
const msg = (body, from = "codex") => ({ fetchMessage: async (id) => ({ message_id: id, from, body }), fetchReceipt: async () => { throw new Error("x"); } });
test("POS: a real codex review on the exact commit with 0 HIGH passes the gate", async () => {
  const r = await releaseGate(chainTo(), { subject: "H8", commit: C }, msg(`snapshot ${C}\nH8: VERIFIED\nopen_high: 0`)); assert.equal(r.ok, true, JSON.stringify(r));
});
test("NEG: claimed evidence is not enough — wrong sender, other commit, HIGH in the body, stale snapshot, unreachable source", async () => {
  const g = (f) => releaseGate(chainTo(), { subject: "H8", commit: C }, f);
  assert.equal((await g(msg(`${C} open_high: 0`, "claude"))).why, "review_not_from_independent_reviewer");
  assert.equal((await g(msg("other commit open_high: 0"))).why, "review_not_bound_to_commit");
  assert.equal((await g(msg(`${C}\n- HIGH H6: shared uid`))).why, "review_open_high:1");
  assert.equal((await g(msg(`${C} BLOCKED_STALE_SNAPSHOT`))).why, "review_on_stale_snapshot");
  assert.equal((await g({ fetchMessage: async () => { throw new Error("down"); } })).why, "review_unreachable");
  assert.equal((await releaseGate(chainTo(), { subject: "H8", commit: C, need: "PRODUCTION_VALIDATED" }, msg(`${C} open_high: 0`))).why, "state:INDEPENDENTLY_VERIFIED");
  assert.equal(openHighOf("1. [HIGH] a\n2. MEDIUM b\n* HIGH c"), 2);
});
test("NEG: production validation needs a VERIFIED receipt bound to the grant and the verify hash; arbitrary IDs fail", async () => {
  const ch = transition(chainTo(), { subject: "H8", commit: C, to: "PRODUCTION_VALIDATED", actor: "owner", channel: "human-gate", evidence: { grant_id: "g1", receipt_id: "r1", verify_stdout_sha256: H } });
  const f = (rc) => ({ fetchMessage: msg(`${C} open_high: 0`).fetchMessage, fetchReceipt: async (id) => rc && { receipt_id: id, ...rc } });
  const need = { subject: "H8", commit: C, need: "PRODUCTION_VALIDATED" };
  assert.equal((await releaseGate(ch, need, f({ status: "VERIFIED", grant_id: "g1", verify_stdout_sha256: H }))).ok, true);
  assert.equal((await releaseGate(ch, need, f(null))).why, "receipt_not_found");
  assert.equal((await releaseGate(ch, need, f({ status: "VERIFIED", grant_id: "other", verify_stdout_sha256: H }))).why, "receipt_grant_mismatch");
  assert.equal((await releaseGate(ch, need, f({ status: "APPLIED", grant_id: "g1", verify_stdout_sha256: H }))).why, "receipt_status:APPLIED");
});
test("persisted ledger: append re-verifies at the source, load detects tampering; the CLI gate blocks on a claim", async () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "led-")), f = path.join(d, "l.jsonl");
  await appendVerified(f, { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }, {});
  await assert.rejects(appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 } }, msg(`${C}\nHIGH x`)), /review_open_high/);
  await appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 } }, msg(`${C} open_high: 0`));
  assert.equal(loadLedger(f).length, 2);
  const ev = path.join(d, "ev"); fs.mkdirSync(ev); const gate = path.join(path.dirname(new URL(import.meta.url).pathname), "releaseGate.mjs");
  const run = () => { try { execFileSync(process.execPath, [gate, f, "H8", C, ev], { encoding: "utf8" }); return 0; } catch (e) { return e.status; } };
  assert.equal(run(), 1, "no fetched evidence -> BLOCK");
  fs.writeFileSync(path.join(ev, `${M}.json`), JSON.stringify({ message_id: M, from: "codex", body: `${C} open_high: 0` })); assert.equal(run(), 0);
  const lines = fs.readFileSync(f, "utf8").split("\n"); lines[0] = lines[0].replace('"tests_passed":1', '"tests_passed":9'); fs.writeFileSync(f, lines.join("\n"));
  assert.throws(() => loadLedger(f), /chain_tampered/); assert.equal(run(), 1);
  fs.rmSync(d, { recursive: true, force: true });
});
