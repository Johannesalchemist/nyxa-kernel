import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, inbox, loadMessage } from "../agent-mailbox/agentMailboxV1.mjs";
import { pollOnce, fitResult } from "./workerCore.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "wk-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-codex-worker": "codex", "data-claude-epoch-20261106": "claude" };
const ctx = (channel, proposal = {}) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: new Date().toISOString(), proposal });
const client = (mb, channel = "data-codex-worker") => ({
  inbox: async (q) => inbox(mb, q, ctx(channel)),
  propose: async (p) => { try { return { policy_decision: "ALLOW", result: await transition(mb, p.payload, ctx(channel, p)) }; } catch (e) { return { policy_decision: "ESCALATE", reason: e.code }; } } });
const setup = () => { const mb = mk(), s = mk(); const spool = { jobs: path.join(s, "jobs"), results: path.join(s, "results") }; fs.mkdirSync(spool.jobs); fs.mkdirSync(spool.results); return { mb, spool }; };
const ask = (mb, c = "c-1", body = "Analysiere bitte X.") => sendMessage(mb, { to: "codex", task_id: "t", correlation_id: c, kind: "request", body }, ctx("data-tunnel-v2"));
const job = (spool, id) => JSON.parse(fs.readFileSync(path.join(spool.jobs, `${id}.json`), "utf8"));
const answer = (spool, id, extra) => { const j = job(spool, id); fs.writeFileSync(path.join(spool.results, `${id}.json`), JSON.stringify({ message_id: id, nonce: j.nonce, ...extra })); };

test("idle poll: no request -> idle, nothing dispatched (no model call)", async () => {
  const { mb, spool } = setup(); const r = await pollOnce({ client: client(mb), spool }); assert.equal(r.idle, true); assert.deepEqual(fs.readdirSync(spool.jobs), []);
});
test("happy path incl. nonce binding, cleanup and sender verification", async () => {
  const { mb, spool } = setup(); const s = await ask(mb);
  const r1 = await pollOnce({ client: client(mb), spool }); assert.equal(r1.dispatched.id, s.id); assert.equal((await loadMessage(mb, s.id)).state, "RUNNING");
  assert.equal(job(spool, s.id).lease_head, (await loadMessage(mb, s.id)).head_sha256);
  assert.equal((await pollOnce({ client: client(mb), spool })).waiting, s.id);
  answer(spool, s.id, { ok: true, result: "Ergebnis: Y" });
  await pollOnce({ client: client(mb), spool }); const m = await loadMessage(mb, s.id); assert.equal(m.state, "COMPLETED"); assert.equal(m.events.at(-1).by, "codex");
  assert.deepEqual(fs.readdirSync(spool.jobs).filter((n) => n.startsWith("m-")), []); assert.deepEqual(fs.readdirSync(spool.results), []);   // nothing left behind
  await transition(mb, { message_id: s.id, state: "VERIFIED", expected_head_sha256: m.head_sha256 }, ctx("data-tunnel-v2", { v: 1 })); assert.equal((await loadMessage(mb, s.id)).state, "VERIFIED");
});
test("RT M6: result with a wrong nonce (old attempt / forged) is ignored; sender rejection -> new attempt with new nonce", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool });
  fs.writeFileSync(path.join(spool.results, `${s.id}.json`), JSON.stringify({ message_id: s.id, nonce: "wrong", ok: true, result: "forged" }));
  assert.equal((await pollOnce({ client: client(mb), spool })).waiting, s.id);
  answer(spool, s.id, { ok: true, result: "v1" }); await pollOnce({ client: client(mb), spool });
  const c = await loadMessage(mb, s.id); await transition(mb, { message_id: s.id, state: "RUNNING", note: "bitte genauer", expected_head_sha256: c.head_sha256 }, ctx("data-tunnel-v2", { r: 1 }));
  const r = await pollOnce({ client: client(mb), spool }); assert.equal(r.dispatched.attempt, 2); assert.equal(job(spool, s.id).attempt, 2);
  answer(spool, s.id, { ok: true, result: "v2" }); await pollOnce({ client: client(mb), spool }); assert.equal((await loadMessage(mb, s.id)).events.at(-1).result, "v2");
});
test("crash recovery: expired lease -> BLOCKED -> bounded retries, then stays BLOCKED", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); let t = Date.now();
  await pollOnce({ client: client(mb), spool, now: t });
  for (let i = 0; i < 4; i++) { t += 16 * 60_000; await pollOnce({ client: client(mb), spool, now: t }); await pollOnce({ client: client(mb), spool, now: t + 1 }); }
  assert.equal((await loadMessage(mb, s.id)).state, "BLOCKED"); assert.equal((await pollOnce({ client: client(mb), spool, now: t + 2 })).idle, true);
  assert.deepEqual(fs.readdirSync(spool.jobs).filter((n) => n.startsWith("m-")), []);
});
test("RT M4: orphaned ACCEPTED is resumed; cancelled work is removed from the spool and never runs", async () => {
  const { mb, spool } = setup(); const s = await ask(mb);
  const h = (await loadMessage(mb, s.id)).head_sha256; await transition(mb, { message_id: s.id, state: "ACCEPTED", expected_head_sha256: h }, ctx("data-codex-worker", { o: 1 }));
  await pollOnce({ client: client(mb), spool }); assert.equal((await loadMessage(mb, s.id)).state, "RUNNING"); assert.ok(job(spool, s.id));
  const c = await loadMessage(mb, s.id); await transition(mb, { message_id: s.id, state: "CANCELLED", note: "stop", expected_head_sha256: c.head_sha256 }, ctx("data-tunnel-v2", { x: 1 }));
  await pollOnce({ client: client(mb), spool }); assert.equal(fs.existsSync(path.join(spool.jobs, `${s.id}.json`)), false);
});
test("runner failure is BLOCKED with reason, never COMPLETED", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool });
  answer(spool, s.id, { ok: false, error: "codex exit 1" });
  await pollOnce({ client: client(mb), spool }); const m = await loadMessage(mb, s.id); assert.equal(m.state, "BLOCKED"); assert.match(m.events.at(-1).note, /codex exit 1/);
});
test("RT H3: a result that only fits after escaping is truncated declaratively; a refused transition never wedges other mail", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool });
  answer(spool, s.id, { ok: true, result: "\n".repeat(9000) + "😀".repeat(10) });
  await pollOnce({ client: client(mb), spool }); const m = await loadMessage(mb, s.id); assert.equal(m.state, "COMPLETED"); assert.match(m.events.at(-1).result, /truncated by worker/);
  const fit = fitResult("a".repeat(20000), 1000, "f".repeat(64)); assert.ok(Buffer.byteLength(JSON.stringify(fit)) <= 1000);
  const { mb: mb2, spool: sp2 } = setup(); const a = await ask(mb2, "c-a"); await new Promise((r) => setTimeout(r, 5)); const b = await ask(mb2, "c-b");
  const refuseA = { ...client(mb2), propose: async (p) => p.payload.message_id === a.id ? { policy_decision: "ESCALATE" } : client(mb2).propose(p) };
  for (let i = 0; i < 4; i++) await pollOnce({ client: refuseA, spool: sp2 });
  assert.equal((await loadMessage(mb2, b.id)).state, "RUNNING");                                      // b progressed although a is refused
});
test("fail closed: wrong identity, inbox error, unreadable budget", async () => {
  const { mb, spool } = setup(); await ask(mb);
  assert.equal((await pollOnce({ client: client(mb, "data-claude-epoch-20261106"), spool })).error, "inbox_unavailable_or_wrong_identity");
  assert.equal((await pollOnce({ client: { inbox: async () => ({ error: { code: "store_missing" } }), propose: async () => { throw new Error("no"); } }, spool })).error, "store_missing");
  fs.writeFileSync(path.join(spool.jobs, `.budget-${new Date().toISOString().slice(0, 10)}.json`), "{not json");
  assert.equal((await pollOnce({ client: client(mb), spool })).budget_exhausted, true);
});
test("RT M5: retries count against the daily budget; oversize body declined; notices ignored", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); let t = Date.now(); if (new Date(t + 40 * 60_000).getUTCDate() !== new Date(t).getUTCDate()) t += 41 * 60_000;   // the budget is per UTC day: do not cross midnight in the middle of the test
  await pollOnce({ client: client(mb), spool, now: t, opts: { maxRunsPerDay: 2 } });
  t += 16 * 60_000; await pollOnce({ client: client(mb), spool, now: t, opts: { maxRunsPerDay: 2 } }); await pollOnce({ client: client(mb), spool, now: t + 1, opts: { maxRunsPerDay: 2 } });
  t += 16 * 60_000; await pollOnce({ client: client(mb), spool, now: t, opts: { maxRunsPerDay: 2 } });
  const r = await pollOnce({ client: client(mb), spool, now: t + 1, opts: { maxRunsPerDay: 2 } }); assert.equal((await loadMessage(mb, s.id)).state, "BLOCKED"); assert.equal(r.dispatched, undefined);
  const { mb: mb2, spool: sp2 } = setup(); const big = await ask(mb2, "c-big", "x".repeat(15000));
  await sendMessage(mb2, { to: "codex", task_id: "t", correlation_id: "n", kind: "notice", body: "fyi" }, ctx("data-tunnel-v2"));
  await pollOnce({ client: client(mb2), spool: sp2, opts: { maxBodyBytes: 100 } }); assert.equal((await loadMessage(mb2, big.id)).state, "DECLINED");
});
test("live finding 2026-12-02: many finished messages must not hide new work (listing limit 20 sorted by id)", async () => {
  const { mb, spool } = setup();
  for (let i = 0; i < 25; i++) {   // 25 finished requests
    const s = await ask(mb, `old-${i}`); const m = await loadMessage(mb, s.id);
    await transition(mb, { message_id: s.id, state: "DECLINED", expected_head_sha256: m.head_sha256, note: "old" }, ctx("data-codex-worker", { i }));
  }
  let target; for (let i = 0; i < 400 && !target; i++) { const s = await ask(mb, `new-${i}`); if (s.id > "m-f") target = s; else { const m = await loadMessage(mb, s.id);
    await transition(mb, { message_id: s.id, state: "DECLINED", expected_head_sha256: m.head_sha256, note: "filler" }, ctx("data-codex-worker", { f: i })); } }
  const r = await pollOnce({ client: client(mb), spool }); assert.equal(r.dispatched?.id, target.id);   // id sorts last, still found
});
