// Keeps institutional lessons alive: every lesson must name existing files, existing regression tests (by test-name prefix),
// resolvable acyclic dependencies and a blast radius. A deleted or renamed regression test fails this check.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import path from "node:path";
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..", "..");
const L = JSON.parse(fs.readFileSync(path.join(root, "docs/lessons/mailbox-worker-review-lessons.json"), "utf8"));
test("lessons registry: 8 review findings + EPIPE + H8 are all present", () => {
  const f = new Set(L.lessons.map((l) => l.finding));
  for (const x of ["M1", "M2", "M3", "H4", "M5", "H6", "M7", "H8", "EPIPE"]) assert.ok(f.has(x), x);
  assert.ok(fs.existsSync(path.join(root, L.status_model)));
});
test("lessons registry: files exist, regression tests exist, dependencies resolve without cycles, blast radius stated", () => {
  const ids = new Map(L.lessons.map((l) => [l.id, l]));
  for (const l of L.lessons) {
    assert.ok(l.rule && l.blast_radius, l.id);
    for (const f of l.files) assert.ok(fs.existsSync(path.join(root, f)), `${l.id} file ${f}`);
    assert.ok(l.tests.length > 0, l.id);
    for (const t of l.tests) { const [file, name] = t.split("::"); const src = fs.readFileSync(path.join(root, file), "utf8");
      assert.ok(src.includes(`test("${name}`), `${l.id} test ${t}`); }
    for (const d of l.depends_on) assert.ok(ids.has(d), `${l.id} -> ${d}`);
  }
  const seen = new Set(), stack = new Set(); const visit = (id) => { if (stack.has(id)) assert.fail(`cycle at ${id}`); if (seen.has(id)) return;
    stack.add(id); ids.get(id).depends_on.forEach(visit); stack.delete(id); seen.add(id); };
  L.lessons.forEach((l) => visit(l.id));
});
