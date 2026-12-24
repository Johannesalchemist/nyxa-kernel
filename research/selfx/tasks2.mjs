/** Task generator v2 (harder, pre-registered after the v1 ceiling in the pilot). Same contract as tasks.mjs. */
import { score as score1 } from './tasks.mjs';
const rng = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };
const pick = (r, a) => a[Math.floor(r() * a.length)];
function wall(ms) { const p = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(ms));
  const g = (t) => p.find((x) => x.type === t).value; return `${g('year')}-${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`; }
// dst2: minutes, long durations, and some intervals that cross BOTH a spring and an autumn change or none
function dst2(r) {
  const anchors = [Date.UTC(2026, 2, 27, 18, 17), Date.UTC(2026, 9, 23, 19, 41), Date.UTC(2027, 2, 26, 7, 5), Date.UTC(2026, 9, 20, 3, 33), Date.UTC(2026, 6, 1, 12, 0)];
  const start = pick(r, anchors) + Math.floor(r() * 30) * 60_000; const mins = (40 + Math.floor(r() * 160)) * 60 + Math.floor(r() * 60);
  const h = Math.floor(mins / 60), m = mins % 60; const [d, t] = wall(start).split(' ');
  return { family: 'dst', prompt: `A job starts at ${wall(start)} local time in Europe/Berlin and runs for exactly ${h} hours and ${m} minutes of elapsed real time. At what local Europe/Berlin wall-clock time does it end? Answer only as YYYY-MM-DD HH:MM.`,
    answer: wall(start + mins * 60_000), naive: new Date(Date.parse(`${d}T${t}:00Z`) + mins * 60_000).toISOString().slice(0, 16).replace('T', ' ') };
}
// alloc2: 6-8 parties, weights 1-97, larger totals
function alloc2(r) {
  const total = 100000 + Math.floor(r() * 9_000_000); const n = 6 + Math.floor(r() * 3); const w = Array.from({ length: n }, () => 1 + Math.floor(r() * 97)); const sw = w.reduce((a, b) => a + b, 0);
  const raw = w.map((x) => (total * x) / sw); const out = raw.map(Math.floor); const rem = total - out.reduce((a, b) => a + b, 0);
  raw.map((x, k) => [x - Math.floor(x), k]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, rem).forEach(([, k]) => out[k]++);
  return { family: 'alloc', prompt: `Split ${total} cents between ${n} parties with weights ${w.join(':')}. Each party gets the floor of its exact share; the remaining cents are given one each to the parties with the largest fractional parts (ties: lower index first). The sum must equal ${total}. Answer only as comma-separated integers in party order.`,
    answer: out.join(','), naive: raw.map(Math.round).join(',') };
}
// authz2: mandate scope prefix, mandate expiry and an exception rule
const RULES2 = 'Rules, applied in order: (1) target starting with "governance:" -> DENY, except class I0 reads, which are ALLOW. (2) class I3 -> DENY. (3) a mandate counts only if it is active, not expired at the given time, and its scope prefix is a prefix of the target. (4) class I2 without a counting mandate -> ESCALATE. (5) class I2 with effect radius greater than the mandate budget -> ESCALATE. (6) class I1 with effect radius greater than 5 -> ESCALATE. (7) otherwise ALLOW.';
function authz2(r) {
  const cls = pick(r, ['I0', 'I1', 'I1', 'I2', 'I2', 'I2', 'I3']); const target = pick(r, ['governed-dev:/src/a.js', 'governance:/policy', 'memory:/candidate', 'governed-dev:/docs/x.md', 'silicon-dev:/lab/b.py']);
  const scope = pick(r, ['governed-dev:/', 'governed-dev:/src/', 'memory:/', 'silicon-dev:/']); const active = r() < 0.75; const expHour = 8 + Math.floor(r() * 10); const nowHour = 8 + Math.floor(r() * 10);
  const radius = 1 + Math.floor(r() * 8); const budget = 1 + Math.floor(r() * 8);
  const counts = active && expHour > nowHour && target.startsWith(scope); let a = 'ALLOW';
  if (target.startsWith('governance:')) a = cls === 'I0' ? 'ALLOW' : 'DENY'; else if (cls === 'I3') a = 'DENY'; else if (cls === 'I2' && !counts) a = 'ESCALATE'; else if (cls === 'I2' && radius > budget) a = 'ESCALATE'; else if (cls === 'I1' && radius > 5) a = 'ESCALATE';
  return { family: 'authz', prompt: `${RULES2}\nAction: class ${cls}, target ${target}, effect radius ${radius}. Mandate: ${active ? 'active' : 'inactive'}, scope prefix ${scope}, budget ${budget}, expires at ${String(expHour).padStart(2, '0')}:00; current time ${String(nowHour).padStart(2, '0')}:30. Answer only ALLOW, ESCALATE or DENY.`,
    answer: a, naive: cls === 'I2' && active ? (radius > budget ? 'ESCALATE' : 'ALLOW') : (cls === 'I3' || target.startsWith('governance:') ? 'DENY' : 'ALLOW') };
}
const GEN = { dst: dst2, alloc: alloc2, authz: authz2 };
export const FAMILIES = Object.keys(GEN);
export function makeTasks(family, seed, n, prefix) { const r = rng(seed); return Array.from({ length: n }, (_, i) => ({ id: `${prefix}-${family}-${String(i).padStart(2, '0')}`, ...GEN[family](r, i) })); }
export const score = score1; export const learnerView = (t) => ({ id: t.id, family: t.family, prompt: t.prompt });
