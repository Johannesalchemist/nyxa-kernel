// NYXA mailbox worker core (dispatch-v1 / dispatch-v1-codex). One poll = one bounded, idempotent step; no model call while idle.
// Privilege split: this poller runs as nyxamcp with its own runtime channel (principal "codex") and talks to NYXA ONLY through the
// governed runtime (inbox read + gamma-governed transitions). It never runs model code itself: it hands a job to a spool directory;
// a separate unprivileged unit (codex runner) answers it. Leases, retries, budgets and fail-closed behaviour live here.
import { createHash } from "node:crypto";
import * as fsp from "node:fs/promises";
import { constants as C } from "node:fs";
import path from "node:path";
export const DEFAULTS = { leaseMs: 15 * 60_000, maxAttempts: 3, maxJobsPerDay: 20, maxBodyBytes: 16_000, maxResultBytes: 15_000 };
const sha = (s) => createHash("sha256").update(s).digest("hex");
const MID = /^m-[0-9a-f]{32}$/;

async function readJson(fs, p) { try { const fh = await fs.open(p, C.O_RDONLY | C.O_NOFOLLOW); try { return JSON.parse(await fh.readFile("utf8")); } finally { await fh.close(); } } catch { return null; } }
async function writeCreateOnly(fs, p, obj) {
  const tmp = `${p}.tmp-${process.pid}-${Date.now()}`;
  const fh = await fs.open(tmp, C.O_WRONLY | C.O_CREAT | C.O_EXCL | C.O_NOFOLLOW, 0o640);
  try { await fh.writeFile(JSON.stringify(obj) + "\n"); await fh.sync(); } finally { await fh.close(); }
  try { await fs.link(tmp, p); return true; } catch (e) { if (e.code === "EEXIST") return false; throw e; } finally { await fs.unlink(tmp).catch(() => undefined); }
}
function proposal(action, payload, runId, statement) {
  return { actor: "codex-worker", action, target: "mailbox:/message", scope: "mailbox:/", claims: [{ tag: "FACT", statement, source: "nyxa mailbox worker (dispatch-v1)" }],
    uncertainty: 0.1, requestedCapabilityClass: "I1", estimatedIrreversibility: "I1", provenance: { taskId: "mailbox-worker", runId, requestingIdentity: "codex-worker" }, payload };
}
/** client: { inbox(query) -> result, propose(proposal) -> {policy_decision, result} }   spool: { jobs, results } dirs. */
export async function pollOnce({ client, spool, now = Date.now(), opts = {}, fs = fsp, log = () => {} }) {
  const o = { ...DEFAULTS, ...opts }; const report = { idle: false, actions: [] };
  const ib = await client.inbox({ role: "recipient" });
  if (!ib || ib.error || ib.me !== (o.principal ?? "codex")) { report.error = ib?.error?.code ?? "inbox_unavailable_or_wrong_identity"; return report; }   // fail closed
  const step = async (m, state, extra, why) => {
    const r = await client.propose(proposal("nyxa_agent_message_transition", { message_id: m.message.id, state, expected_head_sha256: m.head_sha256, ...extra },
      `${m.message.id}-${state}-${m.events.length + 1}`, `worker: ${why}`));
    report.actions.push({ id: m.message.id, state, decision: r?.policy_decision ?? "none" });
    if (r?.policy_decision !== "ALLOW") throw Object.assign(new Error("transition_refused"), { code: "transition_refused" });
    return r.result;
  };
  const msgs = (ib.messages ?? []).filter((m) => MID.test(m?.message?.id ?? ""));
  // 1) finish or recover leased work (at most one message per poll)
  for (const m of msgs.filter((x) => x.state === "RUNNING")) {
    const res = await readJson(fs, path.join(spool.results, `${m.message.id}.json`));
    if (res && res.message_id === m.message.id && (res.ok === false || typeof res.result === "string")) {
      const text = typeof res.result !== "string" ? "" : Buffer.byteLength(res.result) > o.maxResultBytes ? res.result.slice(0, 4000) + `\n[truncated by worker: ${Buffer.byteLength(res.result)} bytes, full result sha256 ${sha(res.result)}]` : res.result;
      if (res.ok === true && typeof res.result === "string") await step(m, "COMPLETED", { result: text }, "result from runner");
      else await step(m, "BLOCKED", { note: `runner failed: ${String(res.error ?? "unknown").slice(0, 300)}` }, "runner failure");
      return report;
    }
    const lease = await readJson(fs, path.join(spool.jobs, `${m.message.id}.json`));
    if (!lease || now - Date.parse(lease.leased_at) > o.leaseMs) {
      await step(m, "BLOCKED", { note: `lease expired or job missing (attempt ${lease?.attempt ?? 0})` }, "lease recovery");
      return report;
    }
    report.waiting = m.message.id; return report;      // runner still has a valid lease
  }
  for (const m of msgs.filter((x) => x.state === "BLOCKED")) {      // retry after a failed/expired attempt, bounded
    const attempts = m.events.filter((e) => e.state === "BLOCKED" && e.by === ib.me).length;
    if (attempts >= o.maxAttempts) continue;                          // stays BLOCKED: sender decides (CANCEL) - no endless loop
    await fs.rm(path.join(spool.results, `${m.message.id}.json`), { force: true });
    await fs.rm(path.join(spool.jobs, `${m.message.id}.json`), { force: true });
    await step(m, "RUNNING", {}, `retry ${attempts + 1}`);
    await writeCreateOnly(fs, path.join(spool.jobs, `${m.message.id}.json`), { message_id: m.message.id, from: m.message.from, task_id: m.message.task_id, body: m.message.body, leased_at: new Date(now).toISOString(), attempt: attempts + 1 });
    return report;
  }
  // 2) take at most one new request (budgeted)
  const queued = msgs.filter((x) => x.state === "QUEUED" && x.message.kind === "request").sort((a, b) => String(a.message.sent_at).localeCompare(String(b.message.sent_at)));
  if (!queued.length) { report.idle = true; return report; }        // idle: no model invocation
  const m = queued[0];
  const day = new Date(now).toISOString().slice(0, 10); const budgetFile = path.join(spool.jobs, `.budget-${day}.json`);
  const used = (await readJson(fs, budgetFile))?.count ?? 0;
  if (used >= o.maxJobsPerDay) { report.budget_exhausted = true; return report; }
  if (Buffer.byteLength(m.message.body) > o.maxBodyBytes) { await step(m, "DECLINED", { note: "body exceeds worker limit" }, "too large"); return report; }
  await step(m, "ACCEPTED", {}, "lease");
  const acc = (await client.inbox({ message_id: m.message.id })).messages?.[0];
  if (!acc) throw Object.assign(new Error("lost_message"), { code: "lost_message" });
  await step(acc, "RUNNING", {}, "start");
  const created = await writeCreateOnly(fs, path.join(spool.jobs, `${m.message.id}.json`), { message_id: m.message.id, from: m.message.from, task_id: m.message.task_id, body: m.message.body, leased_at: new Date(now).toISOString(), attempt: 1 });
  await fs.writeFile(budgetFile, JSON.stringify({ count: used + 1 }));
  report.dispatched = { id: m.message.id, created };
  return report;
}
