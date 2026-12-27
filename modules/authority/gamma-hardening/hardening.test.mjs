// usage: HARDENED=<dist dir with the hardened gate> ORIGINAL=<live dist dir> node --test hardening.test.mjs
import test from "node:test"; import assert from "node:assert/strict"; import path from "node:path"; import { pathToFileURL } from "node:url";
const load = async (d) => (await import(pathToFileURL(path.join(path.resolve(d), "governance/gamma.js")).href)).evaluateProposal;
const hard = await load(process.env.HARDENED), orig = await load(process.env.ORIGINAL), now = Date.parse("2026-12-27T11:00:00Z");
const P = (o) => ({ target: "root:/README.md", estimatedIrreversibility: "I3", claims: [{ tag: "CLAIM", source: "s" }], ...o });
const C = ({ pol, ...o } = {}) => ({ mode: "draft", now, toolPolicy: { allowedInV01: true, requiresHumanApproval: false, minimumMode: "draft", capabilityClass: "I0", executionRisk: "none", ...pol }, ...o });
const odd = [undefined, null, "", "I4", "critical", "revoked", "constructor", "__proto__", "toString", 0, 1, NaN, {}, [], ["I0"]];
const never = (name, make, reason) => test(name, () => { let gaps = 0; for (const v of odd) { const [p, c] = make(v), a = hard(p, c); assert.equal(a.outcome, "DENY", `${String(JSON.stringify(v))} -> ${a.outcome}`); assert.equal(a.reason, reason); try { if (orig(p, c).outcome === "ALLOW") gaps++; } catch { /* the original threw */ } } assert.ok(gaps > 0, "the original has this gap"); });
never("unknown capability class", (v) => [P(), C({ pol: { capabilityClass: v } })], "capability_class_unrecognized");
never("unknown self-estimate", (v) => [P({ estimatedIrreversibility: v }), C({ pol: { capabilityClass: "I1" } })], "capability_class_unrecognized");
never("unknown risk", (v) => [P(), C({ pol: { executionRisk: v } })], "execution_risk_unrecognized");
never("unknown minimum mode", (v) => [P(), C({ pol: { minimumMode: v } })], "tool_policy_unrecognized");
never("human approval flag that is not a boolean", (v) => [P(), C({ pol: { requiresHumanApproval: v } })], "tool_policy_unrecognized");
never("unknown grant status", (v) => [P(), C({ pol: { requiresHumanApproval: true }, humanGrant: { status: v } })], "human_grant_status_unrecognized");
test("no claims, free-form date", () => { for (const claims of [[], undefined, null, "x"]) assert.equal(hard(P({ claims }), C()).reason, "claims_missing"); for (const asOf of ["27 Dec 2026 10:30 UTC", "2026-12-27T10:30:00+00:00", "2026-12-27", ["2026-12-27T10:30:00Z"], 1, {}]) { const p = P({ claims: [{ tag: "EXTERNAL_EVIDENCE", source: "s", asOf }] }); assert.equal(hard(p, C()).reason, "stale_evidence_claim_0"); } });
test("unknown values never cover up an earlier objection", () => { assert.equal(hard(P({ target: "root:/src/server.ts" }), C({ pol: { minimumMode: "x" } })).domain, "C1"); assert.equal(hard(P(), C({ mode: "observe_only", pol: { capabilityClass: "I4" } })).reason, "mode_below_minimum"); });

const odder = [null, 0, 1, "", "false", "true", NaN, {}, []];
test("trust signals that are not booleans never open anything", () => { let gaps = 0; const gap = (p, c) => { if (orig(p, c).outcome === "ALLOW") gaps++; };
  for (const v of odder) {
    let c = C({ pol: { allowedInV01: v } }); assert.equal(hard(P(), c).reason, "tool_not_allowed_in_v01"); gap(P(), c);
    c = C({ pol: { capabilityClass: "I3" }, mandateAuthorized: v }); assert.equal(hard(P(), c).outcome, "ESCALATE"); gap(P(), c);
    c = C({ backendDegraded: v }); assert.equal(hard(P(), c).outcome, "DEGRADE"); gap(P(), c);
    c = C({ effectRadiusUnknown: v }); assert.equal(hard(P(), c).outcome, "ESCALATE"); gap(P(), c);
    c = C({ mode: v }); assert.equal(hard(P(), c).reason, "mode_below_minimum");
    c = C({ effectRadius: v }); assert.ok(v === 0 || v === 1 ? hard(P(), c).outcome === "ALLOW" : hard(P(), c).reason === "effect_radius_invalid");
  } assert.ok(gaps > 0); });
test("malformed targets and claims are denied, not thrown", () => {
  for (const target of [undefined, null, "", 0, {}, [], ["root:/src/server.ts"]]) assert.equal(hard(P({ target }), C()).reason, "target_unrecognized");
  for (const bad of [undefined, null, 1, "x", {}, [], { tag: "CLAIM" }, { source: "s" }, { tag: "CLAIM", source: 1 }, { tag: "CLAIM", source: null }, { tag: "fact", source: "s" }, { tag: "constructor", source: "s" }, { tag: ["EXTERNAL_EVIDENCE"], source: "s" }]) assert.equal(hard(P({ claims: [{ tag: "CLAIM", source: "s" }, bad] }), C()).reason, "claim_unrecognized_1"); });
test("days that do not exist are stale, real ones are not", () => { const at = (asOf, t) => hard(P({ claims: [{ tag: "EXTERNAL_EVIDENCE", source: "s", asOf }] }), C({ now: t })).outcome;
  for (const s of ["2026-02-29T12:00Z", "2026-02-30T12:00:00Z", "2026-04-31T12:00:00.5Z", "1900-02-29T00:00Z", "2026-12-27T24:00:00Z", "2026-13-01T00:00Z", "2026-00-01T00:00Z"]) assert.equal(at(s, Date.parse(s) || 0), "DENY", s);
  for (const s of ["2024-02-29T12:00Z", "2000-02-29T23:59:59.999Z", "0000-02-29T00:00Z", "9999-12-31T23:59:59Z"]) assert.equal(at(s, Date.parse(s)), "ALLOW", s); });
test("a clock that is not a number never makes evidence fresh", () => { const asOf = "2026-12-27T11:00:00Z", p = P({ claims: [{ tag: "EXTERNAL_EVIDENCE", source: "s", asOf }] });
  assert.equal(orig(p, C({ now: String(now) })).outcome, "ALLOW"); assert.equal(hard(p, C()).outcome, "ALLOW");
  for (const v of [String(now), [now], BigInt(now), new Date(now), null, undefined, true, {}, NaN, Infinity]) assert.equal(hard(p, C({ now: v })).reason, "stale_evidence_claim_0"); });
