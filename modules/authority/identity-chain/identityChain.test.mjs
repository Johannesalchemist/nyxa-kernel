import test from "node:test"; import assert from "node:assert/strict";
import { resolveChain, frameAllowed, frameOperation } from "./identityChain.mjs";
// Fixture = live state Server B, 2026-12-06 (secrets omitted).
const families = [{ root: "governed-dev", actors: ["chatgpt", "claude", "sophia"] }, { root: "silicon-dev", actors: ["chatgpt", "claude", "sophia"] }];
const channels = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-claude-bridge-bound": "claude", "data-codex-worker": "codex" };
const ari = { name: "openai-tunnel/main", command: "env -C /opt/x NYXA_DATA_DIR=/opt/nyxa-governed-memory-mcp-runtime/data-tunnel-v2 NYXA_AGENT_MODE=draft NYXA_DEVELOPMENT_ACTOR=chatgpt node dist/index.js" };
const mandates = [{ actor: "chatgpt" }, { actor: "claude" }];

test("IDC-01 Ari: mailbox 'ari' -> authority/execution 'chatgpt' -> governed-dev frames", () => {
  const r = resolveChain({ channels, transports: [ari], families, mandates });
  assert.ok(r.ok, r.problems.join());
  assert.deepEqual([r.rows[0].mailboxPrincipal, r.rows[0].authorityPrincipal, r.rows[0].executionIdentity], ["ari", "chatgpt", "chatgpt"]);
  assert.ok(r.rows[0].frames.includes("nyxa-dev-frame-v2-governed-dev-regular-chatgpt"));
});
test("IDC-02 frame_not_allowed: window '24h' and actor 'ari' are not frames", () => {
  assert.equal(frameAllowed(frameOperation({ root: "governed-dev", window: "24h", actor: "chatgpt" }), families), false);
  assert.equal(frameAllowed(frameOperation({ root: "governed-dev", window: "regular", actor: "ari" }), families), false);
  assert.equal(frameAllowed(frameOperation({ root: "rrlp", window: "regular", actor: "chatgpt" }), families), false);
  assert.equal(frameAllowed(frameOperation({ root: "governed-dev", window: "regular", actor: "chatgpt" }), families), true);
});
test("IDC-03 drift is detected: unmapped data dir, principal without frame, shared principal", () => {
  const bad = { name: "t", command: "NYXA_DATA_DIR=/x/data-new NYXA_DEVELOPMENT_ACTOR=ari" };
  const p = resolveChain({ channels, transports: [bad], families }).problems;
  assert.ok(p.includes("t:mailbox_principal_unmapped") && p.includes("t:authority_principal_has_no_frame"));
  const twin = { name: "u", command: "NYXA_DATA_DIR=/x/data-codex-worker NYXA_DEVELOPMENT_ACTOR=chatgpt" };
  assert.ok(resolveChain({ channels, transports: [ari, twin], families }).problems.includes("authority_principal_shared:chatgpt"));
});
