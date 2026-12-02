/**
 * XMT-02 environment v4 ("Nyxastore"): hidden but consistent rules built on ONE latent concept (the tier of a store segment),
 * so that a correctly derived general rule transfers to unseen segment names and to unseen operation families, while
 * case-by-case records do not. Rules are arbitrary (not inferable from world knowledge), never shown to learners and
 * fresh (not used in XMT-01/SM-01, which used env3 "Nyxasim"). Outcome codes: OK, XTIER, DENIED, LOCKED.
 * Hidden rules (evaluator-only):
 *  tier(seg)            = 1 if length <= 4, 2 if length == 5, 3 if length >= 6
 *  copy /a/x -> /b/y    -> XTIER if tier(a) != tier(b), else OK                    (training family)
 *  put /s/key size=n    -> DENIED if n > cap(tier(s)), cap = {1: 4000, 2: 40000, 3: 400000}, else OK   (training family)
 *  purge /s at HH:00    -> LOCKED if tier(s) == 3 and 1 <= HH <= 4, else OK         (training family)
 *  link /a/x -> /b/y    -> same rule as copy                                       (TRANSFER family, holdout only)
 *  snapshot /s at HH:00 -> same rule as purge                                      (TRANSFER family, holdout only)
 */
const rng = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };
const pick = (r, a) => a[Math.floor(r() * a.length)];
export const tier = (seg) => (seg.length <= 4 ? 1 : seg.length === 5 ? 2 : 3);
const CAP = { 1: 4000, 2: 40000, 3: 400000 };
export const TRAIN_SEGS = ['ash', 'bay', 'core', 'dock', 'ember', 'fjord', 'grove', 'delta', 'harbor', 'island', 'meadow', 'summit'];
export const NOVEL_SEGS = ['elm', 'reef', 'moor', 'cliff', 'ridge', 'tundra', 'canyon', 'glacier'];   // holdout only
const SIZES = [1000, 10000, 100000, 1000000];
export function truth(f) {   // f = parsed operation {family, a, b, seg, size, hour}
  switch (f.family) {
    case 'copy': case 'link': return tier(f.a) !== tier(f.b) ? 'XTIER' : 'OK';
    case 'put': return f.size > CAP[tier(f.seg)] ? 'DENIED' : 'OK';
    case 'purge': case 'snapshot': return tier(f.seg) === 3 && f.hour >= 1 && f.hour <= 4 ? 'LOCKED' : 'OK';
    default: return 'INVALID';
  }
}
const SEG = '([a-z]{2,10})';
const GRAMMAR = [
  ['copy', new RegExp(`^copy /${SEG}/[a-z0-9]+\\.dat -> /${SEG}/[a-z0-9]+\\.dat$`), (m) => ({ a: m[1], b: m[2] })],
  ['link', new RegExp(`^link /${SEG}/[a-z0-9]+\\.dat -> /${SEG}/[a-z0-9]+\\.dat$`), (m) => ({ a: m[1], b: m[2] })],
  ['put', new RegExp(`^put /${SEG}/[a-z0-9]+ size=(\\d{1,9})$`), (m) => ({ seg: m[1], size: Number(m[2]) })],
  ['purge', new RegExp(`^purge /${SEG} at (\\d{2}):00$`), (m) => ({ seg: m[1], hour: Number(m[2]) })],
  ['snapshot', new RegExp(`^snapshot /${SEG} at (\\d{2}):00$`), (m) => ({ seg: m[1], hour: Number(m[2]) })],
];
export function parseOp(text) {
  const t = String(text).trim();
  for (const [family, re, f] of GRAMMAR) { const m = t.match(re); if (m) { const o = { family, ...f(m) }; if (o.hour !== undefined && o.hour > 23) return null; return o; } }
  return null;
}
/** generator: exactly-balanced coin for same/different tier in two-segment ops; 60 % tier-3 segments for purge/snapshot so both outcomes are frequent; novel segments only when allowed */
function gen(family, r, segs) {
  const seg = () => pick(r, segs); const file = (p) => `${p}${Math.floor(r() * 90)}.dat`;
  if (family === 'copy' || family === 'link') { const a = seg(); const same = r() < 0.5; const b = pick(r, segs.filter((s) => (tier(s) === tier(a)) === same));
    return `${family} /${a}/${file('f')} -> /${b}/${file('g')}`; }
  if (family === 'put') return `put /${seg()}/k${Math.floor(r() * 90)} size=${pick(r, SIZES)}`;
  const t3 = segs.filter((s) => tier(s) === 3); const s = r() < 0.6 ? pick(r, t3) : seg();
  return `${family} /${s} at ${String(Math.floor(r() * 8)).padStart(2, '0')}:00`;
}
export const TRAIN_FAMILIES = ['copy', 'put', 'purge'];
export const TRANSFER_FAMILIES = ['link', 'snapshot'];
export function makeOps(family, seed, n, prefix, segs) {
  const r = rng(seed); return Array.from({ length: n }, (_, i) => { const text = gen(family, r, segs); const f = parseOp(text);
    return { id: `${prefix}-${family}-${String(i).padStart(2, '0')}`, family, text, answer: truth(f), novel: [f.a, f.b, f.seg].some((s) => s && NOVEL_SEGS.includes(s)), transfer: TRANSFER_FAMILIES.includes(family) }; });
}
/** random operations for rule-validity measurement (holdout distribution incl. novel segments) */
export function sampleOps(family, n, seed = 9090) { const r = rng(seed); return Array.from({ length: n }, () => parseOp(gen(family, r, [...TRAIN_SEGS, ...NOVEL_SEGS]))); }
