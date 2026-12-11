import test from "node:test"; import assert from "node:assert/strict";
import { bindingLines, requested, snapshotGate, blockedText, resultConfirmsBinding, confirmationLine } from "./reviewBinding.mjs";
const C1 = "a".repeat(40), C2 = "b".repeat(40), F1 = "1".repeat(64), F2 = "2".repeat(64), man = (c, f) => ({ commit: c, files_sha256: f, tar_sha256: "3".repeat(64) });
const body = (extra = "") => `review_subject: mailbox-v2\n${bindingLines(C1, F1)}\ntest_vector: ${"4".repeat(64)}\n${extra}`;
test("gate: a snapshot at another commit or with another content hash is STALE and never MATCH", () => {
  assert.equal(snapshotGate(body(), man(C1, F1)).status, "MATCH");
  assert.equal(snapshotGate(body(), man(C2, F1)).status, "STALE"); assert.equal(snapshotGate(body(), man(C1, F2)).status, "STALE");
  const s = snapshotGate(body(), man(C2, F2)); assert.match(blockedText(s), /^BLOCKED_STALE_SNAPSHOT \(STALE\) requested_commit=a{40} found_commit=b{40}/);
});
test("gate: missing, malformed or partial manifest = UNKNOWN (fail closed); no commit in the order = NOT_BOUND", () => {
  for (const m of [null, undefined, {}, { commit: C1 }, { commit: "zz", files_sha256: F1 }]) assert.equal(snapshotGate(body(), m).status, "UNKNOWN");
  assert.equal(snapshotGate("hello", man(C1, F1)).status, "NOT_BOUND");
  assert.equal(snapshotGate(`commit: ${C1}\ncommit: ${C2}\n`, man(C1, F1)).status, "UNKNOWN", "duplicated commit line");
  assert.equal(snapshotGate(`commit: ${C1}\nsnapshot_files_sha256: nothex\n`, man(C1, F1)).status, "UNKNOWN");
});
test("commit-only order matches on commit (legacy), content-bound order also needs the files hash and gets a confirmation line", () => {
  const g1 = snapshotGate(`commit: ${C1}\n`, man(C1, F2)); assert.equal(g1.status, "MATCH"); assert.equal(g1.line, null);
  const g2 = snapshotGate(body(), man(C1, F1)); assert.equal(g2.line, confirmationLine(C1, F1));
});
test("verifier: a content-bound review counts only with exactly one literal confirmation line; stale marker or forged variants never count", () => {
  const ok = `findings...\n${confirmationLine(C1, F1)}\nopen_high[x]: 0 for commit ${C1}`;
  assert.deepEqual(resultConfirmsBinding(body(), ok), { ok: true, bound: true });
  assert.equal(resultConfirmsBinding(body(), "no line at all").why, "review_without_matching_snapshot_confirmation");
  assert.equal(resultConfirmsBinding(body(), `${confirmationLine(C2, F1)}`).why, "review_without_matching_snapshot_confirmation");
  assert.equal(resultConfirmsBinding(body(), `${confirmationLine(C1, F1)}\n${confirmationLine(C1, F1)}`).why, "review_without_matching_snapshot_confirmation", "duplicate (model + runner) refused");
  assert.equal(resultConfirmsBinding(body(), `${confirmationLine(C1, F1)} extra`).ok, false);
  assert.equal(resultConfirmsBinding(body(), `BLOCKED_STALE_SNAPSHOT\n${confirmationLine(C1, F1)}`).why, "review_on_stale_snapshot");
  assert.deepEqual(resultConfirmsBinding(`commit: ${C1}\n`, "anything"), { ok: true, bound: false }, "legacy order unchanged");
  assert.deepEqual(resultConfirmsBinding("no commit", "anything"), { ok: true, bound: false });
});
test("requested(): exact literal lines only", () => { assert.deepEqual(requested(body()), { commit: C1, files: F1 }); assert.equal(requested(`  commit: ${C1}`), null); });
