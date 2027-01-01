// Codex review Q1 (LOW): nesting beyond the depth limit must DENY, never pass.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { readOnlyDenial, collectProposals } = createRequire(import.meta.url)("./tailscaleIdentity.cjs");
const nest = (n, leaf) => { let v = leaf; for (let i = 0; i < n; i++) v = { x: v }; return v; };
const call = (n) => ({ name: "toolbox_execute", arguments: { name: "nyxa.agent.inbox", input: nest(n, { proposal: { actor: "juno" } }) } });
test("depth within limit: nested proposal denied as before", () => {
  assert.equal(readOnlyDenial("juno", call(2)), "read_only_actor_proposal_denied");
});
test("depth beyond limit: denied fail-closed (was: null at 6 levels)", () => {
  for (const n of [5, 6, 7, 8, 50]) assert.notEqual(readOnlyDenial("juno", call(n)), null, `n=${n}`);
  assert.equal(readOnlyDenial("juno", call(50)), "read_only_actor_depth_exceeded");
});
test("collectProposals marks truncation; clean shallow call is not truncated", () => {
  assert.equal(collectProposals(nest(50, {})).truncated, true);
  assert.equal(collectProposals({ a: { b: 1 } }).truncated, undefined);
  assert.equal(readOnlyDenial("juno", { name: "toolbox_execute", arguments: { name: "nyxa.agent.inbox", input: { query: { limit: 5 } } } }), null);
});
