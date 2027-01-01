import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs";
import { checkProposal, checkPatch, checkSend, checkTransition, canaryPatches, CONTRACTS } from "./writeContracts.mjs";
const EX = JSON.parse(fs.readFileSync(new URL("./ari-examples.json", import.meta.url), "utf8"));
const proposals = Object.entries(EX).filter(([, v]) => v.proposal && !v.expect);

test("WC-01 every example proposal passes the contract preflight", () => {
  for (const [k, v] of proposals) assert.deepEqual(checkProposal(v.proposal), [], k);
});
test("WC-02 Ari's failing patch (no diff --git header) is patch_scope_invalid", () => {
  const bad = "--- a/authority-v1/mandate-canary.txt\n+++ b/authority-v1/mandate-canary.txt\n@@ -1 +1 @@\n-a\n+b\n";
  assert.deepEqual(checkPatch("governed-dev:/authority-v1/mandate-canary.txt", bad), ["patch_scope_invalid"]);
});
test("WC-03 deletion, rename, mismatch, noncanonical, whitespace are refused", () => {
  const t = "governed-dev:/x/a.txt";
  assert.ok(checkPatch(t, "diff --git a/x/a.txt b/x/a.txt\ndeleted file mode 100644\n--- a/x/a.txt\n+++ b/x/a.txt\n").includes("patch_operation_denied"));
  assert.ok(checkPatch(t, canaryPatches("a", "b", "x/b.txt").forward).includes("patch_target_mismatch"));
  assert.deepEqual(checkPatch("governed-dev:/x/../a.txt", "x"), ["patch_noncanonical_target"]);
  assert.ok(checkPatch(t, canaryPatches("a", "b ", "x/a.txt").forward).includes("whitespace_error"));
});
test("WC-04 inverse patch restores baseline; forward/inverse differ (no replay collision)", () => {
  const { forward, inverse } = canaryPatches("A", "B");
  assert.notEqual(forward, inverse); assert.match(inverse, /\n-B\n\+A\n$/);
});
test("WC-05 mailbox send/transition contracts", () => {
  assert.deepEqual(checkSend({ to: "claude", task_id: "t", correlation_id: "c", kind: "notice", body: "x" }), []);
  assert.ok(checkSend({ to: "claude", task_id: "t", correlation_id: "c", kind: "reply", body: "x", from: "ari" }).includes("payload_unknown_keys"));
  assert.ok(checkTransition({ message_id: "m-" + "a".repeat(32), state: "COMPLETED", expected_head_sha256: "b".repeat(64) }).includes("result_required"));
  assert.ok(checkTransition({ message_id: "m-" + "a".repeat(32), state: "ACCEPTED" }).includes("expected_head_required"));
});
test("WC-06 capability class and actor binding documented per action", () => {
  for (const a of ["nyxa_apply_patch", "nyxa_agent_message_send", "nyxa_agent_message_transition"]) assert.equal(CONTRACTS.actions[a].capabilityClass, "I1");
  const p = structuredClone(EX["1_write"].proposal); p.requestedCapabilityClass = "I0";
  assert.ok(checkProposal(p).includes("capability_class_expected:I1"));
});
