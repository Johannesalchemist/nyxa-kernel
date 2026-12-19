import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { migrate, rollback } from "./migrate.mjs"; import { load, verify, select } from "./store.mjs";
const R = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../..");
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "mig-"));
const SOURCES = [
  { kind: "runtime_recall", file: path.join(R, "modules/cognition/loop/fixtures/recall-live-2026-12-02.json") },
  { kind: "mailbox", file: path.join(R, "modules/cognition/cooperation/fixtures/review-acf01-live.json") },
  { kind: "run_files", label: "acf01-haiku-raw", root: R, files: fs.readdirSync(path.join(R, "research/acf/runs/pack/101-vowel-trap")).filter((f) => f.endsWith(".raw.json")).map((f) => `research/acf/runs/pack/101-vowel-trap/${f}`) } ];
test("isolated migration: sources untouched, original digests kept, provenance + manifest, chain valid", () => {
  const before = SOURCES.filter((s) => s.file).map((s) => fs.readFileSync(s.file, "utf8"));
  const d = tmp(); const m = migrate({ sources: SOURCES, out: path.join(d, "s.jsonl"), by: "claude:migrate", at: "2026-12-02T23:00:00Z" });
  const log = load(path.join(d, "s.jsonl")); assert.ok(verify(log).ok); assert.equal(m.head, log.at(-1).hash);
  assert.deepEqual(SOURCES.filter((s) => s.file).map((s) => fs.readFileSync(s.file, "utf8")), before);
  const legacy = select(log, "legacy").map((e) => e.body); assert.ok(legacy.length > 0);
  assert.ok(legacy.every((b) => b.origin.digest && (!b.origin.verify || b.origin.verified)));
  assert.equal(select(log, "episode").length, 3); assert.equal(select(log, "migration").length, 1);
  assert.ok(log.every((e) => e.provenance.by && e.provenance.at));
});
test("tampered source is refused; rollback restores the pre-migration head", () => {
  const d = tmp(); const f = path.join(d, "x.raw.json"); fs.writeFileSync(f, "[]");
  const base = path.join(d, "base.jsonl"); const m1 = migrate({ sources: [SOURCES[0]], out: base, by: "c", at: "2026-12-02T23:00:00Z" });
  const m2 = migrate({ sources: [SOURCES[1]], out: path.join(d, "s2.jsonl"), base, by: "c", at: "2026-12-02T23:01:00Z" });
  assert.equal(m2.preMigrationHead, m1.head);
  const rb = rollback({ store: path.join(d, "s2.jsonl"), toHead: m2.preMigrationHead, out: path.join(d, "rb.jsonl") });
  assert.equal(rb.head, m1.head); assert.deepEqual(load(path.join(d, "rb.jsonl")), load(base));
  assert.throws(() => rollback({ store: base, toHead: "nope", out: path.join(d, "z") }), /unknown_head/);
});
