import test from "node:test"; import assert from "node:assert/strict"; import { entry, parse, assessRuns } from "./runlog.mjs"; import { assess } from "./orchestrator.mjs";
const now = "2026-12-30T12:00:00.000Z", ago = (m) => new Date(Date.parse(now) - m * 60000).toISOString();
const go = (m, moved, access) => { const s = entry(["start"], ago(m)); return [s, ...(access ? [entry(["access", s.id, ...access], ago(m - 1))] : []), ...(moved === undefined ? [] : [entry(["end", s.id, `moved=${moved}`, "x"], ago(m - 5))])]; };
test("a healthy run gives no warning", () => { const r = assessRuns([...go(90, 1), ...go(30, 1, ["server=ok"])], now); assert.deepEqual(r.warnings, []); assert.equal(r.last.moved, true); assert.equal(r.runs_24h, 2); });
test("missing, never started, aborted, no access, nothing moved are all named", () => {
  assert.match(assessRuns(go(200, 1), now).warnings[0], /fehlt/); assert.deepEqual(assessRuns(go(185, 1), now).warnings, []); assert.match(assessRuns([], now, ago(200)).warnings[0], /noch nie/); assert.deepEqual(assessRuns([], now, ago(10)).warnings, []);
  assert.match(assessRuns(go(50), now).warnings[0], /abgebrochen/); assert.deepEqual(assessRuns(go(20), now).warnings, []);
  assert.match(assessRuns(go(20, 0, ["server=ok", "mailbox_write=fail"]), now).warnings[0], /mailbox_write/);
  assert.match(assessRuns([...go(150, 0), ...go(90, 0), ...go(30, 0)], now).warnings[0], /Drei Läufe/);
});
test("bad input is refused, broken lines are skipped", () => { for (const a of [["x"], ["end", "r-1", "moved=1"], ["access", "r-20261230T100000Z", "a=maybe"], ["end", "r-20261230T100000Z", "done"]]) assert.throws(() => entry(a)); assert.equal(parse('{"id":1}\nx\n' + JSON.stringify(go(5)[0])).length, 1); });
test("the report carries run warnings first, and lines under review are not assigned", () => {
  const r = assess({ list: "| a01 | W | gebaut | Claude | Prüfung liegt bei Codex | f |\n| a03 | X | offen | Claude | y | f |", work: null, mail: null, runs: go(200, 1), now }).report;
  assert.match(r.warnings[0], /fehlt/); assert.equal(r.assign.claude.nr, "a03"); assert.equal(r.waiting_for_review[0].nr, "a01");
});
