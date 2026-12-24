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

// JUNO-BIND-01
const ch2 = { ...channels, "data-juno": "juno" };
const junoT = { name: "juno-tunnel", command: "env -C /opt/x NYXA_DATA_DIR=/opt/nyxa-governed-memory-mcp-runtime/data-juno NYXA_AGENT_MODE=draft NYXA_DEVELOPMENT_ACTOR=juno node dist/index.js" };
test("IDC-04 Juno: own mailbox principal, authority 'juno', NO frames and NO mandate history", () => {
  const r = resolveChain({ channels: ch2, transports: [ari, junoT], families, mandates });
  assert.ok(r.ok, r.problems.join());
  const j = r.rows.find((x) => x.transport === "juno-tunnel");
  assert.deepEqual([j.mailboxPrincipal, j.authorityPrincipal, j.frames.length], ["juno", "juno", 0]);
});
test("IDC-05 Juno must not gain authority: frame family listing juno or a past mandate is flagged; shared channel flagged", () => {
  const fam = [{ root: "governed-dev", actors: ["chatgpt", "claude", "sophia", "juno"] }];
  assert.ok(resolveChain({ channels: ch2, transports: [junoT], families: fam }).problems.includes("juno-tunnel:read_only_actor_has_authority"));
  assert.ok(resolveChain({ channels: ch2, transports: [junoT], families, mandates: [{ actor: "juno" }] }).problems.includes("juno-tunnel:read_only_actor_has_authority"));
  const stolen = { name: "x", command: "NYXA_DATA_DIR=/x/data-juno NYXA_DEVELOPMENT_ACTOR=chatgpt" };
  assert.ok(resolveChain({ channels: ch2, transports: [ari, stolen], families }).problems.includes("authority_principal_shared:chatgpt"));
});

// Codex review Q1 (MEDIUM): several authorities behind one mailbox principal must be flagged (fail-closed)
test("IDC-06 one mailbox principal bound to two authorities is flagged", () => {
  const a = { name: "j1", command: "NYXA_DATA_DIR=/x/data-juno NYXA_DEVELOPMENT_ACTOR=juno" };
  const b = { name: "j2", command: "NYXA_DATA_DIR=/x/data-juno NYXA_DEVELOPMENT_ACTOR=chatgpt" };
  const r = resolveChain({ channels: ch2, transports: [a, b], families });
  assert.equal(r.ok, false);
  assert.ok(r.problems.includes("mailbox_principal_multiple_authorities:juno"), r.problems.join());
});
test("IDC-07 regression: unique mailbox->authority mapping stays ok", () => {
  assert.ok(resolveChain({ channels: ch2, transports: [ari, junoT], families, mandates }).ok);
});
