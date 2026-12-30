import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { assess, render, parseList, run } from "./orchestrator.mjs";
const now = "2026-12-30T10:00:00.000Z", ago = (h) => new Date(Date.parse(now) - h * 3.6e6).toISOString();
const row = (n, w, s = "x", st = "offen") => `| ${n} | Auftrag ${n} | ${st} | ${w} | ${s} | f |`;
const L = [row("a01", "Claude", "wartet auf Passkey"), row("a02", "Claude und Ari"), row("a03", "frei"), row("a06", "frei (Ari kennt den Anfang)"), row("a07", "frei (nicht Claude)"), row("a09", "frei", "x", "Wirkung belegt")].join("\n");
const work = (w = []) => ({ checked_at: ago(0.1), work: w }), mail = { checked_at: ago(0.1), open: [{ waiting: "ari" }, { waiting: "claude" }, { waiting: "ari" }] };
test("assigns different lines, owner lines are listed and never assigned", () => {
  const r = assess({ list: L, work: work(), mail, now }).report;
  assert.equal(r.assign.claude.nr, "a02"); assert.equal(r.assign.ari.nr, "a06"); assert.deepEqual(r.waiting_for_owner.map((x) => x.nr), ["a01"]); assert.equal(r.open, 5); assert.deepEqual(r.unread, { ari: 2, claude: 1 });
});
test("a running claim keeps its author on it and blocks it for the other; exclusions hold", () => {
  const r = assess({ list: L, work: work([{ key: "a02", author: "claude", state: "running" }, { key: "a06", author: "codex", state: "running" }]), mail, now }).report;
  assert.equal(r.assign.claude.why, "läuft bereits"); assert.equal(r.assign.ari.nr, "a03");
  const o = assess({ list: row("a07", "frei (nicht Claude)"), work: work(), mail, now }).report; assert.equal(o.assign.claude, null); assert.equal(o.assign.ari.nr, "a07");
});
test("an unchanged line ages, a changed one starts again, expired claims are named", () => {
  const m = assess({ list: L, work: work(), mail, now: ago(72) }).memory;
  const r = assess({ list: L.replace("| a03 | Auftrag a03 | offen", "| a03 | Auftrag a03 | gebaut"), work: work([{ key: "a02", author: "ari", state: "expired", until: ago(1) }]), mail, memory: m, now }).report;
  assert.equal(r.lying.find((x) => x.nr === "a06").tage, 3); assert.ok(!r.lying.some((x) => ["a03", "a09"].includes(x.nr))); assert.equal(r.expired[0].author, "ari");
});
test("stale or missing sources and broken lines are said, not hidden", () => {
  const r = assess({ list: L + "\n| a10 | zu | kurz |\n" + row("a03", "frei"), work: { checked_at: ago(2), work: [{ key: "a02", author: "claude", state: "running" }] }, mail: null, now }).report;
  assert.equal(r.warnings.length, 3); assert.notEqual(r.assign.claude.why, "läuft bereits"); assert.equal(assess({ list: "", work: null, mail: null, now }).report.warnings.length, 3);
});
test("run writes report and memory only, and survives a missing list without losing memory", () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "o-")), s = path.join(d, "s"); fs.mkdirSync(path.join(d, "status")); fs.mkdirSync(s); fs.writeFileSync(path.join(d, "ARBEITSLISTE.md"), L);
  run({ exchange: d, state: s, now: ago(48) }); fs.renameSync(path.join(d, "ARBEITSLISTE.md"), path.join(d, "x")); run({ exchange: d, state: s, now: ago(24) }); fs.renameSync(path.join(d, "x"), path.join(d, "ARBEITSLISTE.md"));
  const r = run({ exchange: d, state: s, now }); assert.equal(r.lying[0].tage, 2); assert.deepEqual(fs.readdirSync(path.join(d, "status")).sort(), ["ORCHESTRATOR.md", "orchestrator.json"]);
  const md = fs.readFileSync(path.join(d, "status", "ORCHESTRATOR.md"), "utf8"); assert.match(md, /Keine Äußerung von Sophia selbst/); assert.match(md, /Bleibt liegen/); assert.equal(parseList(fs.readFileSync(path.join(d, "ARBEITSLISTE.md"), "utf8")).rows.length, 6);
});
