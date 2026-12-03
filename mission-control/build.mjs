// WP8 (ADR-0003): Mission Control, read-only, built ONLY from real repository data and captured read snapshots.
// No simulated progress: every value has a source; absent data renders as "unknown". Languages: i18n/*.json (DE, EN;
// add a file to add a language). Provenance: Claude Code, agent/cognitive-integration, 2026-12-02.
import fs from "node:fs"; import path from "node:path"; import { execFileSync } from "node:child_process";
import { verify } from "../modules/cognition/loop/store.mjs";
const R = path.resolve(path.dirname(new URL(import.meta.url).pathname), ".."); const J = (p) => JSON.parse(fs.readFileSync(path.join(R, p), "utf8"));
const tryJ = (p) => { try { return J(p); } catch { return null; } };
const latest = (dir, prefix) => { if (!fs.existsSync(path.join(R, dir))) return null; const f = fs.readdirSync(path.join(R, dir)).filter((x) => x.startsWith(prefix)).sort().at(-1); return f ? { ...J(`${dir}/${f}`), file: `${dir}/${f}` } : null; };

export function collect({ runTests = true } = {}) {
  const store = (() => { const f = path.join(R, "research/cognitive-loop/store/loop.jsonl"); if (!fs.existsSync(f)) return null;
    const log = fs.readFileSync(f, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)); const k = (n) => log.filter((e) => e.kind === n);
    const lastAtt = {}; for (const e of k("attribution")) lastAtt[e.body.subject] = e.body;
    const outcomes = {}; for (const a of Object.values(lastAtt)) outcomes[a.outcome] = (outcomes[a.outcome] ?? 0) + 1;
    return { file: "research/cognitive-loop/store/loop.jsonl", chain: verify(log), episodes: k("episode").length, attributions: k("attribution").length, outcomes,
      candidates: k("candidate").map((e) => e.body), evaluations: k("evaluation").map((e) => e.body) }; })();
  const decisions = fs.readdirSync(path.join(R, "decisions")).filter((f) => /^ADR-.*\.md$/.test(f)).map((f) => {
    const t = fs.readFileSync(path.join(R, "decisions", f), "utf8"); return { file: `decisions/${f}`, title: t.split("\n")[0].replace(/^#\s*/, ""), status: (t.match(/^Status:\s*\**([A-ZÄÖÜ_ -]+)\**/m)?.[1] ?? null) }; });
  const score = tryJ("research/acf/runs/score-haiku.json");
  let tests = null;
  if (runTests) { const run = (dir) => { try { const o = execFileSync("node", ["--test"], { cwd: path.join(R, dir), encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }); return { dir, pass: +(o.match(/# pass (\d+)/)?.[1] ?? 0), fail: +(o.match(/# fail (\d+)/)?.[1] ?? 0) }; } catch (e) { const o = String(e.stdout ?? ""); return { dir, pass: +(o.match(/# pass (\d+)/)?.[1] ?? 0), fail: +(o.match(/# fail (\d+)/)?.[1] ?? 1) }; } };
    tests = ["modules/cognition/loop", "modules/cognition/cooperation"].map(run); }
  let commit = null; try { commit = execFileSync("git", ["rev-parse", "--short", "HEAD"], { cwd: R, encoding: "utf8" }).trim(); } catch {}
  const age = (iso) => { const t = Date.parse(iso ?? ""); return Number.isFinite(t) ? Math.round((Date.now() - t) / 60000) : null; };
  const exp = { R1: tryJ("research/cognitive-loop/reality/runs/R1-exploratory.json")?.criteria ?? null, R2: tryJ("research/cognitive-loop/reality/runs/R2/reality-report-R2.json")?.criteria ?? null,
    R3: tryJ("research/cognitive-loop/r3/RESULT-R3.json"), migration: tryJ("research/cognitive-loop/migration/REPORT.json") };
  const mbS = latest("mission-control/snapshots", "mailbox-"), rgS = latest("mission-control/snapshots", "registry-");
  const freshness = [["mailbox", mbS?.source ?? null, mbS?.captured_at ?? null], ["registry", rgS?.source ?? null, rgS?.captured_at ?? null],
    ["store", "research/cognitive-loop/store/loop.jsonl", null], ["tests", "node --test (live at build)", runTests ? new Date().toISOString() : null]]
    .map(([k, source, at]) => ({ k, source, capturedAt: at, ageMin: age(at), state: age(at) === null ? "unknown" : age(at) > 1440 ? "stale" : "fresh" }));
  return { generatedAt: new Date().toISOString(), commit, freshness, experiments: exp, mailbox: latest("mission-control/snapshots", "mailbox-"), registry: latest("mission-control/snapshots", "registry-"),
    hypotheses: tryJ("mission-control/hypotheses.json"), decisions, store, tokens: score?.cost_ctx_tokens_per_task ?? null, tests };
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
export function render(d, langs) {
  const U = (v) => v === null || v === undefined ? `<span class="u" data-t="unknown"></span>` : esc(v);
  const T = (k) => `<span data-t="${k}"></span>`;
  const src = (s) => `<div class="src">${T("source")}: ${U(s)}</div>`;
  const sec = (k, body, s) => `<section><h2>${T(k)}</h2>${body}${s ? src(s) : ""}</section>`;
  const tbl = (rows) => `<table>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</table>`;
  const mb = d.mailbox?.messages ?? null; const st = d.store;
  const html = [
    sec("tasks", mb ? tbl(mb.map((m) => [esc(m.task_id), `${esc(m.from)} → ${esc(m.to)}`, `<b>${esc(m.state)}</b>`, `<code>${esc(m.id)}</code>`])) + `<div class="src">${T("captured")}: ${U(d.mailbox?.captured_at)}</div>` : U(null), d.mailbox?.file),
    sec("decisions", tbl(d.decisions.map((x) => [esc(x.title), U(x.status)])) + (mb ? tbl(mb.filter((m) => m.state !== "COMPLETED" && m.state !== "VERIFIED").map((m) => [`${esc(m.correlation_id)}`, `${T("state")}: ${esc(m.state)}`])) : ""), "decisions/"),
    sec("learning", st ? tbl([[T("chain"), st.chain.ok ? T("ok") : T("broken")], [T("episodes"), st.episodes], [T("attributions"), st.attributions], [T("outcomes"), esc(JSON.stringify(st.outcomes))], [T("candidates"), st.candidates.length], [T("evaluations"), st.evaluations.length ? st.evaluations.map((e) => `${esc(e.candidateId)}: ${e.pass ? "PASS" : "FAIL"}`).join("<br>") : T("none")]]) : U(null), st?.file),
    sec("hypotheses", d.hypotheses ? tbl(d.hypotheses.items.map((h) => [esc(h.id), `<span data-l="de">${esc(h.statement.de)}</span><span data-l="en">${esc(h.statement.en)}</span>`, T(h.status), `<code>${esc(h.source)}</code>`])) : U(null), "mission-control/hypotheses.json"),
    sec("strategies", st && st.candidates.length ? tbl(st.candidates.map((c) => [esc(c.candidateId), esc(c.parent), esc(JSON.stringify(c.applied.map((a) => a.cause)))])) : T("none"), st?.file),
    sec("evidence", d.registry ? tbl([["epoch", esc(d.registry.epoch)], ["capabilities", `${d.registry.capability_count} (read ${d.registry.read} / effect ${d.registry.effect})`], ["consistency", esc(JSON.stringify(d.registry.consistency))], ["P0", esc(d.registry.p0)], [T("captured"), esc(d.registry.captured_at)]]) : U(null), d.registry?.file),
    sec("resources", d.tokens ? `<div>${T("tokens")}</div>` + tbl(Object.entries(d.tokens).map(([k, v]) => [esc(k), esc(typeof v === "object" ? JSON.stringify(v) : v)])) : U(null), "research/acf/runs/score-haiku.json"),
    sec("freshness", tbl((d.freshness ?? []).map((f) => [esc(f.k), `<code>${U(f.source)}</code>`, U(f.capturedAt), f.ageMin === null ? U(null) : `${f.ageMin} min`, T(f.state)])), "mission-control/build.mjs#collect"),
    sec("experiments", d.experiments ? tbl([["R1", esc(JSON.stringify(d.experiments.R1))], ["R2", esc(JSON.stringify(d.experiments.R2))], ["R3", d.experiments.R3 ? esc(JSON.stringify({ criteria: d.experiments.R3.criteria, missing: d.experiments.R3.missingRuns, skill: d.experiments.R3.self?.skill })) : U(null)], ["WP3a", d.experiments.migration ? esc(JSON.stringify({ length: d.experiments.migration.length, rollback: d.experiments.migration.rollback?.valid, untouched: d.experiments.migration.sourcesUntouched })) : U(null)]]) : U(null), "research/cognitive-loop/"),
    sec("tests", d.tests ? tbl(d.tests.map((t) => [`<code>${esc(t.dir)}</code>`, `pass ${t.pass}`, `fail ${t.fail}`])) : U(null), "node --test"),
  ].join("\n");
  const sel = Object.keys(langs).map((l) => `<option value="${l}">${l.toUpperCase()}</option>`).join("");
  return `<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NYXA Mission Control</title>
<style>:root{--bg:#fff;--fg:#1b1b1b;--mut:#666;--line:#ddd;--acc:#2a5bd7}@media(prefers-color-scheme:dark){:root{--bg:#121417;--fg:#e8e8e8;--mut:#9a9a9a;--line:#2c2f34;--acc:#7da2ff}}
body{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif;margin:0;padding:16px;max-width:1100px;margin:auto}h1{font-size:22px}h2{font-size:17px;margin:0 0 8px}
section{border:1px solid var(--line);border-radius:8px;padding:12px;margin:12px 0;overflow-x:auto}table{border-collapse:collapse;width:100%}td{border-top:1px solid var(--line);padding:4px 6px;vertical-align:top}
.src{color:var(--mut);font-size:12px;margin-top:6px}.u{color:#c0392b;font-style:italic}.banner{color:var(--mut)}code{font-size:12px;word-break:break-all}[data-l]{display:none}</style></head><body>
<h1 data-t="title"></h1><p class="banner" data-t="banner"></p><p><span data-t="generated"></span>: ${esc(d.generatedAt)} · commit ${U(d.commit)} · <label><span data-t="lang"></span> <select id="lang">${sel}</select></label></p>
${html}
<script>const L=${JSON.stringify(langs)};function set(l){document.documentElement.lang=l;document.querySelectorAll("[data-t]").forEach(e=>e.textContent=(L[l]||{})[e.dataset.t]??e.dataset.t);document.querySelectorAll("[data-l]").forEach(e=>e.style.display=e.dataset.l===l?"inline":"none");try{localStorage.setItem("mc-lang",l)}catch(e){}}
const s=document.getElementById("lang");let l="de";try{l=localStorage.getItem("mc-lang")||(navigator.language||"de").slice(0,2)}catch(e){}if(!L[l])l="de";s.value=l;s.onchange=()=>set(s.value);set(l);
const G=${JSON.stringify(d.generatedAt)};setInterval(()=>fetch("data.json",{cache:"no-store"}).then(r=>r.json()).then(x=>{if(x.generatedAt!==G)location.reload()}).catch(()=>{}),60000);</script></body></html>`;
}
export function loadLangs() { const dir = path.join(R, "mission-control/i18n"); return Object.fromEntries(fs.readdirSync(dir).filter((f) => f.endsWith(".json")).map((f) => [f.slice(0, -5), J(`mission-control/i18n/${f}`)])); }
if (import.meta.url === `file://${process.argv[1]}`) { const d = collect(); fs.writeFileSync(path.join(R, "mission-control/index.html"), render(d, loadLangs())); fs.writeFileSync(path.join(R, "mission-control/data.json"), JSON.stringify(d, null, 1)); console.log("ok", d.tests); }
