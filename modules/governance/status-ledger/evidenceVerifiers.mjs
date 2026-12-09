// ADR-0006, Codex m-4a4e8a1f HIGH: ledger entries are CLAIMS. Nothing is released on a claim: the release gate re-fetches every
// piece of evidence from its own source and compares it to what the ledger says, with the source as the authority.
//   review_message  -> agent mailbox (sender must be the independent reviewer, body must name the exact commit, open HIGH = 0)
//   receipt_id      -> admin executor receipt (status VERIFIED, bound to grant_id, stdout hash = verify_stdout_sha256)
// Fetchers are injected (MCP toolbox calls in production, fakes in tests); a fetch error is a refusal, never a pass.
// Lessons: docs/lessons (L-STATUS). Provenance: Claude Code, 2026-12-09.
import fs from "node:fs";
import { verifyChain, stateOf, transition } from "./statusLedger.mjs";
export const REVIEWERS = Object.freeze(["codex"]);
const no = (why) => ({ ok: false, why });
/** Open HIGH count from a reviewer body: an explicit `open_high: N` wins; else HIGH finding lines are counted. */
export function openHighOf(body) {
  const m = /open_high"?\s*[:=]\s*(\d+)/i.exec(body); if (m) return Number(m[1]);
  return (body.match(/^\s*(?:[-*\d.)]+\s*)?\[?HIGH\]?\b/gim) ?? []).length;
}
export async function verifyReview(ev, commit, { fetchMessage }) {
  let m; try { m = await fetchMessage(ev.review_message); } catch { return no("review_unreachable"); }
  if (!m || m.message_id !== ev.review_message) return no("review_not_found");
  if (!REVIEWERS.includes(m.from)) return no("review_not_from_independent_reviewer");
  const body = String(m.body ?? "");
  if (!body.includes(commit)) return no("review_not_bound_to_commit");
  if (/BLOCKED_STALE_SNAPSHOT/.test(body)) return no("review_on_stale_snapshot");
  const high = openHighOf(body); if (high !== 0) return no(`review_open_high:${high}`);
  if (ev.open_high !== undefined && ev.open_high !== high) return no("ledger_claim_differs_from_review");
  return { ok: true };
}
export async function verifyReceipt(ev, { fetchReceipt }) {
  let r; try { r = await fetchReceipt(ev.receipt_id); } catch { return no("receipt_unreachable"); }
  if (!r || r.receipt_id !== ev.receipt_id) return no("receipt_not_found");
  if (r.status !== "VERIFIED") return no(`receipt_status:${r.status}`);
  if (r.grant_id !== ev.grant_id) return no("receipt_grant_mismatch");
  if (r.verify_stdout_sha256 !== ev.verify_stdout_sha256) return no("receipt_verify_hash_mismatch");
  return { ok: true };
}
/** Release gate: true only if the chain is intact, the commit reached `need`, and every claim re-verifies at its source. */
export async function releaseGate(chain, { subject, commit, need = "INDEPENDENTLY_VERIFIED" }, fetchers) {
  try { verifyChain(chain); } catch { return no("chain_tampered"); }
  const order = ["REVIEW_COMPLETED", "IMPLEMENTED_TESTED", "INDEPENDENTLY_VERIFIED", "PRODUCTION_VALIDATED"];
  const cur = stateOf(chain, subject, commit);
  if (!cur || order.indexOf(cur) < order.indexOf(need)) return no(`state:${cur ?? "none"}`);
  for (const e of chain.filter((x) => x.subject === subject && x.commit === commit)) {
    if (e.to === "INDEPENDENTLY_VERIFIED" || e.to === "REVIEW_COMPLETED") { const r = await verifyReview(e.evidence, commit, fetchers); if (!r.ok && e.to === "INDEPENDENTLY_VERIFIED") return r; }
    if (e.to === "PRODUCTION_VALIDATED") { const r = await verifyReceipt(e.evidence, fetchers); if (!r.ok) return r; }
  }
  return { ok: true, state: cur };
}
/** Persisted ledger: JSON lines, append-only; every load re-verifies the whole chain. */
export function loadLedger(file) {
  if (!fs.existsSync(file)) return [];
  const chain = fs.readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)); verifyChain(chain); return chain;
}
export async function appendVerified(file, input, fetchers) {
  const chain = loadLedger(file);
  if (input.to === "INDEPENDENTLY_VERIFIED") { const r = await verifyReview(input.evidence ?? {}, input.commit, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
  if (input.to === "PRODUCTION_VALIDATED") { const r = await verifyReceipt(input.evidence ?? {}, fetchers); if (!r.ok) { const e = new Error(r.why); e.code = r.why; throw e; } }
  const next = transition(chain, input); fs.appendFileSync(file, JSON.stringify(next[next.length - 1]) + "\n", { mode: 0o640 }); return next;
}
