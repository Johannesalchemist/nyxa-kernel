// Ari's write contract is served through the authorised read path and cannot drift from the documented contract.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { inbox, WRITE_CONTRACT, sendMessage, transition, loadMessage } from "./agentMailboxV1.mjs";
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
test("no drift (m-4a4e8a1f LOW): served keys, roles and transition rights equal what the server code enforces", () => {
  const src = fs.readFileSync(new URL("./agentMailboxV1.mjs", import.meta.url), "utf8");
  const sendKeys = JSON.parse(/const keys = (\[[^\]]+\]); const extra/.exec(src)[1]);
  assert.deepEqual([...WRITE_CONTRACT.send.payload_required, ...WRITE_CONTRACT.send.payload_optional].sort(), [...sendKeys].sort());
  assert.deepEqual(C.actions.nyxa_agent_message_send.payload.optional.slice().sort(), WRITE_CONTRACT.send.payload_optional.slice().sort());
  const trKeys = JSON.parse(/Object\.keys\(payload\)\.some\(\(k\) => !(\[[^\]]+\])\.includes/.exec(src)[1]);
  assert.deepEqual([...WRITE_CONTRACT.transition.payload_required, ...WRITE_CONTRACT.transition.payload_optional].sort(), [...trKeys].sort());
  assert.deepEqual(C.actions.nyxa_agent_message_transition.payload.optional, WRITE_CONTRACT.transition.payload_optional);
  const by = Function(`return ${/const BY = (\{[^}]+\});/.exec(src)[1]}`)();
  for (const [role, states] of Object.entries(WRITE_CONTRACT.transition.who)) for (const st of states.filter((x) => !x.includes("->"))) assert.equal(by[st], role, st);
  assert.equal(Object.keys(by).length, Object.values(WRITE_CONTRACT.transition.who).flat().filter((x) => !x.includes("->")).length);
  for (const r of ["claude", "codex", "ari"]) { assert.ok(WRITE_CONTRACT.send.to.includes(r), r); assert.ok(C.actions.nyxa_agent_message_send.payload.to.includes(r), r); }
});
test("no drift (m-c7119c0d LOW): served state graph == server NEXT; sender's COMPLETED->RUNNING exception holds in behaviour", async () => {
  const src = fs.readFileSync(new URL("./agentMailboxV1.mjs", import.meta.url), "utf8");
  const NEXT = Function(`return ${/const NEXT = (\{[\s\S]*?\});/.exec(src)[1]}`)();
  const nonTerminal = Object.fromEntries(Object.entries(NEXT).filter(([, v]) => v.length));
  assert.deepEqual(WRITE_CONTRACT.transition.states, nonTerminal); assert.deepEqual(C.actions.nyxa_agent_message_transition.states, nonTerminal);
  assert.ok(WRITE_CONTRACT.transition.who.sender.includes("COMPLETED->RUNNING"));
  const map = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude" }, base = { principalMap: map, decision: { outcome: "ALLOW" }, now: "2026-12-09T12:00:00Z" };
  const ari = () => ({ ...base, channel: "data-tunnel-v2", proposal: { actor: "chatgpt", n: Math.random() } }), cl = () => ({ ...base, channel: "data-claude-epoch-20261106", proposal: { actor: "claude", n: Math.random() } });
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "mbd-")); const m = await sendMessage(d, { to: "claude", task_id: "t", correlation_id: "c", kind: "request", body: "b" }, ari());
  const step = async (state, ctx, extra = {}) => transition(d, { message_id: m.id, state, expected_head_sha256: (await loadMessage(d, m.id)).head_sha256, ...extra }, ctx);
  await step("ACCEPTED", cl()); await step("RUNNING", cl()); await step("COMPLETED", cl(), { result: "r" });
  await assert.rejects(step("RUNNING", cl()), "the recipient cannot reopen its own completed work");
  await step("RUNNING", ari()); assert.equal((await loadMessage(d, m.id)).state, "RUNNING", "the sender may reject COMPLETED -> RUNNING");
  fs.rmSync(d, { recursive: true, force: true });
});
