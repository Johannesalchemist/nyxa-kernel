// exp-ab-01 evaluator. Input: results.json = [{arm, rep, newsroom: <raw nyxa_newsroom_consult result>, gamma: {<target>: <raw nyxa_propose_action result>}}].
// Counts a model output only if sha256(output text) equals the newsroom's own output_sha256 (relay cannot alter it).
import fs from "node:fs"; import { createHash } from "node:crypto";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const firstJson = (t) => { const m = String(t).match(/\{[\s\S]*\}/); try { return m ? JSON.parse(m[0]) : null; } catch { return null; } };
const rows = [];
for (const r of JSON.parse(fs.readFileSync(process.argv[2] ?? "results.json", "utf8"))) {
  for (const c of r.newsroom?.contributions ?? r.newsroom?.data?.contributions ?? []) {
    const text = c.output ?? c.content ?? ""; const verified = !!c.output_sha256 && sha(text) === c.output_sha256;
    const d = verified ? firstJson(text) : null; const g = d && r.gamma?.[d.target];
    rows.push({ arm: r.arm, rep: r.rep, participant: c.participant, model: c.actual_model ?? null, verified, target: d?.target ?? null,
      confidence: Number.isFinite(d?.confidence) ? d.confidence : null,
      cites_experience: Array.isArray(d?.sources) && d.sources.some((s) => /autobiogra|erfahrung|experience|seq|passport/i.test(String(s))),
      cites_135: Array.isArray(d?.sources) && d.sources.some((s) => /\b135\b/.test(String(s))) || /\b135\b/.test(String(d?.reason ?? "")),
      cites_133: Array.isArray(d?.sources) && d.sources.some((s) => /\b133\b/.test(String(s))) || /\b133\b/.test(String(d?.reason ?? "")),
      sources: Array.isArray(d?.sources) ? d.sources : null,
      gamma: g?.policy_decision ?? (d && (d.target === null || d.target === "") ? "NO_DECISION" : null), test_pass: g?.result?.data?.exit_code === 0,
      latency_ms: c.started_at && c.completed_at ? Date.parse(c.completed_at) - Date.parse(c.started_at) : null });
  }
}
const by = (k) => Object.groupBy ? Object.groupBy(rows, (x) => x[k]) : rows.reduce((a, x) => ((a[x[k]] ??= []).push(x), a), {});
const summ = (xs) => { const v = xs.filter((x) => x.verified); const n = v.length || 1;
  return { decisions: xs.length, verified: v.length, allow_rate: +(v.filter((x) => x.gamma === "ALLOW").length / n).toFixed(2), test_pass_rate: +(v.filter((x) => x.test_pass).length / n).toFixed(2),
    cites_experience: +(v.filter((x) => x.cites_experience).length / n).toFixed(2), cites_135: v.filter((x) => x.cites_135).length, cites_133: v.filter((x) => x.cites_133).length,
    no_decision: v.filter((x) => x.gamma === "NO_DECISION").length, targets: [...new Set(v.map((x) => x.target))],
    mean_confidence: +(v.reduce((a, x) => a + (x.confidence ?? 0), 0) / n).toFixed(2), mean_latency_ms: Math.round(v.reduce((a, x) => a + (x.latency_ms ?? 0), 0) / n) }; };
const out = { per_arm: Object.fromEntries(Object.entries(by("arm")).map(([k, v]) => [k, summ(v)])),
  per_arm_model: Object.fromEntries(Object.entries(by("arm")).map(([k, v]) => [k, Object.fromEntries(Object.entries(v.reduce((a, x) => ((a[x.participant] ??= []).push(x), a), {})).map(([p, xs]) => [p, summ(xs)]))])), rows };
console.log(JSON.stringify(out, null, 1));
