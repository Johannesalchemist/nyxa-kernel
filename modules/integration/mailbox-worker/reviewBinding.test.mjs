import test from "node:test"; import assert from "node:assert/strict";
import crypto from "node:crypto"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { bindingLines, requested, snapshotGate, blockedText, resultConfirmsBinding, confirmationLine, bindingRecord, bindingBytes, finalizeResult, validBinding, stripModelConfirmations, fileBindingFetcher, BINDING_SCHEMA } from "./reviewBinding.mjs";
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
const ID = "m-" + "e".repeat(32), fb = (rec) => async () => rec;
const attested = (text, o = {}) => bindingRecord({ messageId: ID, gate: { found: { commit: C1, files: F1 } }, resultText: text, ...o });
test("verifier: a content-bound review counts only with the runner's attestation record AND the single last confirmation line; a model-written line alone never counts", async () => {
  const ok = `findings...\nopen_high[x]: 0 for commit ${C1}\n${confirmationLine(C1, F1)}`, V = (t, rec) => resultConfirmsBinding(body(), t, { fetchBinding: fb(rec), messageId: ID });
  assert.deepEqual(await V(ok, attested(ok)), { ok: true, bound: true, attested: true });
  assert.equal((await V(ok, null)).why, "review_binding_not_attested", "text line without a record = a model could have written it");
  assert.equal((await resultConfirmsBinding(body(), ok, { messageId: ID })).why, "review_binding_not_attested", "no record source at all");
  assert.equal((await V(ok, attested(ok + " "))).why, "review_binding_record_not_for_this_result", "record for other text (e.g. worker truncation / tampering)");
  assert.equal((await V(ok, attested(ok, { messageId: "m-" + "f".repeat(32) }))).why, "review_binding_record_differs_from_order");
  assert.equal((await V(ok, { ...attested(ok), files_sha256: F2 })).why, "review_binding_record_differs_from_order");
  assert.equal((await V(ok, { ...attested(ok), schema: "x" })).why, "review_binding_not_attested");
  const notLast = `${confirmationLine(C1, F1)}\nopen_high[x]: 0 for commit ${C1}`; assert.equal((await V(notLast, attested(notLast))).why, "review_without_matching_snapshot_confirmation", "must be the last line");
  const dup = `${confirmationLine(C1, F1)}\nx\n${confirmationLine(C1, F1)}`; assert.equal((await V(dup, attested(dup))).why, "review_without_matching_snapshot_confirmation", "model + runner line");
  assert.equal((await V("no line", attested("no line"))).why, "review_without_matching_snapshot_confirmation");
  const lower = `x\n  SNAPSHOT_CHECK: MATCH commit=${C1} files_sha256=${F1}\n${confirmationLine(C1, F1)}`; assert.equal((await V(lower, attested(lower))).ok, false, "variants of the line count as extra lines");
  assert.equal((await V(`BLOCKED_STALE_SNAPSHOT\n${confirmationLine(C1, F1)}`, null)).why, "review_on_stale_snapshot");
  assert.deepEqual(await resultConfirmsBinding(`commit: ${C1}\n`, "anything"), { ok: true, bound: false }, "legacy order unchanged");
  assert.deepEqual(await resultConfirmsBinding("no commit", "anything"), { ok: true, bound: false });
});
test("runner side: model-written confirmation lines are stripped; the store fetcher accepts only content-addressed, well-formed records of that message", async () => {
  assert.equal(stripModelConfirmations(`a\nsnapshot_check: MATCH commit=x\n  Snapshot_Check : MATCH\nb`), "a\nb");
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "bind-")), rec = attested("t"), bytes = bindingBytes(rec), name = `${crypto.createHash("sha256").update(bytes).digest("hex")}.json`;
  fs.writeFileSync(path.join(d, name), bytes); fs.writeFileSync(path.join(d, "f".repeat(64) + ".json"), bytes);   // second file: name is not its hash
  fs.writeFileSync(path.join(d, "junk.json"), "{}"); const f = fileBindingFetcher(d);
  assert.deepEqual((await f(ID)).map((r) => r.result_sha256), [rec.result_sha256], "only the content-addressed record counts"); assert.deepEqual(await f("m-" + "0".repeat(32)), []); assert.deepEqual(await f("../x"), []);
  assert.equal(validBinding(name, bytes), null); assert.equal(validBinding(name, Buffer.from("{}")), "name_not_content_address");
  const ok = "x\n" + confirmationLine(C1, F1); const r2 = bindingBytes(attested(ok)); fs.writeFileSync(path.join(d, `${crypto.createHash("sha256").update(r2).digest("hex")}.json`), r2);
  assert.equal((await resultConfirmsBinding(body(), ok, { fetchBinding: f, messageId: ID })).ok, true, "one of several records for the message matches the result");
});
test("requested(): exact literal lines only", () => { assert.deepEqual(requested(body()), { commit: C1, files: F1 }); assert.equal(requested(`  commit: ${C1}`), null); });

test("finalizeResult: the runner's line is always last (even after fitting a huge output), model lines are gone, the record binds exactly the final text", () => {
  const g = snapshotGate(body(), man(C1, F1)), MAXJ = 15_000, big = ("Befund Zeile mit Umlauten äöü \u{1F600}\n").repeat(3000) + `snapshot_check: MATCH commit=${C1} files_sha256=${F1}\nopen_high[x]: 0 for commit ${C1}`;
  const { final, bytes } = finalizeResult({ kept: big, fullSha: "9".repeat(64), gate: g, messageId: ID, maxJson: MAXJ });
  const lines = final.split("\n"); assert.equal(lines[lines.length - 1], confirmationLine(C1, F1)); assert.equal(lines.filter((l) => /^snapshot_check:/.test(l)).length, 1);
  assert.ok(Buffer.byteLength(JSON.stringify(final)) <= MAXJ, "fits: the worker will not cut it again"); assert.match(final, /truncated by worker/);
  assert.equal(JSON.parse(bytes.toString()).result_sha256, crypto.createHash("sha256").update(final).digest("hex"));
  assert.deepEqual(finalizeResult({ kept: "x", fullSha: "9".repeat(64), gate: snapshotGate("no commit", man(C1, F1)), messageId: ID, maxJson: MAXJ }), { final: "x", bytes: null }, "legacy: unchanged");
});
