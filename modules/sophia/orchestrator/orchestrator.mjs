// Sophia as orchestrator, first step: a deterministic check that runs in her existing heartbeat (every 5 min, no model call).
// Reads the shared work list, the claims (work.json) and the open mail; assigns the next free line per agent and names what is left lying.
// Writes only its report and its own memory of when a line last changed. It grants no right, sends nothing and changes no line.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto"; import { fileURLToPath } from "node:url"; import { parse as parseRuns, assessRuns } from "./runlog.mjs";
export const AGENTS = ["claude", "ari"];
const DAY = 86_400_000, sha = (s) => createHash("sha256").update(s).digest("hex").slice(0, 16);
export function parseList(text) {
  const rows = [], bad = [];
  for (const l of text.split("\n")) {
    if (!/^\|\s*[aA]\d+\s*\|/.test(l)) continue;
    const c = l.split("|").slice(1, -1).map((x) => x.trim());
    if (c.length !== 6) { bad.push(c[0]); continue; }
    rows.push({ nr: c[0].toLowerCase(), was: c[1], stufe: c[2], wer: c[3], schritt: c[4], fertig: c[5] });
  }
  const seen = new Set(); for (const r of rows) { if (seen.has(r.nr)) bad.push(r.nr); seen.add(r.nr); }
  return { rows, bad };
}
const done = (r) => /^(wirkung belegt|zurückgestellt|gestrichen|erledigt)/i.test(r.stufe);
// Quoted text talks about a wait, it is none. The name must follow directly, otherwise "wartet auf Ari ... Ja von Johannes" counts as waiting for the owner.
const plain = (r) => r.schritt.replace(/"[^"]*"|„[^“"]*[“"]/g, "");
const waitsOwner = (r) => /wartet auf (den |einen )?(passkey|johannes)\b/i.test(plain(r));
/** the agent whose turn it is ("wartet auf Ari"), or null */
export const waitsAgent = (r) => waitsOwner(r) ? null : /wartet auf (ari|claude|codex|juno)\b/i.exec(plain(r))?.[1].toLowerCase() ?? null;
const waitsReview = (r) => /liegt bei codex/i.test(r.schritt);
const may = (r, a) => { const turn = waitsAgent(r); if (turn) return turn === a; const w = r.wer.toLowerCase(); return w.startsWith("frei") ? !w.includes(`nicht ${a}`) : w.includes(a); };
export function assess({ list, work, mail, memory = {}, runs = null, now }) {
  const { rows, bad } = parseList(list); const t = Date.parse(now); const fresh = (x) => x && t - Date.parse(x.checked_at) < 15 * 60_000 && t >= Date.parse(x.checked_at) - 60_000;
  const next = {}; for (const r of rows) { const h = sha(JSON.stringify(r)); next[r.nr] = memory[r.nr]?.h === h ? memory[r.nr] : { h, since: now }; }
  const open = rows.filter((r) => !done(r)); const claims = fresh(work) ? work.work ?? [] : [];
  const running = new Map(claims.filter((c) => c.state === "running").map((c) => [c.key.toLowerCase(), c]));
  const expired = claims.filter((c) => c.state === "expired").map((c) => ({ key: c.key, author: c.author, until: c.until }));
  const owner = open.filter(waitsOwner), todo = open.filter((r) => !waitsOwner(r) && !waitsReview(r)); const taken = new Set(running.keys()); const assign = {};
  for (const a of AGENTS) {
    const mine = [...running.values()].find((c) => c.author === a && rows.some((r) => r.nr === c.key.toLowerCase()));
    if (mine) { assign[a] = { nr: mine.key.toLowerCase(), why: "läuft bereits" }; continue; }
    const free = todo.filter((r) => !taken.has(r.nr) && may(r, a));
    const r = free.find((x) => waitsAgent(x) === a) ?? free.find((x) => !x.wer.toLowerCase().startsWith("frei")) ?? free.find((x) => x.wer.toLowerCase().includes(a)) ?? free.find((x) => !AGENTS.some((b) => b !== a && new RegExp(`\\(${b}`, "i").test(x.wer)));
    if (r) { taken.add(r.nr); assign[a] = { nr: r.nr, why: waitsAgent(r) === a ? "wartet auf dich" : r.wer.toLowerCase().startsWith("frei") ? "nächste freie Zeile" : "eigene Zeile" }; } else assign[a] = null;
  }
  const lying = open.map((r) => ({ nr: r.nr, was: r.was, wer: r.wer, tage: Math.floor((t - Date.parse(next[r.nr].since)) / DAY) })).filter((x) => x.tage >= 1 && !running.has(x.nr)).sort((x, y) => y.tage - x.tage);
  const count = {}; for (const m of fresh(mail) ? mail.open ?? [] : []) if (AGENTS.includes(m.waiting)) count[m.waiting] = (count[m.waiting] ?? 0) + 1;
  const warn = []; if (!rows.length) warn.push("Arbeitsliste leer oder unlesbar"); if (bad.length) warn.push(`Zeilen nicht lesbar oder doppelt: ${bad.join(", ")}`);
  if (!fresh(work)) warn.push("Arbeitsprotokoll veraltet"); if (!fresh(mail)) warn.push("Mailbox-Übersicht veraltet");
  const hourly = runs === null ? null : assessRuns(runs, now, memory._runs_since ?? now); if (runs !== null) next._runs_since = memory._runs_since ?? now; if (hourly) warn.unshift(...hourly.warnings);
  return { memory: next, report: { schema: "nyxa-orchestrator-report-v1", checked_at: now, by: "Sophia-Herzschlag, feste Regeln, kein Sprachmodell", open: open.length, done: rows.length - open.length,
    assign, hourly_run: hourly, waiting_for_review: open.filter(waitsReview).map((r) => ({ nr: r.nr, was: r.was, schritt: r.schritt })), waiting_for_agent: open.filter(waitsAgent).map((r) => ({ nr: r.nr, was: r.was, agent: waitsAgent(r), schritt: r.schritt })), waiting_for_owner: owner.map((r) => ({ nr: r.nr, was: r.was, schritt: r.schritt })), lying, expired, unread: count, warnings: warn } };
}
export function render(r, rows) {
  const name = (nr) => rows.find((x) => x.nr === nr)?.was ?? "", L = [];
  L.push("# Orchestrierungsbericht", "", `Stand ${r.checked_at} (UTC). Erstellt im Herzschlag von Sophia nach festen Regeln, ohne Sprachmodell. Keine Äußerung von Sophia selbst. Älter als 15 Minuten: nicht verwenden.`, "", `Offen: ${r.open}. Abgeschlossen: ${r.done}.`, "");
  if (r.warnings.length) L.push("## Achtung", ...r.warnings.map((x) => `- ${x}`), "");
  if (r.hourly_run) { const h = r.hourly_run.last; L.push("## Stündlicher Lauf", h ? `- letzter Start ${h.start}, ${h.end ? `Ende ${h.end}, ${h.moved ? "weitergebracht" : "nichts weitergebracht"}: ${h.note}` : "noch kein Ende gemeldet"}` : "- noch keiner gemeldet", `- Läufe in 24 Stunden: ${r.hourly_run.runs_24h}`, ""); }
  L.push("## Zuteilung");
  for (const a of AGENTS) L.push(r.assign[a] ? `- ${a}: ${r.assign[a].nr} ${name(r.assign[a].nr)} (${r.assign[a].why})` : `- ${a}: keine passende Zeile frei`);
  const sec = (t, x, f) => { if (x.length) L.push("", `## ${t}`, ...x.map(f)); };
  sec("Wartet auf Johannes", r.waiting_for_owner, (x) => `- ${x.nr} ${x.was}: ${x.schritt}`);
  sec("Wartet auf Prüfung", r.waiting_for_review, (x) => `- ${x.nr} ${x.was}: ${x.schritt}`);
  sec("Wartet auf einen Agenten", r.waiting_for_agent, (x) => `- ${x.nr} ${x.was} (${x.agent}): ${x.schritt}`);
  sec("Bleibt liegen", r.lying, (x) => `- ${x.nr} ${x.was}: seit ${x.tage} Tag${x.tage === 1 ? "" : "en"} unverändert, zuständig: ${x.wer}`);
  sec("Anmeldung abgelaufen", r.expired, (x) => `- ${x.key} von ${x.author}, bis ${x.until}`);
  sec("Offene Post", Object.entries(r.unread), ([a, n]) => `- ${a}: ${n}`);
  return L.join("\n") + "\n";
}
const readJ = (p) => { try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return null; } };
const put = (p, s) => { const t = `${p}.tmp-${process.pid}`; fs.writeFileSync(t, s, { mode: 0o664 }); fs.renameSync(t, p); };
export function run({ exchange, state, now = new Date().toISOString() }) {
  const status = path.join(exchange, "status"), mem = path.join(state, "orchestrator-memory.json");
  let list = ""; try { list = fs.readFileSync(path.join(exchange, "ARBEITSLISTE.md"), "utf8"); } catch {}
  let runs = []; try { runs = parseRuns(fs.readFileSync(path.join(state, "runs.jsonl"), "utf8")); } catch {}
  // the full mailbox view counts both directions; the shared copy holds the Ari-Claude part, which is all this report needs
  const { memory, report } = assess({ list, work: readJ(path.join(status, "work.json")), mail: readJ(path.join(status, "mailbox-status.json")), memory: readJ(mem) ?? {}, runs, now });
  if (list) put(mem, JSON.stringify(memory)); put(path.join(status, "orchestrator.json"), JSON.stringify(report, null, 1) + "\n"); put(path.join(status, "ORCHESTRATOR.md"), render(report, parseList(list).rows));
  return report;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) { const r = run({ exchange: process.argv[2], state: process.argv[3] }); console.log(JSON.stringify({ orchestrator: "ok", open: r.open, assign: r.assign, waiting: r.waiting_for_owner.length, lying: r.lying.length, warnings: r.warnings })); }
