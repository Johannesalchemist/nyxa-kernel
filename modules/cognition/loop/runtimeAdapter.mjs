// WP4 (ADR-0003): read-only adapter runtime → research store. Input is the response of the read capability
// `nyxa.experience.recall` (kind "verified_order_experiences"). Only structural fields are kept (no free text, no
// statements, no actor identities beyond the declared role). Idempotent by eventHash. Provenance: Claude Code.
import { append, select } from "./store.mjs";
import { attribute, fromOrderExperience } from "./taxonomy.mjs";
import { recordAttribution, reattribute, latestAttribution } from "./loop.mjs";
const SAFE = (x) => ({ taskId: x.order?.taskId ?? null, testTarget: x.order?.testTarget ?? null, verdict: x.verdict ?? null, classification: x.classification ?? null,
  failedStages: x.failedStages ?? [], gamma: x.governance?.gamma ?? null, execStatus: x.execution?.status ?? null, durationMs: x.execution?.durationMs ?? null, verdictDigest: x.verdictDigest ?? null });
export function ingestRecall(log, resp, { by, at }) {
  if (resp?.kind !== "verified_order_experiences" || !Array.isArray(resp.experiences)) throw Error("not_a_recall_response");
  const seen = new Set(select(log, "episode").map((e) => e.body.eventHash));
  let out = log, added = 0;
  for (const r of [...resp.experiences].reverse()) {
    if (seen.has(r.eventHash)) continue;
    const subject = `rt-${r.eventHash.slice(0, 16)}`;
    out = append(out, { kind: "episode", body: { subject, eventHash: r.eventHash, runtimeSeq: r.seq, occurredAt: r.occurredAt, srmTag: r.srmTag, origin: "nyxa.experience.recall", facts: SAFE(r.experience) }, provenance: { by, at, source: "runtime_read" } });
    const m = fromOrderExperience(r.experience);
    const att = attribute({ subject, outcome: m.outcome, causes: m.causes, at, by, basis: "order_passport_stages" });
    out = recordAttribution(out, att, { by, at });
    // Server-side supersession = later re-evaluation of the same order: re-attribute the superseded episode (append-only).
    const sup = r.experience.supersedes && select(out, "episode", (b) => b.runtimeSeq === r.experience.supersedes.seq)[0]?.body;
    if (sup && latestAttribution(out, sup.subject)) out = reattribute(out, attribute({ subject: sup.subject, outcome: m.outcome, causes: m.causes, at, by, basis: "superseded_by_runtime" }), { reason: `superseded_by:${subject}`, by, at });
    added++;
  }
  return { log: out, added };
}
