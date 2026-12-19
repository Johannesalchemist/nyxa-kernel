// Inbox-Alarm: rein lesende, abgeleitete Sicht (ENTWURF, Dev/Shadow, nicht deployt, nicht in inbox/send eingehaengt).
// Siehe INBOX-ALERT-DESIGN.md. Nur IDs, Zustaende, Zaehler, Alter - nie Body/Result/Note-Text, nie task_id.
// Aendert NIE einen Mailbox-Zustand, wirft nie (Fehler => {error}), sieht nur Nachrichten, an denen der Principal beteiligt ist.
import fsp from "node:fs/promises";
import { loadMessage } from "./agentMailboxV1.mjs";

export const DEFAULTS = Object.freeze({ queued_warn_sec: 300, queued_critical_sec: 1800, lease_sec: 900, max_items: 20 });
const WORKING = new Set(["ACCEPTED", "RUNNING"]);
const ID = /^m-[0-9a-f]{32}$/;
const age = (now, iso) => { const t = Date.parse(iso); return Number.isFinite(t) ? Math.max(0, Math.floor((now - t) / 1000)) : null; };

/** @param who principal id (server-derived by the caller) @param opts {now?: ms epoch, fs?, thresholds?} */
export async function alertsOf(dir, who, opts = {}) {
  const fs = opts.fs ?? fsp; const now = opts.now ?? Date.now(); const th = { ...DEFAULTS, ...(opts.thresholds ?? {}) };
  try {
    const counters = { queued_unacknowledged: 0, queued_over_warn: 0, queued_over_critical: 0, working_over_lease: 0, blocked_awaiting_me: 0, blocked_own: 0, completed_awaiting_my_verify: 0, broken: 0 };
    const items = [];
    const push = (kind, id, state, since) => { if (items.length < th.max_items) items.push({ kind, id, state, since_sec: since }); };
    for (const id of (await fs.readdir(dir)).filter((x) => ID.test(x)).sort()) {
      let m;
      try { m = await loadMessage(dir, id, { fs }); }
      catch { counters.broken++; continue; }   // a stranger's unreadable message is not attributable; counted only as anonymous total
      const isRecipient = m.message.to === who, isSender = m.message.from === who; if (!isRecipient && !isSender) continue;
      const last = m.events.length ? m.events[m.events.length - 1].at : m.message.sent_at; const since = age(now, last);
      if (isRecipient && m.state === "QUEUED") {
        const queuedFor = age(now, m.message.sent_at); counters.queued_unacknowledged++;
        if (queuedFor !== null && queuedFor >= th.queued_critical_sec) { counters.queued_over_critical++; push("queued_over_critical", id, m.state, queuedFor); }
        else if (queuedFor !== null && queuedFor >= th.queued_warn_sec) { counters.queued_over_warn++; push("queued_over_warn", id, m.state, queuedFor); }
      } else if (isRecipient && WORKING.has(m.state) && since !== null && since >= th.lease_sec) { counters.working_over_lease++; push("working_over_lease", id, m.state, since); }
      else if (isRecipient && m.state === "BLOCKED") { counters.blocked_own++; push("blocked_own", id, m.state, since); }
      if (isSender && m.state === "BLOCKED") { counters.blocked_awaiting_me++; push("blocked_awaiting_me", id, m.state, since); }
      if (isSender && m.state === "COMPLETED") { counters.completed_awaiting_my_verify++; push("completed_awaiting_my_verify", id, m.state, since); }
    }
    const level = counters.queued_over_critical || counters.working_over_lease || counters.blocked_awaiting_me || counters.blocked_own ? "critical"
      : counters.queued_over_warn || counters.completed_awaiting_my_verify ? "attention" : counters.queued_unacknowledged ? "info" : "none";
    return { principal: who, generated_at_ms: now, level, counters, items, truncated: items.length >= th.max_items,
      note: "Zustand seit X, kein Beweis fehlender Abholung: QUEUED bedeutet nur 'noch nicht quittiert'. Nur Lesen; keine Transition ausgeloest." };
  } catch (e) { return { error: { code: e.code === "ENOENT" ? "store_missing" : e.code ?? "alerts_failed" } }; }
}
