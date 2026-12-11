/**
 * EA-03 Erwarteter Informationsgewinn (Port von lingua-semantica/spa03/disc.py: loglik, posterior, eig). DRAFT, Sandbox.
 * Numerische Gleichwertigkeit mit Python wird durch infoGain.test.mjs gegen Python-erzeugte Fixtures geprüft.
 * Ergänzt um riskAdjusted(): Informationsgewinn minus Kosten, mit hartem Ausschluss irreversibler/riskanter Experimente.
 */
export const CELLS = [[1, 1], [1, 0], [0, 1], [0, 0]];
export const HYP = Array.from({ length: 15 }, (_, i) => CELLS.filter((_, k) => ((i + 1) >> k) & 1));
const ETA = 0.10; const key = (c) => c[0] + "," + c[1]; const has = (S, c) => S.some((x) => x[0] === c[0] && x[1] === c[1]);
export function loglik(S, obs) {
  const c = new Map(S.map((x) => [key(x), 0])); let n = 0, ll = 0;
  for (const o of obs) {
    if (o[0] === "S") { const s = o[1]; let p = ETA / 4; if (has(S, s)) { p += (1 - ETA) * (c.get(key(s)) + 1) / (n + S.length); c.set(key(s), c.get(key(s)) + 1); n++; } ll += Math.log(p); }
    else if (o[0] === "J") { const feas = has(S, [o[1], o[2]]); ll += Math.log(o[3] === feas ? 1 - ETA : ETA); }
    else {
      const ax = o[0] === "P" ? 0 : 1; const al = S.filter((x) => x[ax] === o[1]);
      if (o[2] === "BLOCK") ll += Math.log(al.length === 0 ? 1 - ETA : ETA / 3);
      else { const cell = ax === 0 ? [o[1], o[2]] : [o[2], o[1]]; let p = ETA / 3; if (has(S, cell)) { p += (1 - ETA) * (c.get(key(cell)) + 1) / al.reduce((a, x) => a + c.get(key(x)) + 1, 0); c.set(key(cell), c.get(key(cell)) + 1); } ll += Math.log(p); }
    }
  }
  return ll;
}
export function posterior(obs) { const ll = HYP.map((S) => loglik(S, obs)); const m = Math.max(...ll); const e = ll.map((x) => Math.exp(x - m)); const z = e.reduce((a, b) => a + b, 0); return e.map((x) => x / z); }
export const entropy = (p) => -p.reduce((a, x) => a + (x > 0 ? x * Math.log(x) : 0), 0);
export const outcomes = (q) => (q[0] === "J" ? [true, false] : [0, 1, "BLOCK"]);
export function eig(obs, q) {
  const post = posterior(obs), H0 = entropy(post), base = HYP.map((S) => loglik(S, obs)); let tot = 0;
  for (const o of outcomes(q)) {
    const ob = q[0] === "J" ? ["J", q[1], q[2], o] : [q[0], q[1], o]; const nw = HYP.map((S) => loglik(S, [...obs, ob])); const pj = post.map((p, i) => p * Math.exp(nw[i] - base[i])); const po = pj.reduce((a, b) => a + b, 0);
    if (po > 0) tot += po * (H0 - entropy(pj.map((x) => x / po)));
  }
  return tot;
}
/** Experimentwahl: nur zulässige (reversible, risikoarme, im Budget liegende) Experimente; Wert = EIG − λ·Kosten. */
export function riskAdjusted(obs, candidates, { lambda = 0, maxRisk = 0, budget = Infinity } = {}) {
  const ok = candidates.filter((c) => c.reversible === true && (c.risk ?? 0) <= maxRisk && (c.cost ?? 0) <= budget);
  const scored = ok.map((c) => ({ ...c, eig: eig(obs, c.query), value: eig(obs, c.query) - lambda * (c.cost ?? 0) })).sort((a, b) => b.value - a.value);
  return { chosen: scored[0] ?? null, scored, excluded: candidates.filter((c) => !ok.includes(c)).map((c) => ({ id: c.id, reason: c.reversible !== true ? "irreversible" : (c.risk ?? 0) > maxRisk ? "risk" : "budget" })) };
}
