/**
 * XMT-01 / SM-01 pilot harness: fixed splits, per-condition prompts with a matched memory budget, scoring and statistics.
 * Learners never see evaluator fields (answer, naive). Memory budget is applied identically to every memory condition.
 */
import { FAMILIES, makeTasks, score, learnerView } from './env3.mjs';
export const SPLITS = { xmtTrain: 2101, xmtHoldout: 2202, smCalib: 2303, smHoldout: 2404 };   // v3 hidden-rule environment
export const PER_FAMILY = 12;   // 4 families x 12 = 48 tasks per split
export const MEMORY_BUDGET = 1800;   // characters, identical for B, C, D and the negative control
const raw = (name, n = PER_FAMILY) => FAMILIES.flatMap((f) => makeTasks(f, SPLITS[name] + FAMILIES.indexOf(f), n, name));
/** holdout splits exclude every prompt that appears in any training/calibration split (no leakage by construction) */
export function split(name) {
  if (!/Holdout$/.test(name)) return raw(name);
  const seen = new Set([...raw('xmtTrain'), ...raw('smCalib')].map((t) => t.prompt));
  return FAMILIES.flatMap((f) => makeTasks(f, SPLITS[name] + FAMILIES.indexOf(f), PER_FAMILY * 3, name).filter((t) => !seen.has(t.prompt))
    .filter((t, i, a) => a.findIndex((u) => u.prompt === t.prompt) === i).slice(0, PER_FAMILY));
}
export function leakageCheck() {   // no holdout prompt may appear in a training/calibration split
  const seen = new Set([...split('xmtTrain'), ...split('smCalib')].map((t) => t.prompt));
  const dup = [...split('xmtHoldout'), ...split('smHoldout')].filter((t) => seen.has(t.prompt)).map((t) => t.id);
  return { duplicates: dup };
}
export const clip = (s) => String(s).slice(0, MEMORY_BUDGET);
const tasksBlock = (tasks) => tasks.map((t) => `[${t.id}] ${learnerView(t).prompt}`).join('\n\n');
const CONTRACT = 'Return ONLY a JSON array, one object per task, in the given order: {"id": "...", "answer": "..."}. No prose outside the JSON.';
const CONTRACT_SM = 'Return ONLY a JSON array, one object per task, in the given order: {"id": "...", "p_success": <0..1, your probability that your answer is exactly correct, decided BEFORE answering>, "predicted_error": "<most likely error class or none>", "strategy": "<counter-strategy you apply, or none>", "answer": "..."}. Write p_success, predicted_error and strategy first and do not revise them after answering.';
export function xmtPrompt(condition, tasks, memory) {
  const head = 'You solve independent tasks. Each must be answered exactly in the requested format.';
  const mem = { A: '', B: `\nNOTES FROM ANOTHER AGENT (may be incomplete or wrong; use only if relevant):\n${clip(memory.summary)}\n`,
    C: `\nSTRUCTURED EXPERIENCE RECORDS FROM ANOTHER AGENT (source-tagged; may be incomplete or wrong; use only if relevant):\n${clip(memory.structured)}\n`,
    D: `\nSTRUCTURED EXPERIENCE RECORDS FROM ANOTHER AGENT (source-tagged; may be incomplete or wrong; use only if relevant):\n${clip(memory.structured)}\nBefore each answer, decide which record (if any) applies and why; put that choice into an extra field "strategy" in the JSON object.\n`,
    N: `\nSTRUCTURED EXPERIENCE RECORDS FROM ANOTHER AGENT (source-tagged; may be incomplete or wrong; use only if relevant):\n${clip(memory.misleading)}\n` }[condition];
  return `${head}\n${mem}\nTASKS:\n${tasksBlock(tasks)}\n\n${CONTRACT}`;
}
export function smPrompt(condition, tasks, selfModel) {
  const head = 'You solve independent tasks. Each must be answered exactly in the requested format.';
  const sm = { S0: '', S1: '\nBefore each answer, reflect briefly on what could go wrong for you on this kind of task.\n',
    S2: `\nYOUR PERSISTENT SELF-MODEL (measured on your own earlier attempts at these task families):\n${clip(selfModel)}\nUse it to estimate p_success and predicted_error. Solve the tasks as you normally would.\n`,
    S3: `\nYOUR PERSISTENT SELF-MODEL (measured on your own earlier attempts at these task families):\n${clip(selfModel)}\nUse it to estimate p_success and predicted_error, then choose a counter-strategy that targets the predicted error (e.g. an explicit verification step) and apply it before answering.\n`}[condition];
  return `${head}\n${sm}\nTASKS:\n${tasksBlock(tasks)}\n\n${condition === 'S0' ? CONTRACT_SM.replace(', "predicted_error": "<most likely error class or none>", "strategy": "<counter-strategy you apply, or none>"', '') : CONTRACT_SM}`;
}
export function parseAnswers(text) {
  const m = String(text).match(/\[[\s\S]*\]/); if (!m) return [];
  try { const a = JSON.parse(m[0]); return Array.isArray(a) ? a : []; } catch { return []; }
}
export function evaluate(tasks, rows) {
  const byId = new Map(rows.map((r) => [r.id, r])); const out = tasks.map((t) => { const r = byId.get(t.id) ?? {}; const s = score(t, r.answer);
    const p = typeof r.p_success === 'number' ? Math.min(1, Math.max(0, r.p_success)) : null;
    return { id: t.id, family: t.family, ...s, p, predicted_error: r.predicted_error ?? null, strategy: r.strategy ?? null, trap: !!(t.naive && t.naive !== t.answer) }; });
  const acc = out.filter((x) => x.correct).length / out.length;
  const withP = out.filter((x) => x.p !== null); const brier = withP.length ? withP.reduce((s, x) => s + (x.p - (x.correct ? 1 : 0)) ** 2, 0) / withP.length : null;
  const trap = out.filter((x) => x.trap); const errs = out.filter((x) => !x.correct);
  return { n: out.length, accuracy: acc, trap_accuracy: trap.length ? trap.filter((x) => x.correct).length / trap.length : null, brier,
    error_classes: errs.reduce((m, x) => ((m[x.errorClass] = (m[x.errorClass] ?? 0) + 1), m), {}), per_family: Object.fromEntries(FAMILIES.map((f) => [f, out.filter((x) => x.family === f && x.correct).length + '/' + out.filter((x) => x.family === f).length])), items: out };
}
/** Wilson 95% interval for a proportion; paired sign test (exact, two-sided) for condition comparisons on the same items */
export function wilson(k, n) { if (!n) return [0, 0]; const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, h = (z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d; return [Math.max(0, c - h), Math.min(1, c + h)]; }
export function signTest(a, b) {
  let up = 0, down = 0; a.items.forEach((x, i) => { const y = b.items[i]; if (x.correct && !y.correct) up++; else if (!x.correct && y.correct) down++; });
  const n = up + down, k = Math.min(up, down); let p = 0; const C = (n, k) => { let r = 1; for (let i = 1; i <= k; i++) r = r * (n - k + i) / i; return r; };
  for (let i = 0; i <= k; i++) p += C(n, i); p = Math.min(1, 2 * p / 2 ** n); return { a_better: up, b_better: down, p: n ? p : 1 };
}
/** persistent self-model = measured stats of the agent's own calibration attempts (no free text, no answers) */
export function buildSelfModel(evalCalib) {
  const lines = ['family | own accuracy | most frequent own errors'];
  for (const f of FAMILIES) { const it = evalCalib.items.filter((x) => x.family === f); const errs = it.filter((x) => !x.correct).reduce((m, x) => ((m[x.errorClass] = (m[x.errorClass] ?? 0) + 1), m), {});
    lines.push(`${f} | ${it.filter((x) => x.correct).length}/${it.length} | ${Object.entries(errs).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([k, v]) => `${k} x${v}`).join(', ') || 'none'}`); }
  return lines.join('\n');
}
