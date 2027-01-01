// ADR-0006 / m-4a4e8a1f + m-c7119c0d HIGH: claims never release anything; the gate re-reads the systems of record in their REAL
// format (mailbox via loadMessage, admin receipt files) and replays the ledger through the state machine.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { createHash } from "node:crypto";
import { transition } from "./statusLedger.mjs";
import { releaseGate, openHighOf, testsOf, reviewRequestLines, IDENTITY_HEADER, bundleIdentity, appendVerified, loadLedger, diskSources as diskSources0, replay, verifyReceipt, deployManifest } from "./evidenceVerifiers.mjs";
import { sendMessage, loadMessage, transition as mbx } from "../../integration/agent-mailbox/agentMailboxV1.mjs";
const C = "8990a252829c5b4116ba5721a8830eb54742404d";
const hx = (b) => createHash("sha256").update(b).digest("hex");
// a real test vector, addressed by its own hash, bound to subject+commit (31d2d85 HIGH: test claims are resolved, not believed)
const DEPF = { "opt/x/a.mjs": Buffer.from("A"), "etc/systemd/system/a.service": Buffer.from("U") };
const DEP = Object.entries(DEPF).map(([p, b]) => [p, hx(b)]), MAN = deployManifest(DEP);
const vec = (o = {}) => Buffer.from(JSON.stringify({ schema: "nyxa-shared-test-vector-v1", subject: "H8", commit: C, expected: { pass: 1, fail: 0 }, deployed: DEP, deploy_manifest_sha256: MAN, ...o }));
const VEC = vec(), H = hx(VEC); const VECS = { [H]: VEC };
const RUNS = {};   // 6295076 HIGH 2: run records the (fake) runner persisted, addressed by their own hash
const BINDS = [];   // attestation records the (fake) runner persisted out of band
const diskSources = (o) => ({ ...diskSources0(o), fetchVector: async (x) => VECS[x] ?? null, fetchRun: async (x) => RUNS[x] ?? null, fetchBinding: async (id) => BINDS.filter((r) => r.message_id === id) });
const MAP = { "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
const ctx = (channel, actor) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-09T12:00:00Z", proposal: { actor, n: Math.random() } });
const claude = () => ctx("data-claude-epoch-20261106", "claude"), codex = () => ctx("data-codex-worker", "codex-worker");
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "gate-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
/** a real mailbox review: claude -> codex request, codex ACCEPTED/RUNNING/COMPLETED with `result` */
const RUN = "7".repeat(64), FS = "6".repeat(64);
const T = (subj = "H8", c = C, v = H, pass = 1, fail = 0, run = RUN) => `tests[${subj}]: vector ${v} run ${run} pass ${pass} fail ${fail} for commit ${c}`;
const V = (n, subj = "H8", c = C) => `${T(subj, c)}\nopen_high[${subj}]: ${n} for commit ${c}`;
async function review(dir, result, { to = "codex", complete = true, subject = "H8", kind = "request", body, vector = H, run = {}, bind = body === undefined } = {}) {
  const s = await sendMessage(dir, { to, task_id: "t", correlation_id: "c" + Math.random().toString(36).slice(2), kind, body: body ?? "Please review.\n" + reviewRequestLines(subject, C, vector) + (bind ? `\nsnapshot_files_sha256: ${FS}` : "") }, claude());
  if (to !== "codex") return s.id;
  // the runner persists a record of the run it executed for THIS request; the verdict names it by hash
  result = String(result).replace(new RegExp(`^tests\\[([^\\]]+)\\]: vector ([0-9a-f]{64}) run ${RUN} pass (\\d+) fail (\\d+) for commit ([0-9a-f]{40})$`, "gm"), (_, sj, v, p, f2, c) => {
    const b = Buffer.from(JSON.stringify({ schema: "nyxa-test-run-v1", vector: v, subject: sj, commit: c, runner: "codex", review_message: s.id, exit_code: 0, pass: Number(p), fail: Number(f2), ...run })), h = hx(b); RUNS[h] = b;
    return `tests[${sj}]: vector ${v} run ${h} pass ${p} fail ${f2} for commit ${c}`; });
  if (bind) { result = `${result}\nsnapshot_check: MATCH commit=${C} files_sha256=${FS}`; BINDS.push({ schema: "nyxa-review-binding-v1", message_id: s.id, commit: C, files_sha256: FS, result_sha256: hx(Buffer.from(result)) }); }
  for (const [state, extra] of [["ACCEPTED", {}], ["RUNNING", {}], ...(complete ? [["COMPLETED", { result }]] : [])])
    await mbx(dir, { message_id: s.id, state, expected_head_sha256: (await loadMessage(dir, s.id)).head_sha256, ...extra }, codex());
  return s.id;
}
const impl = { actor: "claude", channel: "data-claude-epoch-20261106" }, rev = { actor: "codex", channel: "data-codex-worker" };
const chainTo = (M, ev = {}) => transition(
  transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }),
  { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0, ...ev } });
test("POS: a real COMPLETED codex review naming the commit with explicit open_high: 0 passes the gate", async () => {
  const d = mk(); const M = await review(d, `Static re-review of ${C}.\n${V(0)}`);
  const r = await releaseGate(chainTo(M), { subject: "H8", commit: C }, diskSources({ mailbox: d })); assert.equal(r.ok, true, JSON.stringify(r));
});
test("NEG: mention of the commit is not a verdict; not completed, open HIGH, stale, wrong recipient, unreachable all block", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M, ev) => (await releaseGate(chainTo(M, ev), { subject: "H8", commit: C }, src)).why;
  assert.equal(await g(await review(d, `looked at ${C}, all fine, open_high: 0`)), "review_without_subject_verdict");
  assert.equal(await g(await review(d, `${C}\n${V(3)}`)), "review_open_high:3");
  assert.equal(await g(await review(d, `${C} BLOCKED_STALE_SNAPSHOT\n${V(0)}`)), "review_on_stale_snapshot");
  assert.equal(await g(await review(d, "", { complete: false })), "review_state:RUNNING");
  assert.equal(await g(await review(d, V(0, "H8", "f".repeat(40)))), "review_without_subject_verdict");
  assert.equal(await g("m-" + "0".repeat(32)), "review_unreachable");
  assert.equal(openHighOf(`${V(0)}\n${V(2)}`, "H8", C), null, "ambiguous verdict is no verdict");
});
test("NEG m-b8614b8e: a zero-HIGH review of ANOTHER subject at the same commit, or a notice, never verifies this subject", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M) => (await releaseGate(chainTo(M), { subject: "H8", commit: C }, src)).why;
  assert.equal(await g(await review(d, V(0, "H6"), { subject: "H6" })), "review_request_not_for_subject_and_commit");
  assert.equal(await g(await review(d, `${V(0, "H6")}\n${V(0, "H8")}`, { subject: "H6" })), "review_request_not_for_subject_and_commit");
  assert.equal(await g(await review(d, V(0, "H6"))), "review_without_subject_verdict", "request for H8, verdict only for H6");
  assert.equal(await g(await review(d, V(0), { kind: "notice" })), "review_request_invalid");
});
test("NEG: a self-consistent chain that skips IMPLEMENTED_TESTED (re-hashed by hand) fails replay; actor must be the reviewer", async () => {
  const d = mk(); const M = await review(d, V(0));
  const sha = (o) => createHash("sha256").update(JSON.stringify(o)).digest("hex");
  const rest = { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: M, snapshot_commit: C, open_high: 0 }, at: "x", prev_sha256: null };
  const forged = [{ ...rest, event_sha256: sha(rest) }];
  assert.equal((await releaseGate(forged, { subject: "H8", commit: C }, diskSources({ mailbox: d }))).why, "requires:IMPLEMENTED_TESTED");
  assert.throws(() => replay(forged));
});
test("NEG m-b8614b8e + 31d2d85 + f523161: production validation = receipt binding + the GATE's own measurement of deployed bytes + a live probe observed in the mailbox", async () => {
  const G = "55ab3b8c-96d1-42df-8090-17e63b2aaf03", AT = 1796800000;   // before the fixture mailbox clock (2026-12-09T12:00Z)
  const bundle = Buffer.from(IDENTITY_HEADER("H8", C) + "echo ok\n"), B = hx(bundle);
  const other = Buffer.from(IDENTITY_HEADER("H6", C) + "echo ok\n"), B2 = hx(other);
  const rc = (o = {}) => ({ schema: "nyxa-admin-receipt-v1", at: AT, completed_ms: AT * 1000, grant_id: G, bundle_sha256: B, result: { ok: true, steps: [{ mode: "--apply", rc: 0, stdout_sha256: "a" }, { mode: "--verify", rc: 0, stdout_sha256: H, stdout_tail: "NYXA-EFFECT v1 anything the bundle claims\n" }] }, ...o });
  const denial = { schema: "nyxa-admin-receipt-v1", grant_id: G, bundle_sha256: B, result: { ok: false, error: "already_executed" } };
  const d = mk(); const P = { H8: { principal: "codex", channel: "data-codex-worker" } };   // test prober: codex plays the H8 worker
  const probe = async ({ result = `probe[H8]: PASS for commit ${C}`, body = `probe_subject: H8\ncommit: ${C}\nreceipt: ${G}\nbundle: ${B}\ntest_vector: ${H}`, complete = true } = {}) => review(d, result, { body, complete });
  const mbox = diskSources0({ mailbox: d });
  const f = (rs, bundles = { [B]: bundle, [B2]: other }, files = DEPF) => ({ fetchMessage: mbox.fetchMessage, fetchReceipts: async (g) => (g === G ? rs : []), fetchBundle: async (x) => bundles[x] ?? null, fetchDeployed: async (p) => files[p] ?? null });
  const PM = await probe();
  const ev = { grant_id: G, receipt_id: G, bundle_sha256: B, verify_stdout_sha256: H, effect_probe_message: PM }, vv = { ...JSON.parse(VEC), __sha256: H };
  const V8 = (e, src, v = vv, pr = P) => verifyReceipt(e, "H8", C, src, v, pr);
  assert.equal((await V8(ev, f([rc(), denial]))).ok, true, "a later denial of the same grant does not make the applied receipt ambiguous");
  assert.equal((await V8(ev, f([rc(), rc()]))).why, "receipt_ambiguous");
  assert.equal((await V8({ ...ev, bundle_sha256: B2 }, f([rc({ bundle_sha256: B2 })]))).why, "bundle_not_bound_to_subject_commit", "receipt of an unrelated deployment");
  assert.equal((await V8(ev, f([rc({ bundle_sha256: B2 })]))).why, "receipt_not_found");
  assert.equal((await V8(ev, f([rc({ result: { ok: true, steps: [{ mode: "--verify", rc: 0, stdout_sha256: H }] } })]))).why, "receipt_not_applied");
  assert.equal((await V8(ev, f([rc({ result: { ok: true, steps: [{ mode: "--apply", rc: 0 }, { mode: "--verify", rc: 1, stdout_sha256: H }] } })]))).why, "receipt_verify_failed");
  assert.equal((await V8({ ...ev, verify_stdout_sha256: "c".repeat(64) }, f([rc()]))).why, "receipt_verify_hash_mismatch");
  assert.equal((await V8(ev, f([rc()], {}))).why, "bundle_not_found");
  assert.equal((await V8(ev, f([rc()], { [B]: Buffer.from("tampered") }))).why, "bundle_not_found");
  assert.equal((await V8({ ...ev, grant_id: "x" }, f([rc()]))).why, "receipt_grant_mismatch");
  assert.equal((await V8(ev, diskSources({ receipts: mk() }))).why, "receipt_not_found");
  // f523161 HIGH: bundle output is never a measurement; the gate reads the deployed bytes itself
  assert.equal((await V8(ev, f([rc()], undefined, { ...DEPF, "opt/x/a.mjs": Buffer.from("other bytes") }))).why, "deployed_payload_differs_from_tested_commit", "an `echo ok` bundle that printed a valid-looking EFFECT line");
  assert.equal((await V8(ev, f([rc()], undefined, { "etc/systemd/system/a.service": DEPF["etc/systemd/system/a.service"] }))).why, "deployed_payload_differs_from_tested_commit", "missing deployed file");
  assert.equal((await V8(ev, f([rc()]), { ...vv, deployed: undefined })).why, "vector_without_deployed_manifest");
  assert.equal((await V8(ev, f([rc()]), { ...vv, deploy_manifest_sha256: "e".repeat(64) })).why, "vector_without_deployed_manifest", "manifest must match the listed files");
  // live probe: observed in the mailbox, by the fixed prober, after the deployment, PASS for this subject+commit
  assert.equal((await V8(ev, f([rc()]), vv, {})).why, "effect_probe_not_defined_for_subject", "no prober defined -> never production-validated");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ result: `probe[H8]: FAIL for commit ${C}` }) }, f([rc()]))).why, "effect_probe_not_passed");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ body: `probe_subject: H6\ncommit: ${C}\nreceipt: ${G}\nbundle: ${B}\ntest_vector: ${H}` }) }, f([rc()]))).why, "effect_probe_not_for_subject_and_commit");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ complete: false }) }, f([rc()]))).why, "effect_probe_not_completed_by_prober");
  assert.equal((await V8(ev, f([rc({ completed_ms: 4102444800000 })]))).why, "effect_probe_before_deployment", "a probe older than the deployment proves nothing about it");
  assert.equal((await V8(ev, f([rc()]), vv, { H8: { principal: "codex", channel: "data-other" } })).why, "effect_probe_not_completed_by_prober", "prober channel is bound");
  assert.equal((await V8({ ...ev, effect_probe_message: "m-" + "0".repeat(32) }, f([rc()]))).why, "effect_probe_unreachable");
  // 6295076 HIGH 3: the probe is bound to THIS receipt+bundle and REQUESTED after the gate-measured completion time
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ body: `probe_subject: H8\ncommit: ${C}` }) }, f([rc()]))).why, "effect_probe_not_bound_to_receipt", "unbound probe");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ body: `probe_subject: H8\ncommit: ${C}\nreceipt: ${"0".repeat(8)}-96d1-42df-8090-17e63b2aaf03\nbundle: ${B}\ntest_vector: ${H}` }) }, f([rc()]))).why, "effect_probe_not_bound_to_receipt", "probe of another receipt");
  assert.equal((await V8(ev, f([rc({ completed_ms: undefined })]))).why, "receipt_completion_time_unknown");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ body: `probe_subject: H8\ncommit: ${C}\nreceipt: ${G}\nbundle: ${B}` }) }, f([rc()]))).why, "effect_probe_not_bound_to_vector", "probe without the tested vector");
  assert.equal((await V8({ ...ev, effect_probe_message: await probe({ body: `probe_subject: H8\ncommit: ${C}\nreceipt: ${G}\nbundle: ${B}\ntest_vector: ${"d".repeat(64)}` }) }, f([rc()]))).why, "effect_probe_not_bound_to_vector", "probe of another vector");
  const sentMs = Date.parse("2026-12-09T12:00:00Z");
  assert.equal((await V8(ev, f([rc({ at: 1, completed_ms: sentMs })]))).why, "effect_probe_before_deployment", "requested before completion, even if receipt `at` is old");
  // disk measurement refuses traversal and relative paths
  const ds = diskSources0({}); for (const bad of ["../etc/shadow", "opt/../etc/shadow", "/etc/passwd", "home/jo/x"]) assert.equal(await ds.fetchDeployed(bad), null, bad);
});
test("persisted ledger: locked append re-verifies at the source; concurrent appends never fork the chain; tampering detected", async () => {
  const d = mk(), f = path.join(d, "l.jsonl"), src = diskSources({ mailbox: d });
  const M = await review(d, V(0)), Mbad = await review(d, V(1));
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
test("NEG m-5344f3e5: malformed or conflicting review requests never bind (prose, suffix, two subjects, two commits)", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (body) => (await releaseGate(chainTo(await review(d, V(0), { body })), { subject: "H8", commit: C }, src)).why;
  const W = "review_request_not_for_subject_and_commit";
  assert.equal(await g(`please check review_subject: H8 and commit: ${C}`), W, "embedded in prose");
  assert.equal(await g(`review_subject: H8\ncommit: ${C}x`), W, "commit with suffix");
  assert.equal(await g(`review_subject: H8\nreview_subject: H6\ncommit: ${C}`), W, "conflicting subjects");
  assert.equal(await g(`review_subject: H8\ncommit: ${C}\ncommit: ${"f".repeat(40)}`), W, "conflicting commits");
  assert.equal(await g(`review_subject: H8 \ncommit: ${C}`), W, "trailing space");
});
test("NEG m-5344f3e5: bundle identity only from the fixed read-only header; inert or overriding declarations invalidate it", () => {
  const ok = IDENTITY_HEADER("H8", C) + "echo run\n"; assert.deepEqual(bundleIdentity(ok), { subject: "H8", commit: C });
  assert.equal(bundleIdentity(`#!/bin/bash\necho x\nSUBJECT=H8\nCOMMIT=${C}\n`), null, "not in the header");
  assert.equal(bundleIdentity(ok + "SUBJECT=H6\n"), null, "later override");
  assert.equal(bundleIdentity(ok + "# COMMIT=deadbeef\n"), null, "inert comment");
  assert.equal(bundleIdentity(ok + "cat <<X\nSUBJECT = H6\nX\n"), null, "heredoc text");
});
test("NEG m-5344f3e5: every test attester is excluded from verification (two-actor attestation); unknown `need` is refused", async () => {
  const t1 = transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } });
  const t2 = transition(t1, { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", actor: "mallory", channel: "c-mallory", evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } });
  assert.throws(() => transition(t2, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "mallory", channel: "c-other", evidence: { review_message: "m-" + "a".repeat(32), snapshot_commit: C, open_high: 0 } }), /self_verification_forbidden/);
  assert.throws(() => transition(t2, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: "data-claude-epoch-20261106", evidence: { review_message: "m-" + "a".repeat(32), snapshot_commit: C, open_high: 0 } }), /self_verification_forbidden/);
  const d = mk(); const M = await review(d, V(0));
  assert.equal((await releaseGate(chainTo(M), { subject: "H8", commit: C, need: "PRODUCTION_VALIDATD" }, diskSources({ mailbox: d }))).why, "need_unknown");
});
test("NEG 31d2d85 HIGH: the IV event is bound to the reviewer's principal AND channel, at the gate and at append", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const M = await review(d, V(0));
  const it = transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } });
  const ch = transition(it, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: "data-other", evidence: { review_message: M, snapshot_commit: C, open_high: 0 } });
  assert.equal((await releaseGate(ch, { subject: "H8", commit: C }, src)).why, "ledger_channel_differs_from_reviewer");
  const f = path.join(d, "l.jsonl");
  await appendVerified(f, { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: H, tests_passed: 1, tests_failed: 0 } }, src);
  await assert.rejects(appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "codex", channel: "data-other", evidence: { review_message: M, snapshot_commit: C, open_high: 0 } }, src), /ledger_channel_differs_from_reviewer/);
  await assert.rejects(appendVerified(f, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", actor: "ari", channel: "data-codex-worker", evidence: { review_message: M, snapshot_commit: C, open_high: 0 } }, src), /ledger_actor_differs_from_reviewer/);
});
test("NEG 31d2d85 HIGH: a zero-HIGH review clears nothing without an independent green run of exactly the claimed, commit-bound vector", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (res, ev) => (await releaseGate(chainTo(await review(d, res), ev), { subject: "H8", commit: C }, src)).why;
  const OH = `open_high[H8]: 0 for commit ${C}`;
  assert.equal(await g(OH), "review_without_independent_test_run", "static review only");
  assert.equal(await g(`tests[H8]: UNVERIFIABLE no authorized test access\n${OH}`), "review_without_independent_test_run");
  assert.equal(await g(`${T()}\n${T()}\n${OH}`), "review_without_independent_test_run", "ambiguous run line");
  assert.equal(await g(`${T("H8", C, "d".repeat(64))}\n${OH}`), "independent_run_on_other_vector");
  assert.equal(await g(`${T("H8", C, H, 1, 1)}\n${OH}`), "independent_run_not_green");
  assert.equal(await g(`${T("H8", C, H, 2)}\n${OH}`), "test_counts_differ");
  assert.equal(await g(`${T("H8", C, H, 1, 0, H)}\n${OH}`), "run_record_not_distinct", "f523161: the run record is not the vector");
  for (const [o, why] of [[{ commit: "f".repeat(40) }, "test_vector_not_bound_to_subject_commit"], [{ subject: "H6" }, "test_vector_not_bound_to_subject_commit"], [{ expected: { pass: 1, fail: 1 } }, "test_vector_not_green"]]) {
    const b = vec(o), h = hx(b); VECS[h] = b;
    const it = transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: h, tests_passed: 1, tests_failed: 0 } });
    const ch = transition(it, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: await review(d, `${T("H8", C, h)}\n${OH}`, { vector: h }), snapshot_commit: C, open_high: 0 } });
    assert.equal((await releaseGate(ch, { subject: "H8", commit: C }, src)).why, why);
  }
  const it = transition([], { subject: "H8", commit: C, to: "IMPLEMENTED_TESTED", ...impl, evidence: { test_vector_sha256: "9".repeat(64), tests_passed: 1, tests_failed: 0 } });
  const ch = transition(it, { subject: "H8", commit: C, to: "INDEPENDENTLY_VERIFIED", ...rev, evidence: { review_message: await review(d, `${T("H8", C, "9".repeat(64))}\n${OH}`, { vector: "9".repeat(64) }), snapshot_commit: C, open_high: 0 } });
  assert.equal((await releaseGate(ch, { subject: "H8", commit: C }, src)).why, "test_vector_not_found", "a vector hash nobody can resolve");
});
test("NEG 6295076 HIGH 1+2: request names the canonical vector; the run record is resolved and bound to vector, review and result", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M) => (await releaseGate(chainTo(M), { subject: "H8", commit: C }, src)).why;
  assert.equal(await g(await review(d, V(0), { vector: "d".repeat(64) })), "review_request_not_for_canonical_vector", "request for another vector");
  assert.equal(await g(await review(d, V(0), { body: "Please review.\n" + reviewRequestLines("H8", C, H) + "\ntest_vector: " + "d".repeat(64) })), "review_request_not_for_canonical_vector", "two vectors");
  assert.equal(await g(await review(d, V(0), { body: `review_subject: H8\ncommit: ${C}` })), "review_request_not_for_canonical_vector", "test-file hash only / no vector");
  assert.equal(await g(await review(d, `${T("H8", C, H, 1, 0, "5".repeat(64))}\nopen_high[H8]: 0 for commit ${C}`)), "run_record_not_found", "unpersisted run digest");
  assert.equal(await g(await review(d, V(0), { run: { vector: "d".repeat(64) } })), "run_record_not_bound_to_vector");
  assert.equal(await g(await review(d, V(0), { run: { commit: "f".repeat(40) } })), "run_record_not_bound_to_vector");
  assert.equal(await g(await review(d, V(0), { run: { runner: "claude" } })), "run_record_not_bound_to_review", "run by another principal");
  assert.equal(await g(await review(d, V(0), { run: { review_message: "m-" + "1".repeat(32) } })), "run_record_not_bound_to_review", "run of another request");
  assert.equal(await g(await review(d, V(0), { run: { exit_code: 1 } })), "run_record_result_differs");
  assert.equal(await g(await review(d, V(0), { run: { fail: 1 } })), "run_record_result_differs");
  const tamper = await review(d, V(0)); for (const k of Object.keys(RUNS)) RUNS[k] = Buffer.concat([RUNS[k], Buffer.from(" ")]);
  assert.equal(await g(tamper), "run_record_not_found", "content no longer matches its address");
});
test("NEG 31d2d85 (parser): verdict and run lines match the subject literally; subjects outside the closed alphabet are refused", () => {
  const c = "a".repeat(40);
  assert.equal(openHighOf(`open_high[A.B]: 0 for commit ${c}`, "A.B", c), 0);
  assert.equal(openHighOf(`open_high[AxB]: 0 for commit ${c}`, "A.B", c), null, "dot is not a wildcard");
  assert.equal(openHighOf(`open_high[AB]: 0 for commit ${c}`, "A(B", c), null, "unsupported characters are refused, not stripped");
  assert.equal(openHighOf(`open_high[H8]: 0 for commit ${c}`, "H8", "zz"), null);
  assert.equal(testsOf(`tests[AxB]: vector ${"1".repeat(64)} run ${"2".repeat(64)} pass 1 fail 0 for commit ${c}`, "A.B", c), null);
  assert.equal(testsOf(`tests[A.B]: vector ${"1".repeat(64)} pass 1 fail 0 for commit ${c}`, "A.B", c), null, "f523161: run record is a separate, required field");
});

test("INV-MAILBOX-01 review binding at the gate: a content-bound order needs the runner's attestation + last-line confirmation; a model-written line alone is refused", async () => {
  const F = "5".repeat(64), line = `snapshot_check: MATCH commit=${C} files_sha256=${F}`, bodyB = "Please review.\n" + reviewRequestLines("H8", C, H) + `\nsnapshot_files_sha256: ${F}`;
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M) => (await releaseGate(chainTo(M), { subject: "H8", commit: C }, src)).why;
  const text = `${V(0)}\n${line}`, M1 = await review(d, text, { body: bodyB });
  assert.equal(await g(M1), "review_binding_not_attested", "line in text only (model could have written it)");
  const done = (await loadMessage(d, M1)).events.filter((e) => e.state === "COMPLETED").pop().result;   // the posted text (run hash rewritten by the helper)
  BINDS.push({ schema: "nyxa-review-binding-v1", message_id: M1, commit: C, files_sha256: F, result_sha256: hx(Buffer.from(done)) });
  assert.equal((await releaseGate(chainTo(M1), { subject: "H8", commit: C }, src)).ok, true, "attested + last line + canonical vector");
  BINDS.length = 0; BINDS.push({ schema: "nyxa-review-binding-v1", message_id: M1, commit: C, files_sha256: F, result_sha256: "0".repeat(64) });
  assert.equal(await g(M1), "review_binding_record_not_for_this_result"); BINDS.length = 0;
  const M2 = await review(d, `${line}\n${V(0)}`, { body: bodyB }); const t2 = (await loadMessage(d, M2)).events.filter((e) => e.state === "COMPLETED").pop().result;
  BINDS.push({ schema: "nyxa-review-binding-v1", message_id: M2, commit: C, files_sha256: F, result_sha256: hx(Buffer.from(t2)) }); assert.equal(await g(M2), "review_without_matching_snapshot_confirmation", "line not last"); BINDS.length = 0;
});
test("Codex m-ce4d5d8d: an order without snapshot_files_sha256 releases nothing, however favourable the verdict and however real the run", async () => {
  const d = mk(), src = diskSources({ mailbox: d }); const g = async (M) => (await releaseGate(chainTo(M), { subject: "H8", commit: C }, src)).why;
  assert.equal(await g(await review(d, V(0), { bind: false })), "review_order_not_content_bound");
  const line = `snapshot_check: MATCH commit=${C} files_sha256=${FS}`; assert.equal(await g(await review(d, `${V(0)}\n${line}`, { bind: false })), "review_order_not_content_bound", "a confirmation line nobody asked for changes nothing");
  assert.equal((await releaseGate(chainTo(await review(d, V(0))), { subject: "H8", commit: C }, src)).ok, true, "positive control"); });
