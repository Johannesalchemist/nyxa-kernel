import test from "node:test"; import assert from "node:assert/strict";
import { registryManifest, COMPONENTS } from "./registryEpochV1.mjs";
const files = new Map(COMPONENTS.flatMap((c) => c.files).map((f) => [f, Buffer.from("content:" + f)]));
const rf = (m) => (p) => { if (!m.has(p)) throw Object.assign(new Error("x"), { code: "ENOENT" }); return m.get(p); };
const caps = ["nyxa.order.passport", "nyxa.experience.recall", "nyxa.evidence.newsroom", "nyxa.agent.inbox", "toolbox.x"].map((n) => ({ name: n, version: "1.0.0", risk: "read" }));
test("epoch is stable for identical code/registry and independent of order, time and restarts", () => {
  const a = registryManifest(caps, { readFile: rf(files), now: 1, startedAt: "s1" }), b = registryManifest([...caps].reverse(), { readFile: rf(files), now: 2, startedAt: "s2" });
  assert.equal(a.epoch, b.epoch); assert.match(a.epoch, /^[0-9a-f]{16}$/); assert.notEqual(a.process_started_at, b.process_started_at);
  assert.deepEqual(a.consistency, { missing_capabilities: [], missing_files: [] });
});
test("epoch changes when a component file, a capability version or the capability set changes", () => {
  const base = registryManifest(caps, { readFile: rf(files) }).epoch;
  const m2 = new Map(files); m2.set("/opt/nyxa-mailbox-worker/runner.mjs", Buffer.from("changed"));
  assert.notEqual(registryManifest(caps, { readFile: rf(m2) }).epoch, base);
  assert.notEqual(registryManifest(caps.map((c) => c.name === "nyxa.agent.inbox" ? { ...c, version: "1.1.0" } : c), { readFile: rf(files) }).epoch, base);
  assert.notEqual(registryManifest(caps.slice(1), { readFile: rf(files) }).epoch, base);
});
test("missing files and capabilities are reported, never thrown; contents never exposed", () => {
  const m3 = new Map(files); m3.delete("/etc/nyxa-agent-channels.json");
  const r = registryManifest(caps.filter((c) => c.name !== "nyxa.agent.inbox"), { readFile: rf(m3) });
  assert.deepEqual(r.consistency.missing_capabilities, ["nyxa.agent.inbox"]); assert.deepEqual(r.consistency.missing_files, ["/etc/nyxa-agent-channels.json"]);
  assert.ok(!JSON.stringify(r).includes("content:")); assert.equal(registryManifest(null, { readFile: () => { throw new Error("boom"); } }).capability_count, 0);
  const codex = r.components.find((c) => c.id === "codex_worker"); assert.equal(codex.principal, "codex"); assert.equal(codex.files.length, 3);
});
