// Ari's write contract is served through the authorised read path and cannot drift from the documented contract.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { inbox, WRITE_CONTRACT } from "./agentMailboxV1.mjs";
const C = JSON.parse(fs.readFileSync(new URL("../../authority/write-contracts/contracts.json", import.meta.url), "utf8"));
const ctx = { channel: "data-tunnel-v2", principalMap: { "data-tunnel-v2": "ari" } };
test("POS: any authenticated principal gets the contract via nyxa.agent.inbox {query:{contract:true}}, with a stable hash", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mbc-"));
  const r = await inbox(dir, { contract: true }, ctx); assert.equal(r.me, "ari"); assert.deepEqual(r.contract, WRITE_CONTRACT); assert.match(r.contract_sha256, /^[0-9a-f]{64}$/);
  assert.equal((await inbox(dir, { contract: true }, ctx)).contract_sha256, r.contract_sha256);
});
test("NEG: unauthenticated channel gets nothing; a wrong query names the wrapper and the contract switch", async () => {
  assert.equal((await inbox("/nonexistent", { contract: true }, { channel: "x", principalMap: {} })).error.code, "reader_unauthenticated");
  const e = await inbox("/nonexistent", { foo: 1 }, ctx); assert.equal(e.error.code, "query_invalid"); assert.match(e.error.hint, /contract:true/);
});
test("no drift: served contract matches contracts.json (actions, required keys, kinds, states, roles)", () => {
  const s = C.actions.nyxa_agent_message_send, t = C.actions.nyxa_agent_message_transition;
  assert.deepEqual(WRITE_CONTRACT.proposal_required, C.proposal.required);
  assert.deepEqual(WRITE_CONTRACT.send.payload_required, s.payload.required); assert.deepEqual(WRITE_CONTRACT.send.kind, s.payload.kind);
  assert.ok(s.payload.optional.every((k) => WRITE_CONTRACT.send.payload_optional.includes(k)));
  assert.deepEqual(WRITE_CONTRACT.transition.payload_required, t.payload.required); assert.deepEqual(WRITE_CONTRACT.transition.states, t.states);
  assert.equal(WRITE_CONTRACT.common.target, s.target); assert.equal(WRITE_CONTRACT.common.scope, s.scope);
});
