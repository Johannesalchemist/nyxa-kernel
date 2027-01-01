import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { putRecord, queryRecords } from "./sharedRecordsV1.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "sr-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-worker": "claude", "data-codex-worker": "codex" };
const ctx = (channel, o = "ALLOW", now = "2026-12-08T12:00:00Z") => ({ channel, principalMap: MAP, decision: { outcome: o }, now });
const ARI = "data-tunnel-v2", CL = "data-claude-epoch-20261106";
const finding = { type: "finding", task_id: "crg-01", epistemic: "FACT", statement: "FreeHand: Budget wird erst nach dem Callback geprueft.", sources: [{ ref: "codex m-8dd0b1961c9471017c74339d096ad24f" }] };

test("pilot FreeHand: Ari writes, Claude reads same record (author server-derived), fresh session reconstructs task", async () => {
  const d = mk(); const w = await putRecord(d, finding, ctx(ARI)); assert.equal(w.created, true);
  const r = await queryRecords(d, { task_id: "crg-01" }, ctx(CL)); assert.equal(r.me, "claude"); assert.equal(r.records[0].author, "ari"); assert.equal(r.records[0].channel, ARI);
  const c = await putRecord(d, { type: "counter_evidence", task_id: "crg-01", epistemic: "FACT", statement: "b9baedd prueft Kontextbudget vor dem ersten Callback.", sources: [{ ref: "git b9baedd freehand.mjs" }], contradicts: [w.id] }, ctx(CL));
  const fresh = await queryRecords(d, { task_id: "crg-01" }, ctx("data-claude-worker"));   // another Claude instance, no session state
  assert.equal(fresh.count, 2); assert.deepEqual(fresh.records.find((x) => x.id === w.id).contradicted_by, [c.id]);
  const ari = await queryRecords(d, { record_id: c.id }, ctx(ARI)); assert.equal(ari.records[0].author, "claude");
});
test("ungoverned or unmapped writers are refused; unmapped readers too", async () => {
  const d = mk(); await assert.rejects(putRecord(d, finding, ctx(ARI, "DENY")), /not_governed/); await assert.rejects(putRecord(d, finding, ctx("data-x")), /writer_unauthenticated/);
  assert.equal((await queryRecords(d, {}, ctx("data-x"))).error.code, "reader_unauthenticated");
});
test("separation: interpretations/identity/policy stay in the channel store; facts need sources; secrets refused", async () => {
  const d = mk();
  for (const type of ["interpretation", "identity", "policy"]) await assert.rejects(putRecord(d, { ...finding, type }, ctx(CL)), /interpretation_belongs_in_channel_store/);
  await assert.rejects(putRecord(d, { ...finding, sources: [] }, ctx(CL)), /sources_required_for_fact/);
  await assert.rejects(putRecord(d, { ...finding, statement: "api_key=abcdefghijklmnop" }, ctx(CL)), /secret_material_refused/);
  await assert.rejects(putRecord(d, { ...finding, author: "ari" }, ctx(CL)), /payload_unknown_keys/);   // author cannot be supplied
  assert.ok((await putRecord(d, { type: "hypothesis", task_id: "t", epistemic: "HYPOTHESIS", statement: "vielleicht" }, ctx(CL))).created);
});
test("supersede only own records; superseded hidden by default, chain visible on request; idempotent re-put", async () => {
  const d = mk(); const a = await putRecord(d, finding, ctx(ARI));
  await assert.rejects(putRecord(d, { ...finding, statement: "korrigiert", supersedes: a.id }, ctx(CL)), /supersede_only_own_records/);
  const b = await putRecord(d, { ...finding, statement: "korrigiert", supersedes: a.id }, ctx(ARI));
  assert.deepEqual((await queryRecords(d, { task_id: "crg-01" }, ctx(CL))).records.map((r) => r.id), [b.id]);
  assert.equal((await queryRecords(d, { task_id: "crg-01", include_superseded: true }, ctx(CL))).count, 2);
  assert.equal((await putRecord(d, finding, ctx(ARI))).created, false);
});
test("tool contract with call example; unknown references refused; expiry flagged; tampering detected", async () => {
  const d = mk();
  const t = await putRecord(d, { type: "tool_contract", task_id: "mailbox", epistemic: "FACT", statement: "inbox read needs query wrapper", sources: [{ ref: "write-contracts/README.md" }],
    tool_call_example: '{"name":"nyxa.agent.inbox","input":{"query":{"role":"recipient"}}}', valid_until: "2026-12-01T00:00:00Z" }, ctx(CL));
  assert.equal((await queryRecords(d, { type: "tool_contract" }, ctx(ARI))).records[0].expired, true);
  await assert.rejects(putRecord(d, { ...finding, depends_on: ["r-" + "0".repeat(32)] }, ctx(CL)), /reference_unknown/);
  const p = path.join(d, `${t.id}.json`); const j = JSON.parse(fs.readFileSync(p, "utf8")); j.statement = "manipuliert"; fs.chmodSync(p, 0o640); fs.writeFileSync(p, JSON.stringify(j));
  const q = await queryRecords(d, {}, ctx(ARI)); assert.equal(q.count, 0); assert.equal(q.broken[0].error, "record_corrupt");
});
test("Codex M7: multibyte record at the limit stays readable; an oversized one is refused before publication", async () => {
  // every field within its own character limit, but 3-byte characters push the serialised record past the 32 KiB read limit
  const rec = (n) => ({ type: "tool_contract", task_id: "m7", epistemic: "FACT", statement: "€".repeat(n),
    sources: Array.from({ length: 20 }, (_, i) => ({ ref: String(i).padStart(3, "0") + "€".repeat(n >= 4000 ? 297 : 10) })), tool_call_example: "€".repeat(n >= 4000 ? 2000 : 10) });
  const d = mk(); const big = await putRecord(d, rec(4000), ctx("data-claude-epoch-20261106")).catch((e) => e);
  assert.match(String(big.code ?? big.message), /record_too_large/);
  assert.equal((await queryRecords(d, { task_id: "m7" }, ctx("data-tunnel-v2"))).broken?.length ?? 0, 0, "nothing unreadable published");
  const ok = await putRecord(d, rec(100), ctx("data-claude-epoch-20261106")); assert.equal(ok.created, true);
  assert.equal((await queryRecords(d, { task_id: "m7" }, ctx("data-tunnel-v2"))).records.length, 1);
});
