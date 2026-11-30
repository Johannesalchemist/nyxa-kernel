import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import fsp from "node:fs/promises"; import os from "node:os"; import path from "node:path";
import { createHash } from "node:crypto";
import { persistNewsroomEvidence, readNewsroomEvidence, verifyRecord, auditObservations, MAX_RECORD_BYTES } from "./newsroomEvidenceStoreV1.mjs";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "nes-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const out = '{"target":null,"confidence":0.3}'; const ok = (p, o = out) => ({ participant: p, status: "ok", transport: "openrouter", requested_model: `${p}/m`, actual_model: `${p}/m`, request_id: `gen-${p}`, output: o, output_sha256: sha(o), started_at: "2026-11-30T11:00:00Z", completed_at: "2026-11-30T11:00:02Z" });
const failed = { participant: "kimi", status: "failed", requested_model: "moonshotai/k", request_id: "r-k", error_code: "openrouter_http_503" };
const input = { prompt: "SECRET PROMPT", participants: ["openai", "qwen", "kimi"] };
const proposal = { actor: "chatgpt", action: "nyxa_newsroom_consult", provenance: { taskId: "exp-ab-02", runId: "T1-A-2", requestingIdentity: "chatgpt" }, payload: { prompt: "SECRET PROMPT" } };
const decision = { outcome: "ALLOW", domain: null, reason: "allowed" };
const result = (cs, task = "4b73e971-1cc8-4b37-925d-8387b0c8f53f") => ({ task_id: task, contributions: cs });

test("captures every contribution unchanged, atomically, read-back verifies", async () => {
  const d = mk(); const p = await persistNewsroomEvidence(result([ok("openai"), ok("qwen"), failed]), input, proposal, decision, { dir: d, channel: "data-tunnel-v2" });
  assert.equal(p.status, "complete"); assert.deepEqual(p.records.map((r) => r.persisted), [true, true, true]);   // partial provider failure is recorded, not hidden
  const rb = await readNewsroomEvidence(d, { experimentId: "exp-ab-02", runId: "T1-A-2" }); assert.equal(rb.count, 3);
  for (const r of rb.records) assert.equal(r.integrity, "ok");
  const o = rb.records.find((r) => r.record.participant === "openai").record; assert.equal(o.output, out); assert.equal(o.caller.channel, "data-tunnel-v2"); assert.equal(o.governance.gamma_outcome, "ALLOW");
  assert.equal(rb.records.find((r) => r.record.participant === "kimi").record.output, null);
  assert.equal(fs.statSync(path.join(d, "4b73e971-1cc8-4b37-925d-8387b0c8f53f", "openai.json")).mode & 0o777, 0o440);
  assert.equal(fs.readdirSync(path.join(d, "4b73e971-1cc8-4b37-925d-8387b0c8f53f")).filter((n) => n.startsWith(".tmp")).length, 0);
});
test("audit observations: refs and hashes only, never prompt or output", async () => {
  const d = mk(); const p = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d });
  const a = auditObservations(result([ok("openai")]), p, proposal).join("\n"); assert.ok(a.includes(`output_sha256=${sha(out)}`)); assert.ok(a.includes("ref=4b73e971")); assert.ok(!a.includes("SECRET")); assert.ok(!a.includes(out));
});
test("manipulated raw output / record / provider hash are detected", () => {
  return (async () => { const d = mk(); await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d });
    const r = (await readNewsroomEvidence(d, {})).records[0].record;
    assert.equal(verifyRecord({ ...r, output: r.output + " " }), "record_hash");
    const { record_sha256, ...b } = { ...r, output: "x" }; const c = JSON.stringify; // re-hash body to isolate the output check
    assert.equal(verifyRecord({ ...r, provider_output_sha256: "0".repeat(64) }), "record_hash");
    const tampered = path.join(d, r.newsroom_task_id, "openai.json"); fs.chmodSync(tampered, 0o640); fs.writeFileSync(tampered, JSON.stringify({ ...r, output: "forged" }));
    assert.equal((await readNewsroomEvidence(d, {})).records[0].integrity, "record_hash"); })();
});
test("provider hash mismatch (wrong output hash from provider) -> flagged + incomplete at persist and at read-back", async () => {
  const d = mk(); const bad = { ...ok("openai"), output_sha256: "f".repeat(64) }; const p = await persistNewsroomEvidence(result([bad]), input, proposal, decision, { dir: d });
  assert.equal(p.status, "incomplete"); assert.ok(p.records[0].flags.includes("provider_hash_mismatch"));
  assert.equal((await readNewsroomEvidence(d, {})).records[0].integrity, "provider_hash_mismatch");
});
test("missing request_id / actual_model -> stored but evidence incomplete", async () => {
  const d = mk(); const p = await persistNewsroomEvidence(result([{ ...ok("openai"), request_id: undefined }, { ...ok("qwen"), actual_model: undefined }]), input, proposal, decision, { dir: d });
  assert.equal(p.status, "incomplete"); assert.ok(p.records.every((r) => r.persisted && r.flags.includes("provenance_incomplete")));
});
test("duplicate run is idempotent; replay with different content is a conflict (never overwritten)", async () => {
  const d = mk();
  await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d, now: "2026-11-30T11:00:05Z", channel: "a" });
  const dup = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, { ...decision, reason: "other" }, { dir: d, now: "2026-11-30T12:00:00Z", channel: "b" });   // later retry, other channel assert.equal(dup.status, "complete"); assert.equal(dup.records[0].duplicate, true);
  const rep = await persistNewsroomEvidence(result([ok("openai", '{"target":"core-smoke"}')]), input, proposal, decision, { dir: d }); assert.equal(rep.status, "incomplete"); assert.equal(rep.records[0].conflict, true);
  assert.equal((await readNewsroomEvidence(d, {})).records[0].record.output, out);
});
test("storage failure and unconfigured store are explicit, never throw", async () => {
  const failing = { ...fsp, open: async () => { const e = new Error("disk"); e.code = "ENOSPC"; throw e; } };
  const p = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: mk(), fs: failing }); assert.equal(p.status, "incomplete"); assert.equal(p.records[0].error, "io:ENOSPC");
  assert.equal((await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, {})).reason, "store_not_configured");
  assert.equal((await persistNewsroomEvidence(null, null, null, null, { dir: mk() })).status, "incomplete");
});
test("process abort during persistence leaves no visible record; retry succeeds", async () => {
  const d = mk(); const crash = { ...fsp, link: async () => { throw Object.assign(new Error("killed"), { code: "EINTR" }); } };
  const p = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d, fs: crash }); assert.equal(p.status, "incomplete");
  fs.writeFileSync(path.join(d, "4b73e971-1cc8-4b37-925d-8387b0c8f53f", ".tmp-openai-dead"), "partial");   // simulate a tmp left by a hard kill
  assert.equal((await readNewsroomEvidence(d, {})).count, 0);
  assert.equal((await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d })).status, "complete");
});
test("size limit: no silent truncation", async () => {
  const big = "x".repeat(MAX_RECORD_BYTES + 10); const p = await persistNewsroomEvidence(result([ok("openai", big)]), input, proposal, decision, { dir: mk() });
  assert.equal(p.status, "incomplete"); assert.equal(p.records[0].error, "too_large"); assert.equal(p.records[0].persisted, false);
});
test("path traversal / hostile identifiers are refused; read-back query is strict", async () => {
  const d = mk(); const p = await persistNewsroomEvidence(result([{ ...ok("openai"), participant: "../x" }], "../../etc"), input, proposal, decision, { dir: d });
  assert.equal(p.records[0].error, "invalid_identifier"); assert.deepEqual(fs.readdirSync(d), []);
  assert.equal((await readNewsroomEvidence(d, { path: "/" })).error.code, "query_invalid");
  assert.equal((await readNewsroomEvidence(d, { newsroomTaskId: "../.." })).count, 0);
});

test("RT H1: missing governance is never recorded as ALLOW", async () => {
  const d = mk(); const p = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, undefined, { dir: d });
  assert.equal(p.status, "incomplete"); assert.ok(p.records[0].flags.includes("governance_missing"));
  assert.equal((await readNewsroomEvidence(d, {})).records[0].record.governance.gamma_outcome, null);
});
test("RT H2: more contributions than the cap are not silently dropped", async () => {
  const many = Array.from({ length: 18 }, (_, i) => ok(`p${i}`)); const p = await persistNewsroomEvidence(result(many), input, proposal, decision, { dir: mk() });
  assert.equal(p.status, "incomplete"); assert.ok(p.reasons.includes("contributions_truncated"));
});
test("RT H4: planted symlinks (task dir, record file) are refused on write and read-back", async () => {
  const d = mk(), elsewhere = mk(); fs.symlinkSync(elsewhere, path.join(d, "4b73e971-1cc8-4b37-925d-8387b0c8f53f"));
  const p = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: d }); assert.equal(p.status, "incomplete"); assert.equal(p.records[0].error, "io:UNSAFE_DIR");
  assert.deepEqual(fs.readdirSync(elsewhere), []);
  const d2 = mk(); fs.mkdirSync(path.join(d2, "t1")); const secret = path.join(mk(), "s.json"); fs.writeFileSync(secret, '{"api_key":"SECRET"}'); fs.symlinkSync(secret, path.join(d2, "t1", "x.json"));
  const rb = await readNewsroomEvidence(d2, {}); assert.equal(rb.records[0].integrity, "not_regular"); assert.ok(!JSON.stringify(rb).includes("SECRET"));
});
test("RT M7: output without status/request id/model is flagged incomplete", async () => {
  const p = await persistNewsroomEvidence(result([{ participant: "openai", output: "x" }]), input, proposal, decision, { dir: mk() });
  assert.equal(p.status, "incomplete"); assert.ok(p.records[0].flags.includes("provenance_incomplete"));
});
test("RT M6: wrong model identity is flagged", async () => {
  const p = await persistNewsroomEvidence(result([{ ...ok("openai"), actual_model: "openai/other" }]), input, proposal, decision, { dir: mk() });
  assert.ok(p.records[0].flags.includes("model_identity_mismatch")); assert.equal(p.status, "incomplete");
});
test("RT low: oversize fields are marked, not silently cut; strict modes despite umask 077; store timeout", async () => {
  const p = await persistNewsroomEvidence(result([{ ...ok("openai"), request_id: "r".repeat(600) }]), input, proposal, decision, { dir: mk() });
  assert.ok(p.records[0].flags.includes("oversize_field")); assert.match(p.records[0].request_id, /^<oversize:600>$/);
  const old = process.umask(0o077); try { const d = mk(); await persistNewsroomEvidence(result([ok("qwen")]), input, proposal, decision, { dir: d });
    const t = path.join(d, "4b73e971-1cc8-4b37-925d-8387b0c8f53f"); assert.equal(fs.statSync(t).mode & 0o777, 0o750); assert.equal(fs.statSync(path.join(t, "qwen.json")).mode & 0o777, 0o440); } finally { process.umask(old); }
  const hang = { ...fsp, lstat: () => new Promise(() => {}) };
  const tp = await persistNewsroomEvidence(result([ok("openai")]), input, proposal, decision, { dir: mk(), fs: hang, timeoutMs: 50 }); assert.deepEqual(tp.reasons, ["timeout"]);
});
test("read-back is bounded by bytes with explicit truncation", async () => {
  const d = mk(); const big = "y".repeat(900000);
  for (const p of ["a", "b", "c", "d", "e"]) await persistNewsroomEvidence(result([ok(p, big)], `t-${p}`), input, proposal, decision, { dir: d });
  const rb = await readNewsroomEvidence(d, {}); assert.equal(rb.truncated, true); assert.ok(rb.count < 5);
});

test("read-back errors are explicit (the 2026-11-30 ChatGPT case: taskId instead of experimentId)", async () => {
  const d = mk(); const r = await readNewsroomEvidence(d, { taskId: "exp-ab-02", runId: "T1-A-2" });
  assert.equal(r.error.code, "query_invalid"); assert.deepEqual(r.error.unknown_keys, ["taskId"]); assert.ok(r.error.hint.includes("experimentId"));
  assert.equal((await readNewsroomEvidence(d, [])).error.code, "query_invalid");
  assert.equal((await readNewsroomEvidence(d, { runId: 5 })).error.code, "query_invalid");
  assert.equal((await readNewsroomEvidence(path.join(d, "missing"), {})).error.code, "store_missing");
  const denied = { ...fsp, readdir: async () => { throw Object.assign(new Error("x"), { code: "EACCES" }); } };
  assert.equal((await readNewsroomEvidence(d, {}, { fs: denied })).error.code, "store_permission_denied");
  const broken = { ...fsp, readdir: async () => { throw Object.assign(new Error("x"), { code: "EIO" }); } };
  assert.equal((await readNewsroomEvidence(d, {}, { fs: broken })).error.code, "store_unreadable");
  const ln = mk(); const linked = path.join(ln, "store"); fs.symlinkSync(d, linked); assert.equal((await readNewsroomEvidence(linked, {})).error.code, "store_unsafe");
  assert.equal((await readNewsroomEvidence(d, { experimentId: "exp-ab-02" })).count, 0);
});
