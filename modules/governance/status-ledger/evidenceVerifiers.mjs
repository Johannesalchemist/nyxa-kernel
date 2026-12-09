// ADR-0006, Codex m-4a4e8a1f + m-c7119c0d HIGH: ledger entries are CLAIMS. Nothing is released on a claim: the release gate reads
// every piece of evidence itself, from its system of record, in that record's real format, and compares it with the ledger.
//   review_message -> agent mailbox on disk, loaded through agentMailboxV1.loadMessage (hash chain + state machine verified):
//                     request to the reviewer, a COMPLETED event BY the reviewer on the reviewer's channel, whose result names the
//                     exact commit and states an explicit `open_high: 0`.
//   receipt_id     -> admin executor receipt file (root-owned dir): grant_id bound, `--verify` step rc 0, its stdout_sha256.
// The CLI (releaseGate.mjs) has fixed source paths: a caller cannot hand it evidence. Lessons: docs/lessons (L-EVIDENCE).
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { verifyChain, stateOf, transition, STATES } from "./statusLedger.mjs";
import { loadMessage } from "../../integration/agent-mailbox/agentMailboxV1.mjs";
export const REVIEWERS = Object.freeze({ codex: "data-codex-worker" });   // principal -> the only channel it may complete reviews on
export const SOURCES = Object.freeze({ mailbox: "/var/lib/nyxa-agent-mailbox", receipts: "/var/lib/nyxa-admin/receipts", bundles: "/var/lib/nyxa-admin/bundles", ledger: "/var/lib/nyxa-status-ledger/ledger.jsonl" });
const no = (why) => ({ ok: false, why });
/** Review protocol (m-b8614b8e HIGH): the REQUEST names one subject and the commit; the reviewer's verdict is exactly one line
 *    open_high[<subject>]: <N> for commit <40-hex>
 * A verdict for another subject, another commit, or a loose `open_high` anywhere in prose never counts. */
export const reviewRequestLines = (subject, commit) => `review_subject: ${subject}\ncommit: ${commit}`;
export function openHighOf(text, subject, commit) {
  const re = new RegExp(`^\\s*open_high\\[${subject.replace(/[^\w.-]/g, "")}\\]:\\s*(\\d+) for commit ${commit}\\s*$`, "gm");
  const m = [...String(text).matchAll(re)]; return m.length === 1 ? Number(m[0][1]) : null;
}
/** Real-format fetchers over the systems of record. */
export function diskSources({ mailbox = SOURCES.mailbox, receipts = SOURCES.receipts, bundles = SOURCES.bundles } = {}) {
  const rootFile = (p) => { try { const st = fs.lstatSync(p); return st.isFile() && st.uid === 0 ? fs.readFileSync(p) : null; } catch { return null; } };
  return {
    fetchMessage: (id) => loadMessage(mailbox, id),
    /** all receipts of this grant (applied AND later denials of the same grant); the verifier picks, never "first file wins" */
    fetchReceipts: async (grant) => {
      if (!/^[0-9a-f-]{36}$/.test(grant ?? "")) return [];
      return fs.readdirSync(receipts).filter((n) => n.includes(`-${grant}-`) && !n.includes("-started-") && n.endsWith(".json"))
        .map((n) => rootFile(path.join(receipts, n))).filter(Boolean).map((b) => { try { return JSON.parse(b.toString("utf8")); } catch { return null; } }).filter(Boolean);
    },
    fetchBundle: async (sha256) => (/^[0-9a-f]{64}$/.test(sha256 ?? "") ? rootFile(path.join(bundles, `${sha256}.sh`)) : null),
  };
}
export async function verifyReview(ev, subject, commit, { fetchMessage }) {
  let m; try { m = await fetchMessage(ev.review_message); } catch { return no("review_unreachable"); }
  if (!m?.message || m.message.id !== ev.review_message) return no("review_not_found");
  const reviewer = m.message.to;
  if (!REVIEWERS[reviewer]) return no("review_not_from_independent_reviewer");
  if (m.message.kind !== "request" || m.message.from === reviewer) return no("review_request_invalid");
  // m-5344f3e5 HIGH: exactly one standalone line of each, compared literally; prose, suffixes or conflicting lines never match
  const body = String(m.message.body ?? "");
  const subs = [...body.matchAll(/^review_subject:(.*)$/gm)].map((x) => x[1]), coms = [...body.matchAll(/^commit:(.*)$/gm)].map((x) => x[1]);
  if (subs.length !== 1 || coms.length !== 1 || subs[0] !== ` ${subject}` || coms[0] !== ` ${commit}`) return no("review_request_not_for_subject_and_commit");
  if (m.state !== "COMPLETED" && m.state !== "VERIFIED") return no(`review_state:${m.state}`);
  const done = m.events.filter((e) => e.state === "COMPLETED").pop();
  if (!done || done.by !== reviewer || done.channel !== REVIEWERS[reviewer]) return no("review_not_completed_by_reviewer");
  const text = String(done.result ?? "");
  if (/BLOCKED_STALE_SNAPSHOT/.test(text)) return no("review_on_stale_snapshot");
  const high = openHighOf(text, subject, commit); if (high === null) return no("review_without_subject_verdict");
  if (high !== 0) return no(`review_open_high:${high}`);
  if (ev.open_high !== high) return no("ledger_claim_differs_from_review");
  return { ok: true, reviewer };
}
export async function verifyReceipt(ev, subject, commit, { fetchReceipts, fetchBundle }) {
  if (ev.receipt_id !== ev.grant_id) return no("receipt_grant_mismatch");
  let all; try { all = await fetchReceipts(ev.grant_id); } catch { return no("receipt_unreachable"); }
  // m-b8614b8e: a later denial with the same grant is ignored; only receipts of THIS bundle that applied count
  const ok = (all ?? []).filter((r) => r?.schema === "nyxa-admin-receipt-v1" && r.grant_id === ev.grant_id && r.bundle_sha256 === ev.bundle_sha256 && r.result?.ok === true);
  if (ok.length === 0) return no("receipt_not_found");
  if (ok.length > 1) return no("receipt_ambiguous");
  const steps = ok[0].result.steps ?? [];
  if (!steps.some((s) => s.mode === "--apply" && s.rc === 0)) return no("receipt_not_applied");
  const v = steps.find((s) => s.mode === "--verify");
  if (!v || v.rc !== 0) return no("receipt_verify_failed");
  if (v.stdout_sha256 !== ev.verify_stdout_sha256) return no("receipt_verify_hash_mismatch");
  // the deployed artifact itself must be bound to this subject and commit
  let b; try { b = await fetchBundle(ev.bundle_sha256); } catch { b = null; }
  if (!b || createHash("sha256").update(b).digest("hex") !== ev.bundle_sha256) return no("bundle_not_found");
  if (bundleIdentity(b) === null) return no("bundle_identity_invalid");
  const id = bundleIdentity(b); if (id.subject !== subject || id.commit !== commit) return no("bundle_not_bound_to_subject_commit");
  return { ok: true };
}
/** m-5344f3e5 HIGH: deployment identity = a FIXED header at the very start of the hashed bundle, made read-only before any other
 * line runs; any other SUBJECT=/COMMIT= assignment or declaration anywhere in the file makes the identity invalid. */
export const IDENTITY_HEADER = (subject, commit) => `#!/bin/bash\n# NYXA-DEPLOY-IDENTITY v1\nreadonly SUBJECT=${subject} COMMIT=${commit}\n`;
export function bundleIdentity(buf) {
  const t = Buffer.isBuffer(buf) ? buf.toString("utf8") : String(buf);
  const m = /^#!\/bin\/bash\n# NYXA-DEPLOY-IDENTITY v1\nreadonly SUBJECT=([A-Za-z0-9._-]{1,64}) COMMIT=([0-9a-f]{40})\n/.exec(t); if (!m) return null;
  if ((t.match(/\b(SUBJECT|COMMIT)\s*=/g) ?? []).length !== 2) return null;   // exactly the two in the header, nowhere else
  return { subject: m[1], commit: m[2] };
}
/** Release gate: chain intact AND replayable through the state machine, commit reached `need`, every claim re-verified at source. */
export async function releaseGate(chain, { subject, commit, need = "INDEPENDENTLY_VERIFIED" }, fetchers) {
  if (!STATES.includes(need)) return no("need_unknown");   // m-5344f3e5 MEDIUM: a typo never weakens the gate
  try { replay(chain); } catch (e) { return no(e.code ?? "chain_invalid"); }
  const cur = stateOf(chain, subject, commit);
  if (!cur || STATES.indexOf(cur) < STATES.indexOf(need)) return no(`state:${cur ?? "none"}`);
  const evs = chain.filter((x) => x.subject === subject && x.commit === commit);
  const iv = evs.filter((e) => e.to === "INDEPENDENTLY_VERIFIED").pop();
  if (!iv) return no("state:no_verification_event");
  const r = await verifyReview(iv.evidence, subject, commit, fetchers); if (!r.ok) return r;
  if (r.reviewer !== iv.actor) return no("ledger_actor_differs_from_reviewer");
  if (need === "PRODUCTION_VALIDATED") { const pv = evs.filter((e) => e.to === "PRODUCTION_VALIDATED").pop(); const q = await verifyReceipt(pv.evidence, subject, commit, fetchers); if (!q.ok) return q; }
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
    if (input.to === "INDEPENDENTLY_VERIFIED") { const r = await verifyReview(input.evidence ?? {}, input.subject, input.commit, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
    if (input.to === "PRODUCTION_VALIDATED") { const r = await verifyReceipt(input.evidence ?? {}, input.subject, input.commit, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
    const next = transition(chain, input); fs.appendFileSync(file, JSON.stringify(next[next.length - 1]) + "\n", { mode: 0o640 }); return next;
  } finally { fs.closeSync(fd); fs.rmSync(lock, { force: true }); }
}
