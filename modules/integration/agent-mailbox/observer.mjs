// Observer (P0-Orchestrierung, Dev/Shadow): eine abgeleitete, rein lesende Sicht aus Mailbox-Alarmen, offener Handoff-Outbox und Fortsetzungen. Kein Body-Text, nur IDs/Zustaende/Zaehler.
// "recommended" nennt naechste Schritte fuer den Besitzer; der Observer fuehrt nichts aus, aendert keinen Mailbox-Zustand und stellt nichts zu.
import { alertsOf } from "./inboxAlerts.mjs"; import { pendingReport } from "./handoffOutbox.mjs"; import { advance } from "./continuations.mjs";
export async function observe({ mailboxDir, who, outboxDir, contDir, lookup }, opts = {}) {
  const [alerts, handoffs, conts] = await Promise.all([alertsOf(mailboxDir, who, opts), pendingReport(outboxDir, opts).catch(() => ({ error: "outbox_unreadable" })), advance(contDir, lookup ?? (async () => null), opts).catch(() => ({ error: "continuations_unreadable" }))]);
  const rec = [];
  if (handoffs?.pending > 0) rec.push({ do: "drain_handoff_outbox", count: handoffs.pending });
  if (handoffs?.conflict > 0) rec.push({ do: "resolve_handoff_conflict_new_correlation_id", count: handoffs.conflict });
  for (const c of Array.isArray(conts) ? conts : []) if (c.status === "READY") rec.push({ do: "continue_after_approval", bundle_sha256: c.bundle_sha256, next_action: c.next_action }); else if (c.status === "EXPIRED") rec.push({ do: "request_new_approval", bundle_sha256: c.bundle_sha256 });
  if (alerts?.level === "critical") rec.push({ do: "attend_critical_mailbox_items", count: alerts.items?.length ?? 0 });
  const level = alerts?.error || handoffs?.error || conts?.error ? "degraded" : rec.length ? (alerts.level === "critical" || handoffs.conflict ? "critical" : "attention") : (alerts.level ?? "none");
  return { who, level, alerts, handoffs: handoffs?.error ? handoffs : { pending: handoffs.pending, delivered: handoffs.delivered, conflict: handoffs.conflict, items: handoffs.items }, continuations: conts, recommended: rec, note: "Nur Sicht; Ausfuehrung liegt beim governten Pfad. QUEUED ist kein Beweis fehlender Abholung." };
}
