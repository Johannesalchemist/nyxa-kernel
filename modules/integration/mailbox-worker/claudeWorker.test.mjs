// Claude worker (P0 2026-12-08): same core as the Codex worker, own identity (channel data-claude-worker -> principal claude,
// actor claude-worker), shadow mode, kill switch, heartbeat lease with hard cap, read-only runner.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { sendMessage, transition, inbox, loadMessage } from "../agent-mailbox/agentMailboxV1.mjs";
import { pollOnce } from "./workerCore.mjs";
import { runOnce, claudeArgs, TOOLS_DENIED, TOOLS_ALLOWED } from "./runner-claude.mjs";
const dirs = []; const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "cw-")); dirs.push(d); return d; }; test.after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));
const MAP = { "data-tunnel-v2": "ari", "data-codex-worker": "codex", "data-claude-epoch-20261106": "claude", "data-claude-worker": "claude" };
const ctx = (channel, proposal = {}) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: new Date().toISOString(), proposal });
const CL = { principal: "claude", actor: "claude-worker", instance: "data-claude-worker", instanceExclusive: false };   // as in worker-claude.mjs
const client = (mb, channel = "data-claude-worker") => ({
  inbox: async (q) => inbox(mb, q, ctx(channel)),
  propose: async (p) => { try { return { policy_decision: "ALLOW", result: await transition(mb, p.payload, ctx(channel, p)) }; } catch (e) { return { policy_decision: "ESCALATE", reason: e.code }; } } });
const setup = () => { const mb = mk(), s = mk(); const spool = { jobs: path.join(s, "jobs"), results: path.join(s, "results") }; fs.mkdirSync(spool.jobs); fs.mkdirSync(spool.results); return { mb, spool, s }; };
// work for the server worker is assigned to its instance explicitly (coordination v1); unassigned claude work is never taken by it
const ask = (mb, c = "c-1", to = "claude") => sendMessage(mb, { to, task_id: "t", correlation_id: c, kind: "request", body: "Pruefe FreeHand.", ...(to === "claude" ? { assignee_instance: "data-claude-worker" } : {}) }, ctx("data-tunnel-v2"));
const job = (spool, id) => JSON.parse(fs.readFileSync(path.join(spool.jobs, `${id}.json`), "utf8"));

test("identity: claude worker picks only messages to claude, transitions carry its own channel", async () => {
  const { mb, spool } = setup(); const toCodex = await ask(mb, "c-x", "codex"); const s = await ask(mb);
  const r = await pollOnce({ client: client(mb), spool, opts: CL }); assert.equal(r.dispatched.id, s.id);
  const m = await loadMessage(mb, s.id); assert.equal(m.state, "RUNNING"); assert.ok(m.events.every((e) => e.by === "claude"));
  assert.equal((await loadMessage(mb, toCodex.id)).state, "QUEUED");
});
test("wrong identity fails closed (codex channel with claude opts)", async () => {
  const { mb, spool } = setup(); await ask(mb); const r = await pollOnce({ client: client(mb, "data-codex-worker"), spool, opts: CL });
  assert.equal(r.error, "inbox_unavailable_or_wrong_identity"); assert.deepEqual(fs.readdirSync(spool.jobs), []);
});
test("shadow mode: plans ACCEPTED/RUNNING but writes nothing (state, spool, budget unchanged)", async () => {
  const { mb, spool } = setup(); const s = await ask(mb);
  const r = await pollOnce({ client: client(mb), spool, opts: { ...CL, shadow: true } });
  assert.deepEqual(r.actions.map((a) => a.decision), ["SHADOW"]); assert.equal((await loadMessage(mb, s.id)).state, "QUEUED"); assert.deepEqual(fs.readdirSync(spool.jobs), []);
});
test("kill switch: existing file stops before any read or write", async () => {
  const { mb, spool, s: base } = setup(); const s = await ask(mb); const ks = path.join(base, "STOP"); fs.writeFileSync(ks, "");
  const r = await pollOnce({ client: { inbox: async () => assert.fail("read after kill"), propose: async () => assert.fail("write after kill") }, spool, opts: { ...CL, killSwitch: ks } });
  assert.equal(r.killed, true); assert.equal((await loadMessage(mb, s.id)).state, "QUEUED");
});
test("heartbeat keeps the lease past leaseMs; stale heartbeat or hard cap expires it (BLOCKED, never a fake COMPLETED)", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); const t0 = Date.now();
  await pollOnce({ client: client(mb), spool, now: t0, opts: CL });
  const hb = path.join(spool.results, `${s.id}.hb`); const touch = (t, nonce = job(spool, s.id).nonce) => { fs.writeFileSync(hb, nonce); fs.utimesSync(hb, new Date(t), new Date(t)); };
  touch(t0 + 20 * 60_000, "stale-nonce-of-an-earlier-attempt");   // Codex M5: a heartbeat of another attempt does not keep this lease
  assert.equal((await pollOnce({ client: client(mb), spool, now: t0 + 16 * 60_000, opts: { ...CL, shadow: true } })).waiting, undefined);
  touch(t0 + 20 * 60_000); assert.equal((await pollOnce({ client: client(mb), spool, now: t0 + 21 * 60_000, opts: CL })).waiting, s.id);   // alive
  assert.equal((await loadMessage(mb, s.id)).state, "RUNNING");
  touch(t0 + 61 * 60_000); await pollOnce({ client: client(mb), spool, now: t0 + 62 * 60_000, opts: CL });   // fresh beat, but > maxLeaseMs
  const m = await loadMessage(mb, s.id); assert.equal(m.state, "BLOCKED"); assert.match(m.events.at(-1).note, /lease expired/); assert.ok(!fs.existsSync(hb));
});
test("idempotency: a second poll while RUNNING does not dispatch twice or consume budget", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool, opts: CL }); const n1 = job(spool, s.id).nonce;
  await pollOnce({ client: client(mb), spool, opts: CL }); assert.equal(job(spool, s.id).nonce, n1);
  const day = new Date().toISOString().slice(0, 10); assert.equal(JSON.parse(fs.readFileSync(path.join(spool.jobs, `.budget-${day}.json`), "utf8")).count, 1);
});
test("budget: exhausted budget accepts nothing", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); const r = await pollOnce({ client: client(mb), spool, opts: { ...CL, maxRunsPerDay: 0 } });
  assert.equal(r.budget_exhausted, true); assert.equal((await loadMessage(mb, s.id)).state, "QUEUED");
});
test("runner: read-only tool surface (no Bash/Edit/Write/Web), nonce-bound result, heartbeat, leak fail-closed, timeout -> failure", async () => {
  const a = claudeArgs("/w"); assert.ok(a.includes("--disallowedTools")); for (const t of ["Bash", "Edit", "Write", "WebFetch"]) assert.ok(TOOLS_DENIED.includes(t));
  assert.deepEqual(TOOLS_ALLOWED, ["Read", "Grep", "Glob"]);
  const { mb, spool, s: base } = setup(); const home = path.join(base, "home"); fs.mkdirSync(path.join(home, ".claude"), { recursive: true });
  fs.writeFileSync(path.join(home, ".claude", ".credentials.json"), JSON.stringify({ claudeAiOauth: { accessToken: "sk-ant-oat01-SECRETSECRETSECRETSECRET" } }));
  const cfg = { jobs: spool.jobs, results: spool.results, home, bin: "x", maxJobs: 3, keep: 12000, timeoutMs: 1000, heartbeatMs: 5 };
  const s1 = await ask(mb, "c-1"); await pollOnce({ client: client(mb), spool, opts: CL });
  let seenHb = false;
  await runOnce(cfg, async (args, input) => { await new Promise((r) => setTimeout(r, 20)); seenHb = fs.existsSync(path.join(spool.results, `${s1.id}.hb`)); assert.match(input, /---- TASK ----/); return { status: 0, stdout: "Befund: ok" }; });
  assert.ok(seenHb); const res = JSON.parse(fs.readFileSync(path.join(spool.results, `${s1.id}.json`), "utf8")); assert.equal(res.ok, true); assert.equal(res.nonce, job(spool, s1.id).nonce);
  await pollOnce({ client: client(mb), spool, opts: CL }); assert.equal((await loadMessage(mb, s1.id)).state, "COMPLETED");
  const s2 = await ask(mb, "c-2"); await pollOnce({ client: client(mb), spool, opts: CL });
  await runOnce(cfg, async () => ({ status: 0, stdout: "token sk-ant-oat01-SECRETSECRETSECRETSECRET" }));
  assert.match(JSON.parse(fs.readFileSync(path.join(spool.results, `${s2.id}.json`), "utf8")).error, /credential material/);
  await pollOnce({ client: client(mb), spool, opts: CL }); const m2 = await loadMessage(mb, s2.id); assert.equal(m2.state, "BLOCKED");
  assert.ok(!JSON.stringify(m2).includes("SECRETSECRET"));
});

// Coordination v1 in the shared worker core + fixed runner working directory (Ari 2026-12-08)
import { spawnRun } from "./runner-claude.mjs";
test("coordination: worker touches only its own instance's messages; unassigned work of a multi-instance principal is skipped", async () => {
  const { pollOnce } = await import("./workerCore.mjs");
  const fsm = await import("node:fs/promises"); const os = await import("node:os"); const p = await import("node:path");
  const root = await fsm.mkdtemp(p.join(os.tmpdir(), "coordw-")); const spool = { jobs: p.join(root, "j"), results: p.join(root, "r") };
  await fsm.mkdir(spool.jobs); await fsm.mkdir(spool.results);
  const ev = (state, channel) => ({ state, channel, by: "claude" });
  const msg = (id, state, events, extra = {}) => ({ state, head_sha256: "h".repeat(64), events, message: { id, kind: "request", body: "b", sent_at: "2026-12-08T12:00:00Z", ...extra } });
  const id = (c) => "m-" + c.repeat(32);
  const lists = { QUEUED: [msg(id("1"), "QUEUED", []), msg(id("2"), "QUEUED", [], { assignee_instance: "data-claude-worker" })],
    ACCEPTED: [msg(id("3"), "ACCEPTED", [ev("ACCEPTED", "data-claude-epoch-20261106")])], RUNNING: [] };
  const writes = [];
  const client = { inbox: async (q) => q.state ? { me: "claude", messages: lists[q.state] } : { me: "claude", messages: [] },
    propose: async (pr) => { writes.push(pr.payload); return { policy_decision: "ALLOW", result: {} }; } };
  const opts = { principal: "claude", actor: "claude-worker", instance: "data-claude-worker", instanceExclusive: false, shadow: true };
  const r = await pollOnce({ client, spool, opts });
  assert.equal(r.not_mine, 2, "unassigned QUEUED + foreign-owned ACCEPTED are skipped");
  assert.deepEqual(r.actions.map((a) => a.id), [id("2")], "only the message assigned to this instance is planned");
  assert.equal(writes.length, 0, "shadow writes nothing");
  const none = await pollOnce({ client, spool, opts: { ...opts, instance: "" } }); assert.equal(none.error, "instance_unconfigured");
  await fsm.rm(root, { recursive: true, force: true });
});
test("runner refuses to start without an absolute working directory", async () => {
  const run = spawnRun("/bin/true");
  for (const cwd of [undefined, "", "relative/dir"]) assert.equal((await run([], "", {}, 1000, cwd)).stderr, "cwd_required");
  assert.equal((await run([], "", { PATH: "/usr/bin:/bin" }, 5000, "/")).status, 0);
});

// Codex review m-643c015a: worker/runner findings
test("Codex H4: shadow and a truncated listing never touch the spool; live cleans a job whose work ended", async () => {
  const { mb, spool } = setup(); const s = await ask(mb); await pollOnce({ client: client(mb), spool, opts: CL });
  const files = () => fs.readdirSync(spool.jobs).concat(fs.readdirSync(spool.results)).sort().join();
  const orphan = path.join(spool.jobs, "m-" + "f".repeat(32) + ".json"); fs.writeFileSync(orphan, "{}"); const before = files();
  await pollOnce({ client: client(mb), spool, opts: { ...CL, shadow: true } }); assert.equal(files(), before, "shadow is read-only");
  const trunc = { ...client(mb), inbox: async (q) => ({ ...(await client(mb).inbox(q)), truncated: true }) };
  await pollOnce({ client: trunc, spool, opts: CL }); assert.ok(fs.existsSync(orphan), "incomplete listing is no proof of termination");
  await pollOnce({ client: client(mb), spool, opts: CL }); assert.ok(!fs.existsSync(orphan), "live with full listing cleans the orphan");
  assert.ok(fs.existsSync(path.join(spool.jobs, `${s.id}.json`)), "the running job is kept");
});
test("Codex M5: a job cancelled between transition and re-read is not dispatched", async () => {
  const { mb, spool } = setup(); const s = await ask(mb);
  let n = 0; const base = client(mb);
  const racing = { ...base, inbox: async (q) => { const r = await base.inbox(q);
    if (q.message_id && ++n === 2) { const h = (await loadMessage(mb, s.id)).head_sha256;
      await transition(mb, { message_id: s.id, state: "CANCELLED", expected_head_sha256: h, note: "sender cancels" }, ctx("data-tunnel-v2", { r: 1 })); return base.inbox(q); }
    return r; } };
  const r = await pollOnce({ client: racing, spool, opts: CL });
  assert.equal(r.dispatch_refused, s.id); assert.ok(!fs.existsSync(path.join(spool.jobs, `${s.id}.json`)));
});
test("Codex H6: a credential marker on stderr never reaches the result; harmless stderr still does", async () => {
  const { mb, spool, s: base } = setup(); const home = path.join(base, "home"); fs.mkdirSync(path.join(home, ".claude"), { recursive: true });
  fs.writeFileSync(path.join(home, ".claude", ".credentials.json"), JSON.stringify({ claudeAiOauth: { accessToken: "sk-ant-oat01-MARKERMARKERMARKERMARKER" } }));
  const cfg = { jobs: spool.jobs, results: spool.results, home, bin: "x", maxJobs: 3, keep: 12000, timeoutMs: 1000, heartbeatMs: 50 };
  const s1 = await ask(mb, "h6a"); await pollOnce({ client: client(mb), spool, opts: CL });
  await runOnce(cfg, async () => ({ status: 1, stdout: "", stderr: "auth failed for sk-ant-oat01-MARKERMARKERMARKERMARKER" }));
  const r1 = fs.readFileSync(path.join(spool.results, `${s1.id}.json`), "utf8"); assert.ok(!r1.includes("MARKER")); assert.match(r1, /credential material detected/);
  const t2 = setup(); const cfg2 = { ...cfg, jobs: t2.spool.jobs, results: t2.spool.results };
  const s2 = await ask(t2.mb, "h6b"); await pollOnce({ client: client(t2.mb), spool: t2.spool, opts: CL });
  await runOnce(cfg2, async () => ({ status: 1, stdout: "", stderr: "rate limited" }));
  assert.match(fs.readFileSync(path.join(t2.spool.results, `${s2.id}.json`), "utf8"), /rate limited/);
});
