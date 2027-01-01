// Finds refusals after which nothing followed. Pure function over audit events of ONE channel; reads, never writes or sends.
import { classify } from "./nextStep.js";
const code = (e) => String(e.details?.code ?? e.details?.reason ?? e.result_status ?? "").replace(/^[A-Z0-9_]+:/, "");
const key = (e) => `${e.tool}|${e.affected_resource ?? ""}`;
export function openDenials(events, { now, quietMs = 30 * 60_000, maxAgeMs = 24 * 3600_000 }) {
  const ev = events.filter((e) => Number.isFinite(Date.parse(e.timestamp))).sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp)), open = new Map();
  for (const e of ev) {
    const t = Date.parse(e.timestamp); if (t > now || now - t > maxAgeMs) continue;
    if (e.result === "blocked" || e.result === "error") {
      const reason = code(e), o = open.get(key(e)); open.set(key(e), { tool: e.tool, resource: e.affected_resource ?? null, reason, kind: classify(reason)[0], since: o?.since ?? e.timestamp, last: e.timestamp, count: (o?.count ?? 0) + 1 });
    } else if (e.result === "allowed" && e.result_status !== "effect_intent_reserved") {
      open.delete(key(e));
      if (e.tool === "nyxa_authority_request") for (const [k, o] of open) if (o.kind === "REQUEST_AUTHORITY") open.delete(k);
    }
  }
  return [...open.values()].filter((o) => now - Date.parse(o.last) >= quietMs);
}
