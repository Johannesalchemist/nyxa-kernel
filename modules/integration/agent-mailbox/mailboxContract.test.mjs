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
// C5 (m-d985514a): Ari's QUEUED->ACCEPTED escalated with effect_radius_unknown. Root cause reproduced with Ari's exact payload shape:
// expected_head_sha256 missing -> planTransition refuses -> server radius undefined -> gamma C5 ESCALATE (fail closed, correct).
// The contract already required the key; the fix is the documented failure mode, not a gamma or radius change.
import { radius } from "./agentMailboxV1.mjs";
test("C5 adversarial: radius is server-derived and 1 only for a valid, authorized, current-head transition; everything else stays unknown", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "c5-")), MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
  const c = (channel) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-09T12:00:00Z", proposal: { n: Math.random() } });
  const ari = c("data-tunnel-v2"), claude = c("data-claude-epoch-20261106"), codex = c("data-codex-worker");
  const m = await sendMessage(dir, { to: "ari", task_id: "t", correlation_id: "c5", kind: "request", body: "x" }, claude);
  const head = async () => (await loadMessage(dir, m.id)).head_sha256; const T = "nyxa_agent_message_transition";
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED" }, ari), undefined, "Ari's payload of m-d985514a (no expected_head) -> unknown radius");
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: await head() }, ari), 1, "same call with the head -> radius 1");
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: await head() }, codex), undefined, "unauthorized actor");
  assert.equal(await radius(dir, T, { message_id: m.id, state: "COMPLETED", expected_head_sha256: await head(), result: "r" }, ari), undefined, "wrong state");
  assert.equal(await radius(dir, T, { message_id: "m-" + "0".repeat(32), state: "ACCEPTED", expected_head_sha256: await head() }, ari), undefined, "missing message");
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: "a".repeat(64) }, ari), undefined, "stale/forged head");
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: await head(), radius: 0 }, ari), undefined, "caller-supplied radius is an extra key");
  const h0 = await head();
  // concurrency: two transitions on the same head -> exactly one wins, the other is a stale head (no fork)
  const rs = await Promise.allSettled([transition(dir, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: h0 }, ari), transition(dir, { message_id: m.id, state: "DECLINED", note: "n", expected_head_sha256: h0 }, ari)]);
  assert.equal(rs.filter((r) => r.status === "fulfilled").length, 1);
  assert.equal(await radius(dir, T, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: h0 }, ari), undefined, "replay on the consumed head");
  // sender side: CANCELLED by the sender is valid with the current head
  const m2 = await sendMessage(dir, { to: "ari", task_id: "t", correlation_id: "c5b", kind: "request", body: "x" }, claude);
  assert.equal(await radius(dir, T, { message_id: m2.id, state: "CANCELLED", note: "n", expected_head_sha256: (await loadMessage(dir, m2.id)).head_sha256 }, claude), 1);
  assert.ok(WRITE_CONTRACT.known_failures.some((f) => /C5/.test(f.cause) && /expected_head_sha256/.test(f.fix)), "documented in the served contract");
  fs.rmSync(dir, { recursive: true, force: true });
});
