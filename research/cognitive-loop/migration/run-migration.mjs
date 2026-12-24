// WP3a real migration (isolated): live recall + mailbox review chain + all ACF-01 Haiku raw runs -> new store + manifest,
// then rollback proof. Sources read-only. Provenance: Claude Code, 2026-12-02. Usage: node run-migration.mjs
import fs from "node:fs"; import path from "node:path";
import { migrate, rollback } from "../../../modules/cognition/loop/migrate.mjs";
import { load, verify, select } from "../../../modules/cognition/loop/store.mjs";
const R = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../.."); const D = path.join(R, "research/cognitive-loop/migration");
const pack = "research/acf/runs/pack"; const files = fs.readdirSync(path.join(R, pack)).filter((d) => fs.statSync(path.join(R, pack, d)).isDirectory()).sort()
  .flatMap((d) => fs.readdirSync(path.join(R, pack, d)).filter((f) => f.endsWith(".raw.json")).sort().map((f) => `${pack}/${d}/${f}`));
const sources = [{ kind: "runtime_recall", file: path.join(R, "modules/cognition/loop/fixtures/recall-live-2026-12-02.json") },
  { kind: "mailbox", file: path.join(R, "modules/cognition/cooperation/fixtures/review-acf01-live.json") },
  { kind: "run_files", label: "acf01-haiku-raw", root: R, files }];
const before = sources.filter((s) => s.file).map((s) => fs.readFileSync(s.file, "utf8"));
const out = path.join(D, "store.jsonl"); const m = migrate({ sources, out, by: "claude:wp3a-migration", at: "2026-12-02T23:30:00Z" });
const log = load(out); const untouched = sources.filter((s) => s.file).every((s, i) => fs.readFileSync(s.file, "utf8") === before[i]);
const rb = rollback({ store: out, toHead: m.preMigrationHead, out: path.join(D, "rollback-proof.jsonl") });   // back to the real pre-migration head (null = empty store)
const rbLog = load(path.join(D, "rollback-proof.jsonl"));
const report = { head: m.head, length: m.length, sourcesUntouched: untouched, chainValid: verify(log).ok,
  counts: Object.fromEntries(["episode", "attribution", "legacy", "migration", "outcome", "decision"].map((k) => [k, select(log, k).length])),
  legacyVerified: select(log, "legacy").filter((e) => e.body.origin.verified).length,
  legacyUnverifiable: select(log, "legacy").filter((e) => !e.body.origin.verify).map((e) => e.body.origin.source),
  rollback: { toHead: m.preMigrationHead, length: rb.length, valid: verify(rbLog).ok, headMatches: m.preMigrationHead === null ? rbLog.length === 0 : rbLog.at(-1)?.hash === m.preMigrationHead } };
fs.writeFileSync(path.join(D, "REPORT.json"), JSON.stringify(report, null, 1)); console.log(JSON.stringify(report));
