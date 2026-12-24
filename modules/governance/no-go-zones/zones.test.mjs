import test from "node:test"; import assert from "node:assert/strict";
import { validate, load } from "./zones.mjs";
test("NGZ-01 Register ist gültig, nicht aktiviert, keine Zone VERIFIED", () => {
  const r = load(); assert.deepEqual(validate(r), []); assert.equal(r.activated, false);
  assert.ok(r.zones.every((z) => z.test_status !== "VERIFIED"));
});
test("NGZ-02 Validator lehnt Lücken ab", () => {
  const r = load();
  const bad = structuredClone(r); bad.zones[0].enforcement = []; assert.ok(validate(bad).length);
  const v = structuredClone(r); v.zones[0].test_status = "VERIFIED"; assert.ok(validate(v).some((x) => x.includes("verified_requires_codex")));
  const t = structuredClone(r); t.zones[0].test_status = "TESTED_LOCAL"; assert.ok(validate(t).some((x) => x.includes("tested_without_technical_layer")));
  const a = structuredClone(r); a.activated = true; assert.ok(validate(a).length);
});
test("NGZ-03 jede organisatorisch gesicherte Zone nennt eine Lücke", () => {
  for (const z of load().zones) if (z.test_status === "NOT_VERIFIED") assert.ok(z.gaps.length, z.id);
});
