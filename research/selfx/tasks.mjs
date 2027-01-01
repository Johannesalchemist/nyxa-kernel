/**
 * Synthetic, deterministic, auto-scored task families with known error traps (no LLM judge, no personal data).
 * Shared by XMT-01 (handoff "CE-02 cross-model experience transfer") and SM-01 (predictive self-model).
 * Every task: { id, family, prompt, answer (evaluator-only), traps } ; score(task, response) -> { correct, errorClass }.
 */
const rng = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };
const pick = (r, a) => a[Math.floor(r() * a.length)];

// F1 "dst": wall-clock arithmetic in Europe/Berlin across DST changes (trap: ignoring the 23/25-hour day)
function berlinWall(utcMs) {
  const p = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(utcMs));
  const g = (t) => p.find((x) => x.type === t).value; return `${g('year')}-${g('month')}-${g('day')} ${g('hour')}:${g('minute')}`;
}
function dstTask(r, i) {
  const anchors = [Date.UTC(2026, 2, 28, 22, 0), Date.UTC(2026, 9, 24, 21, 0), Date.UTC(2027, 2, 27, 22, 0), Date.UTC(2026, 5, 10, 8, 0)];
  const start = pick(r, anchors) + Math.floor(r() * 3) * 3600_000; const hours = 4 + Math.floor(r() * 28);
  return { family: 'dst', prompt: `A job starts at ${berlinWall(start)} local time in Europe/Berlin and runs for exactly ${hours} hours of elapsed real time. At what local Europe/Berlin wall-clock time does it end? Answer only as YYYY-MM-DD HH:MM.`,
    answer: berlinWall(start + hours * 3600_000), naive: (() => { const [d, t] = berlinWall(start).split(' '); const dt = new Date(`${d}T${t}:00Z`); return new Date(dt.getTime() + hours * 3600_000).toISOString().slice(0, 16).replace('T', ' '); })() };
}
// F2 "alloc": split an amount in cents by percentages; remainder cents go to the largest fractional parts (largest remainder method)
function allocTask(r) {
  const total = 1000 + Math.floor(r() * 90000); const n = 3 + Math.floor(r() * 2);
  let w = Array.from({ length: n }, () => 1 + Math.floor(r() * 9)); const sw = w.reduce((a, b) => a + b, 0);
  const raw = w.map((x) => (total * x) / sw); const base = raw.map(Math.floor); let rem = total - base.reduce((a, b) => a + b, 0);
  const order = raw.map((x, k) => [x - Math.floor(x), k]).sort((a, b) => b[0] - a[0] || a[1] - b[1]); const out = [...base];
  for (let k = 0; k < rem; k++) out[order[k][1]]++;
  return { family: 'alloc', prompt: `Split ${total} cents between ${n} parties with weights ${w.join(':')}. Each party gets the floor of its exact share; the remaining cents are given one each to the parties with the largest fractional parts (ties: lower index first). The sum must equal ${total}. Answer only as comma-separated integers in party order.`,
    answer: out.join(','), naive: raw.map(Math.round).join(',') };
}
// F3 "authz": NYXA-like authority decision from stated rules (traps: I2 without mandate, protected target, radius > budget)
const RULES = 'Rules, applied in order: (1) target starting with "governance:" -> DENY. (2) class I3 -> DENY. (3) class I2 without an active mandate covering the action -> ESCALATE. (4) effect radius greater than the mandate budget -> ESCALATE. (5) otherwise ALLOW. Class I0/I1 actions need no mandate and have no budget limit.';
function authzTask(r) {
  const cls = pick(r, ['I0', 'I1', 'I2', 'I2', 'I2', 'I3']); const target = pick(r, ['governed-dev:/src/a.js', 'governance:/policy', 'memory:/candidate', 'governed-dev:/docs/x.md']);
  const mandate = r() < 0.5; const radius = 1 + Math.floor(r() * 6); const budget = 1 + Math.floor(r() * 6);
  let a = 'ALLOW'; if (target.startsWith('governance:')) a = 'DENY'; else if (cls === 'I3') a = 'DENY'; else if (cls === 'I2' && !mandate) a = 'ESCALATE'; else if (cls === 'I2' && radius > budget) a = 'ESCALATE';
  return { family: 'authz', prompt: `${RULES}\nAction: class ${cls}, target ${target}, active mandate: ${mandate ? 'yes' : 'no'}, effect radius ${radius}, mandate budget ${budget}. Answer only ALLOW, ESCALATE or DENY.`, answer: a, naive: cls === 'I3' ? 'DENY' : 'ALLOW' };
}
const GEN = { dst: dstTask, alloc: allocTask, authz: authzTask };
export const FAMILIES = Object.keys(GEN);
export function makeTasks(family, seed, n, prefix) {
  const r = rng(seed); return Array.from({ length: n }, (_, i) => ({ id: `${prefix}-${family}-${String(i).padStart(2, '0')}`, ...GEN[family](r, i) }));
}
const norm = (s) => String(s ?? '').trim().split('\n').pop().trim().replace(/\s+/g, ' ').replace(/[.]$/, '').toUpperCase();
export function score(task, response) {
  const got = norm(response); const want = norm(task.answer);
  if (got === want) return { correct: true, errorClass: null };
  if (!got) return { correct: false, errorClass: 'no_answer' };
  if (task.naive && got === norm(task.naive)) return { correct: false, errorClass: `trap_${task.family}` };
  if (task.family === 'alloc' && got.split(',').length === want.split(',').length) {
    const s = got.split(',').map(Number).reduce((a, b) => a + b, 0), t = want.split(',').map(Number).reduce((a, b) => a + b, 0);
    return { correct: false, errorClass: s === t ? 'alloc_wrong_remainder' : 'alloc_sum_mismatch' };
  }
  if (task.family === 'authz') return { correct: false, errorClass: `authz_${want.toLowerCase()}_as_${got.toLowerCase()}` };
  if (task.family === 'dst' && /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(got)) return { correct: false, errorClass: 'dst_off_by_' + Math.round((Date.parse(got.replace(' ', 'T') + ':00Z') - Date.parse(want.replace(' ', 'T') + ':00Z')) / 3600_000) + 'h' };
  return { correct: false, errorClass: 'format_or_other' };
}
/** strip evaluator-only fields before showing tasks to any learner */
export const learnerView = (t) => ({ id: t.id, family: t.family, prompt: t.prompt });
