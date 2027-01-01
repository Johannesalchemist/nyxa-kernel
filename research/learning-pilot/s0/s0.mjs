// P1 / S0 — repo-only simulation. Replays root-derived baseline data (baseline/lp_baseline.out).
// No server, mailbox, runtime or CandidateStore access. Output is SIMULATION, not evidence of production learning.
import { createHash } from "node:crypto";

export const RESOLVE_NO_RECEIPT_AFTER_S = 24 * 3600; // ASSUMPTION: no receipt within 24h => resolved as NO_RECEIPT (gate expiry not root-logged)

export function parse(text) {
  const stages = [], receipts = [];
  for (const l of text.split("\n")) {
    if (l.startsWith("S ")) { const p = l.split(/\s+/); stages.push({ ts: +p[1], bundle: p[2], req: p[3] }); }
    else if (l.startsWith("R ")) {
      const m = l.match(/^R (\d+) (\S+) (\S+) (\S+) (\[.*\]) (\S+) (\S+)$/);
      if (m && m[6] !== "STARTED") receipts.push({ ts: +m[1], bundle: m[2], status: m[6] });
    }
  }
  return { stages, receipts };
}

// Outcome of the FIRST staging of each bundle (unit of metric A).
export function units({ stages, receipts }) {
  const seen = new Set(), out = [];
  for (const s of [...stages].sort((a, b) => a.ts - b.ts)) {
    if (seen.has(s.bundle)) continue; seen.add(s.bundle);
    const r = receipts.filter(r => r.bundle === s.bundle && r.ts >= s.ts).sort((a, b) => a.ts - b.ts)[0];
    out.push({ ...s, outcome: r ? r.status : "NO_RECEIPT", resolvedAt: r ? r.ts : s.ts + RESOLVE_NO_RECEIPT_AFTER_S });
  }
  return out;
}

const sha = x => createHash("sha256").update(x).digest("hex");

// Predict P(APPLIED) for each unit using ONLY outcomes resolved strictly before the prediction time (no look-ahead).
// Beta(1,1) prior. Predictions are hash-chained in emission order (simulated sealing; not an external time anchor).
export function replay(us, { a0 = 1, b0 = 1 } = {}) {
  let prev = "0".repeat(64); const preds = [];
  for (const u of us) {
    const known = us.filter(v => v !== u && v.resolvedAt < u.ts);
    const k = known.filter(v => v.outcome === "APPLIED").length, n = known.length;
    const a = a0 + k, b = b0 + n - k, p = a / (a + b);
    const sd = Math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)));
    const body = { seq: preds.length, bundle: u.bundle, ts: u.ts, p_applied: +p.toFixed(4), sd: +sd.toFixed(4), basis_n: n,
      limits: ["no request_id in receipts", "NO_RECEIPT cause unknown (may be deliberate non-approval)", "24h resolution assumption"], prev };
    const h = sha(JSON.stringify(body)); prev = h; preds.push({ ...body, hash: h });
  }
  return preds;
}

export function evaluate(us, preds) {
  const y = us.map(u => (u.outcome === "APPLIED" ? 1 : 0));
  const brier = ps => +(ps.reduce((s, p, i) => s + (p - y[i]) ** 2, 0) / y.length).toFixed(4);
  const model = brier(preds.map(p => p.p_applied)), naive = brier(y.map(() => 0.5));
  const deviations = preds.map((p, i) => ({ seq: p.seq, bundle: p.bundle, p: p.p_applied, outcome: us[i].outcome, abs: +Math.abs(p.p_applied - y[i]).toFixed(4) }))
    .filter(d => d.abs > 0.5);
  return { n: y.length, applied: y.reduce((s, v) => s + v, 0), brier_model: model, brier_naive_0_5: naive, deviations,
    label: "SIMULATION (S0) — exploratory; not a production learning result" };
}
