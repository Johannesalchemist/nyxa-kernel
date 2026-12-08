// NYXA mailbox worker core (dispatch-v1 / dispatch-v1-codex). One poll = one bounded, idempotent step; no model call while idle.
// Privilege split: this poller runs as nyxamcp with its own runtime channel (principal "codex") and talks to NYXA ONLY through the
// governed runtime (inbox read + gamma-governed transitions). It never runs model code: it hands a job (with a random nonce bound to
// the RUNNING head) to a spool; a separate unprivileged unit (codex runner) answers it. Leases, retries, budgets and fail-closed live here.
import { createHash, randomBytes } from "node:crypto";
import * as fsp from "node:fs/promises";
import { constants as C } from "node:fs";
import path from "node:path";
export const DEFAULTS = { principal: "codex", actor: "codex-worker", instance: "data-codex-worker", instanceExclusive: true, shadow: false, killSwitch: null, heartbeatMs: 3 * 60_000, leaseMs: 15 * 60_000, maxLeaseMs: 60 * 60_000, maxAttempts: 3, maxRunsPerDay: 20, maxBodyBytes: 16_000, maxResultJsonBytes: 15_000, maxRefusals: 3 };
const sha = (s) => createHash("sha256").update(s).digest("hex");
const MID = /^m-[0-9a-f]{32}$/;
const jsonBytes = (s) => Buffer.byteLength(JSON.stringify(s));
async function readJson(fs, p, max = 64 * 1024) {
  let fh; try { fh = await fs.open(p, C.O_RDONLY | C.O_NOFOLLOW); } catch (e) { return e.code === "ENOENT" ? null : { __error: e.code ?? "open" }; }
  try { const st = await fh.stat(); if (!st.isFile() || st.size > max) return { __error: "too_large_or_irregular" }; return JSON.parse(await fh.readFile("utf8")); } catch { return { __error: "unparsable" }; } finally { await fh.close(); }
}
async function writeJob(fs, p, obj) {   // replace atomically (rename); the job dir is writable only by the poller
  const tmp = `${p}.tmp-${process.pid}-${randomBytes(4).toString("hex")}`;
  const fh = await fs.open(tmp, C.O_WRONLY | C.O_CREAT | C.O_EXCL | C.O_NOFOLLOW, 0o640);
  try { await fh.writeFile(JSON.stringify(obj) + "\n"); await fh.chmod(0o640); await fh.sync(); } finally { await fh.close(); }
  await fs.rename(tmp, p);
}
/** Cut a result so that its JSON encoding fits, never splitting a code point; the cut is always declared (RT H3, L9). */
export function fitResult(text, maxJson, fullSha) {
  if (jsonBytes(text) <= maxJson) return text;
  const cps = Array.from(text); let lo = 0, hi = cps.length;
  const tail = (n) => `\n[truncated by worker: kept ${n} of ${cps.length} code points; full result sha256 ${fullSha}]`;
  while (lo < hi) { const mid = Math.ceil((lo + hi) / 2); if (jsonBytes(cps.slice(0, mid).join("") + tail(mid)) <= maxJson) lo = mid; else hi = mid - 1; }
  return cps.slice(0, lo).join("") + tail(lo);
}
function proposal(actor, action, payload, runId, statement) {
  return { actor, action, target: "mailbox:/message", scope: "mailbox:/", claims: [{ tag: "FACT", statement, source: "nyxa mailbox worker (dispatch-v1)" }],
    uncertainty: 0.1, requestedCapabilityClass: "I1", estimatedIrreversibility: "I1", provenance: { taskId: "mailbox-worker", runId, requestingIdentity: actor }, payload };
}
/** client: { inbox(query) -> result, propose(proposal) -> {policy_decision, result} }   spool: { jobs, results } dirs. */
export async function pollOnce({ client, spool, now = Date.now(), opts = {}, fs = fsp }) {
  const o = { ...DEFAULTS, ...opts }; const report = { idle: false, actions: [], skipped: [], principal: o.principal, shadow: o.shadow };
  // kill switch: an existing file stops every action before the first read (operator stop without touching units or state)
  if (o.killSwitch && (await fs.lstat(o.killSwitch).then(() => true, () => false))) { report.killed = true; return report; }
  // Only open states matter. Each state is listed separately with the maximum page size, so finished messages (which keep
  // accumulating) can never push open work out of the listing (live finding 2026-12-02: default limit 20, sorted by id).
  const parts = await Promise.all(["QUEUED", "ACCEPTED", "RUNNING", "BLOCKED"].map((state) => client.inbox({ role: "recipient", state, limit: 50 })));
  const bad = parts.find((p) => !p || p.error);
  const ib = bad ?? { me: parts[0].me, messages: parts.flatMap((p) => p.messages ?? []), truncated: parts.some((p) => p.truncated) };
  if (ib.truncated) report.truncated_listing = true;   // > 50 open messages in one state: visible in the journal, oldest still served
  if (!ib || ib.error || ib.me !== o.principal) { report.error = ib?.error?.code ?? "inbox_unavailable_or_wrong_identity"; return report; }   // fail closed
  const refusalFile = (id) => path.join(spool.jobs, `.refused-${id}`);
  const refused = async (id) => Number((await fs.readFile(refusalFile(id), "utf8").catch(() => "0")).trim()) || 0;
  const step = async (m, state, extra, why) => {   // a refused transition never throws: it is counted and the message is skipped (RT H3)
    if (o.shadow) { report.actions.push({ id: m.message.id, state, decision: "SHADOW" }); return null; }   // shadow: plan only, no write
    const r = await client.propose(proposal(o.actor, "nyxa_agent_message_transition", { message_id: m.message.id, state, expected_head_sha256: m.head_sha256, ...extra },
      `${m.message.id}-${state}-${m.events.length + 1}`, `worker: ${why}`));
    report.actions.push({ id: m.message.id, state, decision: r?.policy_decision ?? "none" });
    if (r?.policy_decision === "ALLOW") return r.result;
    await fs.writeFile(refusalFile(m.message.id), String((await refused(m.message.id)) + 1)); return null;
  };
  const clean = async (id) => { for (const f of [path.join(spool.jobs, `${id}.json`), path.join(spool.results, `${id}.json`), path.join(spool.results, `${id}.hb`)]) await fs.rm(f, { force: true }); };
  const day = new Date(now).toISOString().slice(0, 10); const budgetFile = path.join(spool.jobs, `.budget-${day}.json`);
  const budget = await readJson(fs, budgetFile);
  const used = budget === null ? 0 : budget.__error ? Infinity : Number(budget.count) || 0;   // unreadable budget fails closed (RT M5)
  // Coordination v1 (shared): this worker is ONE execution instance (its server-side channel). It touches only messages it owns
  // (it wrote the ACCEPTED event) or QUEUED messages assigned to it. An unassigned QUEUED message is taken only when this instance
  // is the principal's sole execution instance; otherwise responsibility is unclear and the worker fails closed (skips it).
  if (typeof o.instance !== "string" || !o.instance) { report.error = "instance_unconfigured"; return report; }
  const owner = (m) => (m.events ?? []).find((e) => e.state === "ACCEPTED")?.channel ?? null;
  const mine = (m) => m.state === "QUEUED" ? (m.message.assignee_instance ? m.message.assignee_instance === o.instance : o.instanceExclusive === true) : owner(m) === o.instance;
  const dispatch = async (m, attempt) => {
    if (o.shadow) { report.dispatched = { id: m.message.id, attempt, shadow: true }; return false; }
    // Codex M5: re-read state must still be RUNNING and owned by this instance (a cancel in between must not start work)
    if (!m || m.state !== "RUNNING" || !mine(m)) { report.dispatch_refused = m?.message?.id ?? null; return false; }
    if (used >= o.maxRunsPerDay) { report.budget_exhausted = true; return false; }
    await fs.rm(path.join(spool.results, `${m.message.id}.json`), { force: true });
    await writeJob(fs, path.join(spool.jobs, `${m.message.id}.json`), { message_id: m.message.id, nonce: randomBytes(16).toString("hex"), lease_head: m.head_sha256,
      from: m.message.from, task_id: m.message.task_id, body: m.message.body, leased_at: new Date(now).toISOString(), attempt });
    await fs.writeFile(budgetFile, JSON.stringify({ count: used + 1 }));
    report.dispatched = { id: m.message.id, attempt }; return true;
  };
  const listed = (ib.messages ?? []).filter((m) => MID.test(m?.message?.id ?? ""));
  const all = listed.filter(mine); report.not_mine = listed.length - all.length;
  const msgs = [];
  for (const m of all) { if ((await refused(m.message.id)) >= o.maxRefusals) report.skipped.push(m.message.id); else msgs.push(m); }
  // 0) housekeeping: no job may outlive its RUNNING state (cancelled/finished/blocked work never runs - RT H2/M4)
  const running = new Set(msgs.filter((m) => m.state === "RUNNING").map((m) => m.message.id));
  // Codex H4: never in shadow (read-only) and never on an incomplete listing (a missing entry is not proof that work ended)
  if (!o.shadow && !ib.truncated) for (const f of (await fs.readdir(spool.jobs).catch(() => [])).filter((n) => /^m-[0-9a-f]{32}\.json$/.test(n))) if (!running.has(f.slice(0, -5))) await clean(f.slice(0, -5));
  // 1) orphaned lease (crash between ACCEPTED and RUNNING)
  for (const m of msgs.filter((x) => x.state === "ACCEPTED")) {
    const r = await step(m, "RUNNING", {}, "resume orphaned lease"); if (!r) continue;
    const cur = (await client.inbox({ message_id: m.message.id })).messages?.[0]; if (cur) await dispatch(cur, 1); return report;
  }
  // 2) running work: result, rejection by the sender, or lease expiry (at most one message handled per poll)
  for (const m of msgs.filter((x) => x.state === "RUNNING")) {
    const job = await readJson(fs, path.join(spool.jobs, `${m.message.id}.json`));
    if (!job || job.__error || job.lease_head !== m.head_sha256) {        // no job, or the head moved (e.g. sender rejected a result -> new attempt, RT M6)
      const attempts = m.events.filter((e) => e.state === "RUNNING").length;   // every attempt starts with a RUNNING event (worker start, retry or sender rejection)
      if (attempts > o.maxAttempts) { if (await step(m, "BLOCKED", { note: "attempt limit reached" }, "give up")) await clean(m.message.id); return report; }
      await dispatch(m, attempts); return report;
    }
    const res = await readJson(fs, path.join(spool.results, `${m.message.id}.json`));
    if (res && !res.__error && res.message_id === m.message.id && res.nonce === job.nonce) {      // result must answer THIS job (nonce)
      if (res.ok === true && typeof res.result === "string") {
        const fit = fitResult(res.result, o.maxResultJsonBytes, typeof res.result_sha256 === "string" ? res.result_sha256 : sha(res.result));
        if (await step(m, "COMPLETED", { result: fit }, "result from runner")) await clean(m.message.id);
      } else if (await step(m, "BLOCKED", { note: `runner failed: ${String(res.error ?? "unknown").slice(0, 300)}` }, "runner failure")) await clean(m.message.id);
      return report;
    }
    // heartbeat: the runner refreshes <id>.hb while it works; a fresh heartbeat keeps the lease, a stale one lets it expire
    // Codex M5: the heartbeat names the job nonce, so a stale heartbeat of an earlier attempt never extends a new lease
    const hbPath = path.join(spool.results, `${m.message.id}.hb`);
    const hbNonce = (await fs.readFile(hbPath, "utf8").catch(() => "")).trim();
    const hb = hbNonce === job.nonce ? await fs.stat(hbPath).then((st) => st.mtimeMs, () => 0) : 0;
    const alive = hb > Date.parse(job.leased_at) && now - hb <= o.heartbeatMs;
    const age = now - Date.parse(job.leased_at);   // hard cap: a heartbeat never extends a lease beyond maxLeaseMs (timeout)
    if ((!alive && age > o.leaseMs) || age > o.maxLeaseMs) { if (await step(m, "BLOCKED", { note: `lease expired (attempt ${job.attempt})` }, "lease recovery")) await clean(m.message.id); return report; }
    report.waiting = m.message.id; return report;
  }
  for (const m of msgs.filter((x) => x.state === "BLOCKED")) {      // bounded retry
    const attempts = m.events.filter((e) => e.state === "BLOCKED" && e.by === ib.me).length;
    if (attempts >= o.maxAttempts || used >= o.maxRunsPerDay) continue;   // stays BLOCKED: the sender decides (CANCEL)
    const r = await step(m, "RUNNING", {}, `retry ${attempts + 1}`); if (!r) continue;
    const cur = (await client.inbox({ message_id: m.message.id })).messages?.[0]; if (cur) await dispatch(cur, attempts + 1); return report;
  }
  // 3) at most one new request
  const queued = msgs.filter((x) => x.state === "QUEUED" && x.message.kind === "request").sort((a, b) => String(a.message.sent_at).localeCompare(String(b.message.sent_at)));
  if (!queued.length) { report.idle = true; return report; }        // idle: no model invocation
  const m = queued[0];
  if (used >= o.maxRunsPerDay) { report.budget_exhausted = true; return report; }
  if (Buffer.byteLength(m.message.body) > o.maxBodyBytes) { await step(m, "DECLINED", { note: "body exceeds worker limit" }, "too large"); return report; }
  if (!(await step(m, "ACCEPTED", {}, "lease"))) return report;
  const acc = (await client.inbox({ message_id: m.message.id })).messages?.[0]; if (!acc) return report;
  if (!(await step(acc, "RUNNING", {}, "start"))) return report;
  const run = (await client.inbox({ message_id: m.message.id })).messages?.[0]; if (run) await dispatch(run, 1);
  return report;
}
