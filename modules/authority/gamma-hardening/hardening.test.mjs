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
