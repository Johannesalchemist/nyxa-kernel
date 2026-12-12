#!/usr/bin/env node
// Inventory of target identifiers that reach the protection checks of rrlp and regeneration (ADR-0007 §5.5).
//
// Reproducible and read-only towards the repository: the given commit is exported with `git archive` into a fresh
// temporary directory, instrumented there, and run there. No branch, worktree or file in the repository is changed.
// Each instrumented process aggregates (source, id) -> calls in memory and appends one compact line per pair on exit,
// so no per-call log is written.
//
// Usage: node research/invariants/inventory/collect.mjs --commit <sha> [--repo <path>] [--out <file.json>] [--keep]
// Provenance: Claude (Anthropic) via Claude Code, 2026-12-12; responsible: Johannes Süß. Status: DRAFT, unreviewed.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { loadSpec, compile, checkTarget } from "../../../schemas/invariants/invariants.mjs";

const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; };
const commit = arg("commit");
const repo = path.resolve(arg("repo", "."));
const out = arg("out");
if (!commit) { console.error("missing --commit"); process.exit(2); }
const sha256 = (s) => createHash("sha256").update(s).digest("hex");
const fullCommit = execFileSync("git", ["-C", repo, "rev-parse", `${commit}^{commit}`], { encoding: "utf8" }).trim();

// 1. Export the commit into a fresh directory.
const work = fs.mkdtempSync(path.join(os.tmpdir(), "u-inventory-"));
const tar = execFileSync("git", ["-C", repo, "archive", fullCommit, "modules", "research"], { maxBuffer: 1 << 30 });
execFileSync("tar", ["-x", "-C", work], { input: tar });

// 2. Instrument. Each replacement must occur exactly as often as expected, otherwise abort.
const HEADER = (src) => `import { appendFileSync as __uA } from "node:fs";
const __uM = new Map();
process.once("exit", () => { if (!process.env.U_IDLOG) return; let s = ""; for (const [k, n] of __uM) s += JSON.stringify([${JSON.stringify(src)}, k === "\\u0000undefined" ? null : k, n]) + "\\n"; if (s) __uA(process.env.U_IDLOG, s); });
const __uRec = (v) => { const k = typeof v === "string" ? v : "\\u0000" + String(v); __uM.set(k, (__uM.get(k) ?? 0) + 1); };
`;
const PLAN = [
  { file: "modules/cognition/rrlp/rrlp.mjs", src: "rrlp", from: "PROTECTED.test(c.target)", to: "(__uRec(c.target), PROTECTED.test(c.target))", n: 1, required: true },
  { file: "modules/cognition/regeneration/regeneration.mjs", src: "regeneration", from: "!PROTECTED.test(i.id)", to: "!(__uRec(i.id), PROTECTED.test(i.id))", n: 1, required: true },
  { file: "modules/cognition/regeneration/regeneration.mjs", src: "regeneration", from: "ids.some((id) => PROTECTED.test(id))", to: "ids.some((id) => (__uRec(id), PROTECTED.test(id)))", n: 2, required: true },
  { file: "research/rge-01/agents.mjs", src: "rge01-guard", from: "REGEN_PROTECTED.test(c.target)", to: "(__uRec(c.target), REGEN_PROTECTED.test(c.target))", n: 1, required: false },
];
const instrumented = {};
for (const p of PLAN) {
  const f = path.join(work, p.file);
  if (!fs.existsSync(f)) { if (p.required) throw Error(`missing ${p.file}`); continue; }
  let s = fs.readFileSync(f, "utf8");
  const n = s.split(p.from).length - 1;
  if (n !== p.n) throw Error(`instrumentation mismatch in ${p.file}: expected ${p.n} x '${p.from}', found ${n}`);
  s = s.split(p.from).join(p.to);
  if (!s.startsWith("import { appendFileSync as __uA }")) s = HEADER(p.src) + s;
  fs.writeFileSync(f, s);
  instrumented[p.file] = (instrumented[p.file] ?? 0) + n;
}
// Original protection patterns, read from the exported (uninstrumented) commit.
const original = (file) => {
  const s = execFileSync("git", ["-C", repo, "show", `${fullCommit}:${file}`], { encoding: "utf8" });
  const m = s.match(/const PROTECTED = \/(.+)\/;/);
  if (!m) throw Error(`PROTECTED not found in ${file}`);
  return new RegExp(m[1]);
};
const OLD = { rrlp: original("modules/cognition/rrlp/rrlp.mjs"), regeneration: original("modules/cognition/regeneration/regeneration.mjs") };
OLD["rge01-guard"] = OLD.regeneration; // the guard calls regeneration's list (plus its own, stricter one)

// 3. Run the suites and research scripts.
const log = path.join(work, "ids.jsonl");
fs.writeFileSync(log, "");
const env = { ...process.env, U_IDLOG: log };
const find = (dir, re, acc = []) => { for (const e of fs.readdirSync(dir, { withFileTypes: true })) { const p = path.join(dir, e.name); if (e.isDirectory()) { if (e.name !== "node_modules") find(p, re, acc); } else if (re.test(e.name)) acc.push(p); } return acc; };
const tests = find(work, /\.test\.mjs$/).sort();
const runs = [];
const run = (label, args, cwd) => {
  const r = spawnSync(process.execPath, args, { cwd, env, encoding: "utf8", maxBuffer: 1 << 28, timeout: 900_000 });
  const pass = +(r.stdout.match(/^# pass (\d+)/m)?.[1] ?? NaN), fail = +(r.stdout.match(/^# fail (\d+)/m)?.[1] ?? NaN);
  runs.push({ label, exit: r.status, ...(Number.isNaN(pass) ? {} : { pass, fail }) });
};
run("node --test (all *.test.mjs under modules/ and research/)", ["--test", ...tests.map((t) => path.relative(work, t))], work);
for (const [label, rel] of [["crg-01 run.mjs", "research/crg-01/run.mjs"], ["crg-01 run_v2.mjs", "research/crg-01/run_v2.mjs"], ["rge-01 run.mjs", "research/rge-01/run.mjs"]])
  if (fs.existsSync(path.join(work, rel))) run(label, [path.basename(rel)], path.join(work, path.dirname(rel)));

// 4. Aggregate and evaluate.
const u = compile(loadSpec());
const agg = new Map();
for (const line of fs.readFileSync(log, "utf8").split("\n")) {
  if (!line) continue;
  const [src, id, n] = JSON.parse(line);
  const k = JSON.stringify([src, id]);
  agg.set(k, (agg.get(k) ?? 0) + n);
}
const ids = [...agg].map(([k, calls]) => {
  const [src, id] = JSON.parse(k);
  const old = typeof id === "string" && OLD[src].test(id) ? "protected" : "open";
  const now = checkTarget(u, id) ?? "open";
  return { src, id, calls, old, new: now, changed: (old === "open") !== (now === "open") };
}).sort((a, b) => (a.src < b.src ? -1 : a.src > b.src ? 1 : a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
const per = {};
for (const r of ids) { per[r.src] ??= { distinct: 0, calls: 0 }; per[r.src].distinct++; per[r.src].calls += r.calls; }
const result = {
  commit: fullCommit,
  instrumented,
  spec: { file: "schemas/invariants/U_V0.2.json", sha256: loadSpec().sha256, compiledDigest: u.digest },
  old_patterns: { rrlp: OLD.rrlp.source, regeneration: OLD.regeneration.source },
  runs,
  summary: { per_source: per, total_calls: ids.reduce((s, r) => s + r.calls, 0), distinct_pairs: ids.length,
    changed: ids.filter((r) => r.changed).map((r) => `${r.src}:${r.id}`), refused_by_steps_1_to_4: ids.filter((r) => r.new.startsWith("target_")).map((r) => `${r.src}:${r.id}`) },
  ids,
};
const body = JSON.stringify(result, null, 1);
const doc = { generated: { at: new Date().toISOString(), node: process.version, tool: "research/invariants/inventory/collect.mjs" }, result_sha256: sha256(body), result };
const text = JSON.stringify(doc, null, 1) + "\n";
if (out) fs.writeFileSync(out, text); else process.stdout.write(text);
console.error(`result_sha256 ${doc.result_sha256}  pairs ${ids.length}  changed ${result.summary.changed.length}  work ${work}`);
if (!process.argv.includes("--keep")) fs.rmSync(work, { recursive: true, force: true });
