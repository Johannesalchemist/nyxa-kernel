// ADR-0006, Codex m-4a4e8a1f + m-c7119c0d HIGH: ledger entries are CLAIMS. Nothing is released on a claim: the release gate reads
// every piece of evidence itself, from its system of record, in that record's real format, and compares it with the ledger.
//   review_message -> agent mailbox on disk, loaded through agentMailboxV1.loadMessage (hash chain + state machine verified):
//                     request to the reviewer, a COMPLETED event BY the reviewer on the reviewer's channel, whose result names the
//                     exact commit and states an explicit `open_high: 0`.
//   receipt_id     -> admin executor receipt file (root-owned dir): grant_id bound, `--verify` step rc 0, its stdout_sha256.
// The CLI (releaseGate.mjs) has fixed source paths: a caller cannot hand it evidence. Lessons: docs/lessons (L-EVIDENCE).
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path";
import { verifyChain, stateOf, transition, STATES } from "./statusLedger.mjs";
import { loadMessage } from "../../integration/agent-mailbox/agentMailboxV1.mjs";
export const REVIEWERS = Object.freeze({ codex: "data-codex-worker" });   // principal -> the only channel it may complete reviews on
export const SOURCES = Object.freeze({ mailbox: "/var/lib/nyxa-agent-mailbox", receipts: "/var/lib/nyxa-admin/receipts", ledger: "/var/lib/nyxa-status-ledger/ledger.jsonl" });
const no = (why) => ({ ok: false, why });
/** Only an explicit `open_high: N` counts; no explicit verdict = not a completed verification. */
export function openHighOf(text) { const m = [...String(text).matchAll(/open_high"?\s*[:=]\s*`?(\d+)/gi)]; return m.length === 1 ? Number(m[0][1]) : null; }

/** Real-format fetchers over the systems of record. */
export function diskSources({ mailbox = SOURCES.mailbox, receipts = SOURCES.receipts } = {}) {
  return {
    fetchMessage: (id) => loadMessage(mailbox, id),
    fetchReceipt: async (id) => {
      if (!/^[0-9a-f-]{36}$/.test(id ?? "")) return null;
      const hits = fs.readdirSync(receipts).filter((n) => n.includes(`-${id}-`) && !n.includes("-started-") && n.endsWith(".json"));
      if (hits.length !== 1) return null;
      const p = path.join(receipts, hits[0]); const st = fs.lstatSync(p); if (!st.isFile() || st.uid !== 0) return null;
      return JSON.parse(fs.readFileSync(p, "utf8"));
    },
  };
}
export async function verifyReview(ev, commit, { fetchMessage }) {
  let m; try { m = await fetchMessage(ev.review_message); } catch { return no("review_unreachable"); }
  if (!m?.message || m.message.id !== ev.review_message) return no("review_not_found");
  const reviewer = m.message.to;
  if (!REVIEWERS[reviewer]) return no("review_not_from_independent_reviewer");
  if (m.state !== "COMPLETED" && m.state !== "VERIFIED") return no(`review_state:${m.state}`);
  const done = m.events.filter((e) => e.state === "COMPLETED").pop();
  if (!done || done.by !== reviewer || done.channel !== REVIEWERS[reviewer]) return no("review_not_completed_by_reviewer");
  const text = String(done.result ?? "");
  if (!text.includes(commit)) return no("review_not_bound_to_commit");
  if (/BLOCKED_STALE_SNAPSHOT/.test(text)) return no("review_on_stale_snapshot");
  const high = openHighOf(text); if (high === null) return no("review_without_explicit_open_high");
  if (high !== 0) return no(`review_open_high:${high}`);
  if (ev.open_high !== high) return no("ledger_claim_differs_from_review");
  return { ok: true, reviewer };
}
export async function verifyReceipt(ev, { fetchReceipt }) {
  let r; try { r = await fetchReceipt(ev.receipt_id); } catch { return no("receipt_unreachable"); }
  if (!r || r.schema !== "nyxa-admin-receipt-v1") return no("receipt_not_found");
  if (r.grant_id !== ev.grant_id || r.grant_id !== ev.receipt_id) return no("receipt_grant_mismatch");
  if (r.result?.ok !== true) return no("receipt_not_ok");
  const v = (r.result.steps ?? []).find((s) => s.mode === "--verify");
  if (!v || v.rc !== 0) return no("receipt_verify_failed");
  if (v.stdout_sha256 !== ev.verify_stdout_sha256) return no("receipt_verify_hash_mismatch");
  return { ok: true };
}
/** Release gate: chain intact AND replayable through the state machine, commit reached `need`, every claim re-verified at source. */
export async function releaseGate(chain, { subject, commit, need = "INDEPENDENTLY_VERIFIED" }, fetchers) {
  try { replay(chain); } catch (e) { return no(e.code ?? "chain_invalid"); }
  const cur = stateOf(chain, subject, commit);
  if (!cur || STATES.indexOf(cur) < STATES.indexOf(need)) return no(`state:${cur ?? "none"}`);
  const evs = chain.filter((x) => x.subject === subject && x.commit === commit);
  const iv = evs.filter((e) => e.to === "INDEPENDENTLY_VERIFIED").pop();
  if (!iv) return no("state:no_verification_event");
  const r = await verifyReview(iv.evidence, commit, fetchers); if (!r.ok) return r;
  if (r.reviewer !== iv.actor) return no("ledger_actor_differs_from_reviewer");
  if (need === "PRODUCTION_VALIDATED") { const pv = evs.filter((e) => e.to === "PRODUCTION_VALIDATED").pop(); const q = await verifyReceipt(pv.evidence, fetchers); if (!q.ok) return q; }
  return { ok: true, state: cur };
}
/** Rebuild the chain event by event through transition(): hash links AND every state-machine rule must hold. */
export function replay(chain) {
  verifyChain(chain); let re = [];
  for (const e of chain) {
    re = transition(re, { subject: e.subject, commit: e.commit, to: e.to, actor: e.actor, channel: e.channel, evidence: e.evidence, at: e.at });
    if (re[re.length - 1].event_sha256 !== e.event_sha256) { const x = new Error("chain_replay_mismatch"); x.code = "chain_replay_mismatch"; throw x; }
  }
  return true;
}
export function loadLedger(file) {
  if (!fs.existsSync(file)) return [];
  const chain = fs.readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)); replay(chain); return chain;
}
/** Append under an exclusive lock (O_EXCL lock file): the head is read and extended atomically w.r.t. other writers. */
export async function appendVerified(file, input, fetchers, { lockWaitMs = 5000 } = {}) {
  const lock = `${file}.lock`; const t0 = Date.now(); let fd;
  for (;;) { try { fd = fs.openSync(lock, "wx", 0o600); break; } catch (e) { if (e.code !== "EEXIST" || Date.now() - t0 > lockWaitMs) { const x = new Error("ledger_locked"); x.code = "ledger_locked"; throw x; } await new Promise((r) => setTimeout(r, 20)); } }
  try {
    const chain = loadLedger(file);
    if (input.to === "INDEPENDENTLY_VERIFIED") { const r = await verifyReview(input.evidence ?? {}, input.commit, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
    if (input.to === "PRODUCTION_VALIDATED") { const r = await verifyReceipt(input.evidence ?? {}, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
    const next = transition(chain, input); fs.appendFileSync(file, JSON.stringify(next[next.length - 1]) + "\n", { mode: 0o640 }); return next;
  } finally { fs.closeSync(fd); fs.rmSync(lock, { force: true }); }
}
