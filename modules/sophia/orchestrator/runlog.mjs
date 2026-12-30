// Run log of the hourly Claude run: a run that stops half way must be visible. One JSON line per phase, append only.
// node runlog.mjs start | access <id> server=ok mailbox_read=ok ... | end <id> moved=1 "<short result>"
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
// The run comes every three hours (Johannes, 30.12.2026); missing after one interval plus 15 minutes.
const MIN = 60_000, EVERY_MIN = 180, ID = /^r-\d{8}T\d{6}Z$/;
export function entry([phase, id, ...rest], now = new Date().toISOString()) {
  if (phase === "start") return { at: now, id: `r-${now.replace(/[-:]/g, "").slice(0, 15)}Z`, phase };
  if (!ID.test(id ?? "")) throw new Error("id_missing_or_invalid");
  if (phase === "access") { const a = {}; for (const x of rest) { const m = /^([a-z_]{1,30})=(ok|fail)$/.exec(x); if (!m) throw new Error(`access_invalid: ${x}`); a[m[1]] = m[2]; } if (!Object.keys(a).length) throw new Error("access_empty"); return { at: now, id, phase, access: a }; }
  if (phase === "end") { const m = /^moved=([01])$/.exec(rest[0] ?? ""); if (!m) throw new Error("moved_missing"); return { at: now, id, phase, moved: m[1] === "1", note: String(rest.slice(1).join(" ")).replace(/\s+/g, " ").slice(0, 300) }; }
  throw new Error("phase_invalid");
}
export const parse = (text) => text.split("\n").flatMap((l) => { try { const e = JSON.parse(l); return e && ID.test(e.id) && Number.isFinite(Date.parse(e.at)) ? [e] : []; } catch { return []; } });
/** -> { last, warnings } ; first = when supervision began (no run yet is only a fault after the first hour) */
export function assessRuns(entries, now, first) {
  const t = Date.parse(now), runs = new Map(); for (const e of entries) { const r = runs.get(e.id) ?? { id: e.id }; r[e.phase] = e; runs.set(e.id, r); }
  const all = [...runs.values()].filter((r) => r.start).sort((a, b) => Date.parse(a.start.at) - Date.parse(b.start.at)), last = all.at(-1), w = [];
  const ref = last ? Date.parse(last.start.at) : Date.parse(first ?? now), since = Math.floor((t - ref) / MIN);
  if (since > EVERY_MIN + 15) w.push(last ? `Regelmäßiger Lauf fehlt: letzter Start vor ${since} Minuten` : `Regelmäßiger Lauf hat sich noch nie gemeldet (seit ${since} Minuten)`);
  const broken = all.filter((r) => !r.end && t - Date.parse(r.start.at) > 40 * MIN && t - Date.parse(r.start.at) < 1440 * MIN);
  if (broken.length) w.push(`Lauf abgebrochen (Start ohne Ende, letzte 24 Stunden): ${broken.length}, zuletzt ${broken.at(-1).start.at}`);
  const bad = Object.entries(last?.access?.access ?? {}).filter(([, v]) => v === "fail").map(([k]) => k); if (bad.length) w.push(`Letzter Lauf ohne Zugriff auf: ${bad.join(", ")}`);
  const ended = all.filter((r) => r.end).slice(-3); if (ended.length === 3 && ended.every((r) => !r.end.moved)) w.push("Drei Läufe nacheinander haben nichts weitergebracht");
  return { last: last ? { id: last.id, start: last.start.at, end: last.end?.at ?? null, moved: last.end?.moved ?? null, note: last.end?.note ?? null, access: last.access?.access ?? null } : null, runs_24h: all.filter((r) => t - Date.parse(r.start.at) < 1440 * MIN).length, warnings: w };
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const f = process.env.NYXA_RUNLOG ?? path.join(path.dirname(fileURLToPath(import.meta.url)), "state", "runs.jsonl");
  try { const e = entry(process.argv.slice(2)); fs.appendFileSync(f, JSON.stringify(e) + "\n"); console.log(e.id); } catch (e) { console.error(`RUNLOG_REFUSED ${e.message}`); process.exit(2); }
}
