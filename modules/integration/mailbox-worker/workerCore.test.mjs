import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, inbox, loadMessage } from "../agent-mailbox/agentMailboxV1.mjs";
import { pollOnce } from "./workerCore.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "wk-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-codex-worker": "codex", "data-claude-epoch-20261106": "claude" };
const ctx = (channel, proposal = {}) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: new Date().toISOString(), proposal });
// governed client stub = what the runtime does after gamma ALLOW (radius checks are the same planTransition)
const client = (mb, channel = "data-codex-worker") => ({ calls: 0,
  inbox: async (q) => inbox(mb, q, ctx(channel)),
  propose: async (p) => { try { return { policy_decision: "ALLOW", result: await transition(mb, p.payload, ctx(channel, p)) }; } catch (e) { return { policy_decision: "ESCALATE", reason: e.code }; } } });
const setup = () => { const mb = mk(), s = mk(); const spool = { jobs: path.join(s, "jobs"), results: path.join(s, "results") }; fs.mkdirSync(spool.jobs); fs.mkdirSync(spool.results); return { mb, spool }; };
const ask = (mb, c = "c-1", body = "Analysiere bitte X.") => sendMessage(mb, { to: "codex", task_id: "t", correlation_id: c, kind: "request", body }, ctx("data-tunnel-v2"));

test("idle poll: no request -> idle, nothing dispatched (no model call)", async () => {
  const { mb, spool } = setup(); const r = await pollOnce({ client: client(mb), spool }); assert.equal(r.idle, true); assert.deepEqual(fs.readdirSync(spool.jobs), []);
});
test("happy path: Ari -> codex worker -> runner result -> COMPLETED -> Ari verifies", async () => {
  const { mb, spool } = setup(); const s = await ask(mb);
  const r1 = await pollOnce({ client: client(mb), spool }); assert.equal(r1.dispatched.id, s.id); assert.equal((await loadMessage(mb, s.id)).state, "RUNNING");
  const job = JSON.parse(fs.readFileSync(path.join(spool.jobs, `${s.id}.json`), "utf8")); assert.equal(job.body, "Analysiere bitte X."); assert.equal(job.from, "ari");
  assert.equal((await pollOnce({ client: client(mb), spool })).waiting, s.id);                    // lease valid, runner busy
  fs.writeFileSync(path.join(spool.results, `${s.id}.json`), JSON.stringify({ message_id: s.id, ok: true, result: "Ergebnis: Y" }));
  await pollOnce({ client: client(mb), spool }); const m = await loadMessage(mb, s.id); assert.equal(m.state, "COMPLETED"); assert.equal(m.events.at(-1).result, "Ergebnis: Y");
  assert.equal(m.events.at(-1).by, "codex");
  await transition(mb, { message_id: s.id, state: "VERIFIED", expected_head_sha256: m.head_sha256 }, ctx("data-tunnel-v2", { v: 1 })); assert.equal((await loadMessage(mb, s.id)).state, "VERIFIED");
});
test("crash recovery: expired lease -> BLOCKED -> retry -> bounded (max attempts, then stays BLOCKED for the sender)", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); let t = Date.now();
  await pollOnce({ client: client(mb), spool, now: t });
  for (let i = 0; i < 3; i++) {
    t += 16 * 60_000; await pollOnce({ client: client(mb), spool, now: t }); assert.equal((await loadMessage(mb, s.id)).state, "BLOCKED");
    await pollOnce({ client: client(mb), spool, now: t + 1 }); 
  }
  const st = (await loadMessage(mb, s.id)).state; assert.equal(st, "BLOCKED");                        // gave up after 3 attempts
  const r = await pollOnce({ client: client(mb), spool, now: t + 2 }); assert.equal(r.idle, true);
});
test("runner failure is reported as BLOCKED with reason, never as COMPLETED", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool });
  fs.writeFileSync(path.join(spool.results, `${s.id}.json`), JSON.stringify({ message_id: s.id, ok: false, error: "codex exit 1" }));
  await pollOnce({ client: client(mb), spool }); const m = await loadMessage(mb, s.id); assert.equal(m.state, "BLOCKED"); assert.match(m.events.at(-1).note, /codex exit 1/);
});
test("fail closed: wrong identity (channel not codex) or inbox error -> no action", async () => {
  const { mb, spool } = setup(); await ask(mb);
  const r = await pollOnce({ client: client(mb, "data-claude-epoch-20261106"), spool }); assert.equal(r.error, "inbox_unavailable_or_wrong_identity");
  const r2 = await pollOnce({ client: { inbox: async () => ({ error: { code: "store_missing" } }), propose: async () => { throw new Error("must not be called"); } }, spool }); assert.equal(r2.error, "store_missing");
});
test("budget, one job per poll, oldest first, notices ignored, oversize declined", async () => {
  const { mb, spool } = setup(); const a = await ask(mb, "c-a"); await new Promise((r) => setTimeout(r, 5)); await ask(mb, "c-b");
  await sendMessage(mb, { to: "codex", task_id: "t", correlation_id: "n", kind: "notice", body: "fyi" }, ctx("data-tunnel-v2"));
  const r = await pollOnce({ client: client(mb), spool, opts: { maxJobsPerDay: 1 } }); assert.equal(r.dispatched.id, a.id);
  fs.writeFileSync(path.join(spool.results, `${a.id}.json`), JSON.stringify({ message_id: a.id, ok: true, result: "ok" })); await pollOnce({ client: client(mb), spool, opts: { maxJobsPerDay: 1 } });
  assert.equal((await pollOnce({ client: client(mb), spool, opts: { maxJobsPerDay: 1 } })).budget_exhausted, true);
  const { mb: mb2, spool: sp2 } = setup(); const big = await ask(mb2, "c-big", "x".repeat(15000));
  await pollOnce({ client: client(mb2), spool: sp2, opts: { maxBodyBytes: 100 } }); assert.equal((await loadMessage(mb2, big.id)).state, "DECLINED");
});
test("replayed/forged result file for another message is ignored; refused transition stops the poll", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool });
  fs.writeFileSync(path.join(spool.results, `${s.id}.json`), JSON.stringify({ message_id: "m-" + "0".repeat(32), ok: true, result: "forged" }));
  const r = await pollOnce({ client: client(mb), spool }); assert.equal(r.waiting, s.id); assert.equal((await loadMessage(mb, s.id)).state, "RUNNING");
  const refusing = { ...client(mb), propose: async () => ({ policy_decision: "ESCALATE" }) };
  fs.writeFileSync(path.join(spool.results, `${s.id}.json`), JSON.stringify({ message_id: s.id, ok: true, result: "r" }));
  await assert.rejects(pollOnce({ client: refusing, spool }), /transition_refused/);
});
