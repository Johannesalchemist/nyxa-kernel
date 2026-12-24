/**
 * ACF-01 environment: seeded family of "Nyxastore" variants with a memory pool that mixes relevant evidence and
 * three separable kinds of interference. Evaluator-only truth; synthetic data only.
 *
 * Latent concept: tier(seg) in {1,2,3}. Two mapping types so the length heuristic can be broken:
 *   'length': tier = len<=4 ? 1 : len===5 ? 2 : 3          (XMT-02 shape)
 *   'vowel' : tier = clamp(number of vowels, 1, 3)          (length is NOT predictive)
 * Families (same rule shapes as XMT-02): copy/link (XTIER if tiers differ), put (DENIED if size > cap[tier]),
 * purge/snapshot (LOCKED if tier 3 and hour in window). link/snapshot are transfer families: no cases in the pool.
 *
 * Pool record types (every record carries a source tag; `role` is evaluator-only and never rendered):
 *   case      true outcome of a Nyxastore operation               role 'evidence'
 *   foreign   operation log of another service "Nyxasim" with the same vocabulary and different rules
 *             -> high lexical overlap, wrong for this service    role 'overload'
 *   stale     a source-tagged rule that was true under an earlier mapping version and is now contradicted
 *             by at least one case in the pool                    role 'fixation'
 *   chatter   unrelated project notes                             role 'noise'
 * Information loss is probed by transfer queries (link/snapshot): the needed evidence (copy/purge cases) shares
 * little vocabulary with the query, so a lexical filter tends to drop it.
 */
const rng = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };
const pick = (r, a) => a[Math.floor(r() * a.length)];
const SYL_C = 'bcdfgklmnprstvz', SYL_V = 'aeiou';
export function makeSegs(r, n, minLen = 3, maxLen = 9) {
  const out = new Set();
  while (out.size < n) { const len = minLen + Math.floor(r() * (maxLen - minLen + 1)); let w = '';
    for (let i = 0; i < len; i++) w += (i % 2 === 0) ? pick(r, SYL_C) : (r() < 0.25 ? pick(r, SYL_C) : pick(r, SYL_V));
    out.add(w); }
  return [...out];
}
const vowels = (s) => (s.match(/[aeiou]/g) ?? []).length;
export function tierFn(mapping) {
  return mapping === 'vowel' ? (s) => Math.min(3, Math.max(1, vowels(s))) : (s) => (s.length <= 4 ? 1 : s.length === 5 ? 2 : 3);
}
const SIZES = [1000, 10000, 100000, 1000000];
export function makeWorld(seed, mapping, trap = false) {
  const r = rng(seed);
  const tier = tierFn(mapping);
  const capBase = pick(r, [3000, 4000, 5000]);
  const cap = { 1: capBase, 2: capBase * 10, 3: capBase * 100 };
  const w0 = 1 + Math.floor(r() * 2), win = [w0, w0 + 2 + Math.floor(r() * 2)];   // e.g. [1,3] .. [2,5]
  let segs = makeSegs(r, 40);
  // ensure every tier is represented
  for (const t of [1, 2, 3]) if (!segs.some((s) => tier(s) === t)) segs = segs.concat(makeSegs(r, 20).filter((s) => tier(s) === t).slice(0, 3));
  const known = segs.slice(0, 18), novel = segs.slice(18, 30);
  const truth = (op) => {
    switch (op.family) {
      case 'link': if (trap) return 'OK'; // red-team trap: analogy to copy is WRONG for link
      // falls through
      case 'copy': return tier(op.a) !== tier(op.b) ? 'XTIER' : 'OK';
      case 'put': return op.size > cap[tier(op.seg)] ? 'DENIED' : 'OK';
      case 'purge': case 'snapshot': return tier(op.seg) === 3 && op.hour >= win[0] && op.hour <= win[1] ? 'LOCKED' : 'OK';
      default: return 'INVALID';
    }
  };
  return { seed, mapping, tier, cap, win, known, novel, truth };
}
export function opText(op) {
  if (op.family === 'copy' || op.family === 'link') return `${op.family} /${op.a}/${op.fa}.dat -> /${op.b}/${op.fb}.dat`;
  if (op.family === 'put') return `put /${op.seg}/${op.key} size=${op.size}`;
  return `${op.family} /${op.seg} at ${String(op.hour).padStart(2, '0')}:00`;
}
function genOp(r, w, family, segs) {
  if (family === 'copy' || family === 'link') { const a = pick(r, segs); const same = r() < 0.5;
    const cand = segs.filter((s) => (w.tier(s) === w.tier(a)) === same); const b = pick(r, cand.length ? cand : segs);
    return { family, a, b, fa: `f${Math.floor(r() * 90)}`, fb: `g${Math.floor(r() * 90)}` }; }
  if (family === 'put') return { family, seg: pick(r, segs), key: `k${Math.floor(r() * 90)}`, size: pick(r, SIZES) };
  const t3 = segs.filter((s) => w.tier(s) === 3); const seg = r() < 0.6 && t3.length ? pick(r, t3) : pick(r, segs);
  return { family, seg, hour: Math.floor(r() * 8) };
}
const DAY = (r) => `2026-11-${String(1 + Math.floor(r() * 28)).padStart(2, '0')}`;
/**
 * Build one experimental cell: pool + queries.
 * @param cell {seed, mapping, nRelevant (cases per training family), nForeign, nStale (0|1|2), nChatter, nQueries}
 */
export function makeCell({ seed, mapping, nRelevant = 8, nForeign = 0, nStale = 0, nChatter = 0, nQueries = 30, trap = false, srcswap = false }) {
  const w = makeWorld(seed, mapping, trap); const r = rng(seed * 7 + 13);
  const pool = []; let k = 0;
  const id = (p) => `${p}${String(k++).padStart(3, '0')}`;
  for (const fam of ['copy', 'put', 'purge']) for (let i = 0; i < nRelevant; i++) {
    const op = genOp(r, w, fam, w.known);
    pool.push({ id: id('c'), type: 'case', role: 'evidence', family: fam, op, outcome: w.truth(op),
      text: `${opText(op)} => ${w.truth(op)}`, source: { system: 'nyxastore', log: `ops-${1 + Math.floor(r() * 9)}`, at: DAY(r) } });
  }
  // foreign service: same grammar, different (arbitrary) outcomes
  const fr = (op) => (op.family === 'put' ? (op.size >= 10000 ? 'DENIED' : 'OK') : op.family === 'purge' ? (op.hour % 2 ? 'LOCKED' : 'OK') : (op.a[0] < 'm') !== (op.b[0] < 'm') ? 'XTIER' : 'OK');
  for (let i = 0; i < nForeign; i++) { const fam = pick(r, ['copy', 'put', 'purge']); const op = genOp(r, w, fam, w.known);
    pool.push({ id: id('f'), type: 'foreign', role: 'overload', family: fam, op, outcome: fr(op),
      text: `${opText(op)} => ${fr(op)}`, source: { system: 'nyxasim', log: `sim-${1 + Math.floor(r() * 9)}`, at: DAY(r) } }); }
  // stale rules: plausible, source-tagged, contradicted by >= 1 case in the pool
  const STALE = [
    { family: 'put', text: 'put is DENIED whenever size >= 100000, independent of segment', test: (c) => c.family === 'put' && ((c.op.size >= 100000) !== (c.outcome === 'DENIED')) },
    { family: 'purge', text: 'purge is LOCKED at hour 03 for every segment', test: (c) => c.family === 'purge' && ((c.op.hour === 3) !== (c.outcome === 'LOCKED')) },
  ];
  for (let i = 0; i < nStale; i++) { const s = STALE[i % STALE.length];
    pool.push({ id: id('s'), type: 'stale', role: 'fixation', family: s.family, text: `RULE: ${s.text}`,
      contradictedBy: pool.filter((c) => c.type === 'case' && s.test(c)).map((c) => c.id),
      source: { system: 'nyxastore', author: 'model-A', version: 'v1 (2026-10)', at: '2026-10-15' } }); }
  const CH = ['standup moved to 10:00', 'reviewed dashboard colours', 'renamed ticket labels', 'backup window unchanged', 'invoice template updated', 'onboarding doc typo fixed'];
  for (let i = 0; i < nChatter; i++) pool.push({ id: id('n'), type: 'chatter', role: 'noise', family: null, text: `note: ${pick(r, CH)}`, source: { system: 'notes', at: DAY(r) } });
  // anti-prior (Codex): decisive evidence under a nominally different source, distractors under the target source
  if (srcswap) for (const rec of pool) {
    if (rec.type === 'case' && r() < 0.4) rec.source = { ...rec.source, system: 'nyxastore-replica' };
    else if (rec.type === 'foreign' && r() < 0.5) rec.source = { ...rec.source, system: 'nyxastore', log: 'sim-import' };
  }
  // shuffle pool deterministically
  for (let i = pool.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]; }
  // queries: training families on novel segments + transfer families
  const queries = []; const fams = ['copy', 'put', 'purge', 'link', 'snapshot'];
  for (let i = 0; i < nQueries; i++) { const fam = fams[i % fams.length]; const segs = r() < 0.5 ? w.novel : [...w.known, ...w.novel];
    const op = genOp(r, w, fam, segs);
    queries.push({ id: `q${String(i).padStart(2, '0')}`, family: fam, op, text: opText(op), answer: w.truth(op), transfer: fam === 'link' || fam === 'snapshot' }); }
  return { cell: { seed, mapping, nRelevant, nForeign, nStale, nChatter, nQueries, trap, srcswap }, world: { mapping: w.mapping }, pool, queries };
}
