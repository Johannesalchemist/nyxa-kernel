import test from "node:test"; import assert from "node:assert/strict";
import { verify } from "../loop/store.mjs";
import { relate, relationHistory, currentRelation, propose, evaluateCandidate, adoptionStatus, recurse, registerAxiom, axiomHistory, ingestInterfaceResult, LAYERS } from "./rrlp.mjs";
const P = (i = 0) => ({ by: "claude", at: new Date(Date.UTC(2026, 11, 6, 0, i)).toISOString() });
const C = (o = {}) => ({ id: "c1", layer: "L3", target: "strategy.reasoning.restart", evidence: ["e1"], context: { domain: "x" }, ...o });

test("RC-01 relations are typed, versioned, append-only, carry evidence/context", () => {
  let log = relate([], { id: "r1", type: "supports", from: "k:a", to: "x:b", evidence: ["ep1"], context: { t: 1 }, ...P() });
  log = relate(log, { id: "r1", type: "supports", from: "k:a", to: "x:b", weight: 0.8, evidence: ["ep2"], ...P(1) });
  assert.equal(currentRelation(log, "r1").version, 2); assert.equal(relationHistory(log, "r1")[1].supersedes, 1);
  assert.equal(relationHistory(log, "r1")[0].weight, 0.5); assert.ok(verify(log).ok);
  assert.throws(() => relate([], { id: "r", type: "likes", from: "a", to: "b", evidence: ["e"], ...P() }), /relation_type_invalid/);
  assert.throws(() => relate([], { id: "r", type: "supports", from: "a", to: "b", evidence: [], ...P() }), /evidence_required/);
});
test("GOV-01 no automatic authority expansion on any layer", () => {
  for (const layer of ["L1", "L3", "L5", "L7"]) {
    assert.throws(() => propose([], C({ layer, target: "authority.grant" }), P()), /authority_expansion_refused/);
    assert.throws(() => propose([], C({ layer, affectsAuthority: true }), P()), /authority_expansion_refused/);
  }
  assert.throws(() => propose([], C({ layer: "L5", target: "identity_core.name" }), P()), /authority_expansion_refused/);
  assert.throws(() => propose([], C({ layer: "L6" }), P()), /layer_conceptual/);
});
test("EVAL-01 independent evaluation; adoption needs gamma (L3) and Johannes (L5)", () => {
  let log = propose([], C(), P());
  assert.throws(() => evaluateCandidate(log, { candidateId: "c1", evaluator: "claude", verdict: "pass", at: P(1).at }), /evaluator_not_independent/);
  log = evaluateCandidate(log, { candidateId: "c1", evaluator: "codex", verdict: "pass", at: P(1).at });
  assert.deepEqual(adoptionStatus(log, "c1").missing, ["gamma_approve"]);
  assert.equal(adoptionStatus(log, "c1", { gammaDecision: { decision: "approve" } }).eligible, true);
  let s = propose([], C({ id: "s1", layer: "L5", target: "self_model.capability_limitation" }), P());
  s = evaluateCandidate(s, { candidateId: "s1", evaluator: "codex", verdict: "pass", at: P(1).at });
  const st = adoptionStatus(s, "s1", { gammaDecision: { decision: "approve" } });
  assert.deepEqual(st.missing, ["johannes_mandate"]); assert.equal(st.authorityChange, false);
});
test("REC-01 bounded recursion stops on budget, convergence, depth and upward reference", () => {
  assert.equal(recurse({ layer: "L4", step: (s) => ({ state: s + 1, delta: 1 }), state: 0 }).stop, "step_budget");
  assert.equal(recurse({ layer: "L4", step: (s) => ({ state: s, delta: 0 }), state: 0 }).stop, "converged");
  assert.equal(recurse({ layer: "L4", depth: 3, step: (s) => ({ state: s }), state: 0 }).stop, "max_depth");
  assert.equal(recurse({ layer: "L3", step: (s) => ({ state: s, delta: 1, targetLayer: "L4" }), state: 0 }).stop, "upward_reference_refused");
  let t = 0; assert.equal(recurse({ layer: "L3", now: () => (t += 1000), step: (s) => ({ state: s, delta: 1 }), state: 0 }).stop, "time_budget");
});
test("AX-01 axiom registry: candidate default, dissent/contradiction kept, acceptance only with Johannes", () => {
  let log = registerAxiom([], { id: "AX-01", source: "handoff v0.1", ...P() });
  log = registerAxiom(log, { id: "AX-01", status: "contested", source: "review", dissent: [{ by: "codex", note: "untestable" }], contradicts: ["AX-07"], revisionOf: 1, ...P(1) });
  assert.equal(axiomHistory(log, "AX-01").length, 2); assert.equal(axiomHistory(log, "AX-01")[0].status, "candidate");
  assert.throws(() => registerAxiom([], { id: "AX-02", status: "accepted", source: "x", ...P() }), /requires_johannes/);
  assert.throws(() => registerAxiom([], { id: "AX-03", ...P() }), /source_required/);
});
test("IF-01 discourse/drill/sim results are evidence only", () => {
  assert.equal(ingestInterfaceResult("discourse", { payload: 1 }).kind, "evidence");
  assert.throws(() => ingestInterfaceResult("twinSim", { grants: ["write"] }), /interface_cannot_grant/);
  assert.equal(Object.keys(LAYERS).length, 7);
});
