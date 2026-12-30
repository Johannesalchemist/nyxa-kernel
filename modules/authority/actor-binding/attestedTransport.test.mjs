// JUNO-BIND-01: attested transport (request signature with the actor's own passport key) in the real bridge process.
import { test } from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { spawn } from "node:child_process"; import { generateKeyPairSync } from "node:crypto"; import { fileURLToPath, pathToFileURL } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)); const BRIDGE = path.join(HERE, "bridge-actor-bound.cjs"); const STUB = path.join(HERE, "stub");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nyxa-at-")); const lib = path.join(tmp, "lib"); fs.mkdirSync(lib);
const ATTDIR = path.join(HERE, "..", "actor-attestation");
fs.copyFileSync(path.join(ATTDIR, "actorAttestation.mjs"), path.join(lib, "actorAttestation.mjs"));
fs.copyFileSync(path.join(ATTDIR, "passkeyAuthorityV1.excerpt.js"), path.join(lib, "passkeyAuthorityV1.js")); fs.writeFileSync(path.join(lib, "package.json"), '{"type":"module"}');
const MOD = path.join(lib, "actorAttestation.mjs"); const A = await import(pathToFileURL(MOD));
const kp = () => generateKeyPairSync("ed25519"); const juno = kp(), juno2 = kp(), claude = kp(), rogue = kp();
const AUD = "nyxa-governed-backend:server-b"; const pem = (k) => k.publicKey.export({ type: "spki", format: "pem" });
const nowS = () => Math.floor(Date.now() / 1000);
const pp = (id, k, actor, o = {}) => ({ key_id: id, actor, public_key_pem: pem(k), actions: [A.TRANSPORT_ACTION], scope_prefixes: ["juno-read:/"], not_before: nowS() - 3600, not_after: nowS() + 86400, ...o });
const REG = path.join(tmp, "passports.json"); const NONCES = path.join(tmp, "nonces"); fs.mkdirSync(NONCES, { mode: 0o700 });
const writeReg = (revoked = []) => { fs.writeFileSync(REG, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: revoked, passports: [pp("juno-a", juno, "juno"), pp("juno-b", juno2, "juno"), pp("claude-t", claude, "claude")] })); fs.chmodSync(REG, 0o600); };
writeReg();
let portSeq = 39900 + Math.floor(Math.random() * 90);
function start(env = {}) {
  const port = portSeq++;
  const child = spawn(process.execPath, [BRIDGE], { env: { PATH: process.env.PATH, HOME: process.env.HOME, ...(process.env.NODE_PATH ? { NODE_PATH: process.env.NODE_PATH } : {}), BRIDGE_PORT: String(port), BRIDGE_BIND_HOST: "127.0.0.1",
    BRIDGE_MCP_RUNTIME_CWD: STUB, BRIDGE_MCP_DATA_DIR: tmp, BRIDGE_ATTESTED_ACTOR: "juno", BRIDGE_ATTESTED_PASSPORTS: REG, BRIDGE_ATTESTED_NONCE_DIR: NONCES,
    BRIDGE_ATTESTATION_MODULE: MOD, BRIDGE_ATTESTED_OWNER_UID: String(process.getuid()), ...env }, stdio: ["ignore", "pipe", "pipe"] });
  let out = ""; child.stdout.on("data", (d) => { out += d; }); child.stderr.on("data", (d) => { out += d; });
  const ready = new Promise((r) => { const iv = setInterval(() => { if (out.includes("broker_ready")) { clearInterval(iv); r(true); } }, 25); child.on("exit", (c) => { clearInterval(iv); r(c); }); });
  return { child, port, ready, log: () => out };
}
const sig = (o) => Buffer.from(JSON.stringify(A.signRequestAttestation({ keyId: "juno-a", actor: "juno", privateKey: juno.privateKey, audience: AUD, nowSeconds: nowS(), ...o }))).toString("base64url");
async function rpc(port, body, sid, o = {}) {
  const method = o.method ?? "POST"; const h = { "content-type": "application/json", accept: "application/json, text/event-stream" }; if (sid) h["mcp-session-id"] = sid;
  const att = o.header ?? (o.noSign ? undefined : sig({ method, path: "/mcp", session: sid ?? "", body: o.signBody ?? body, ...(o.sign ?? {}) })); if (att) h["x-nyxa-attestation"] = att;
  Object.assign(h, o.extra ?? {});
  const r = await fetch(`http://127.0.0.1:${port}/mcp`, { method, headers: h, body: method === "POST" ? JSON.stringify(body) : undefined });
  const text = await r.text(); const line = text.split("\n").find((l) => l.startsWith("data: ")); let json = null; try { json = JSON.parse(line ? line.slice(6) : text); } catch {}
  return { status: r.status, sid: r.headers.get("mcp-session-id"), json, header: att };
}
const init = { jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "juno", version: "0" } } };
const call = (id, name, args) => ({ jsonrpc: "2.0", id, method: "tools/call", params: { name, arguments: args } });
const payload = (r) => JSON.parse(r.json.result.content[0].text);
async function open(port, o = {}) { const r = await rpc(port, init, undefined, o); assert.equal(r.status, 200, JSON.stringify(r.json)); await rpc(port, { jsonrpc: "2.0", method: "notifications/initialized" }, r.sid, o); return r.sid; }

test("ATT-TRANSPORT startup: refuses non-read-only actor, binding conflict and relative config", async () => {
  for (const env of [{ BRIDGE_ATTESTED_ACTOR: "claude" }, { BRIDGE_ACTOR_BINDING_FILE: "/x.json" }, { BRIDGE_ATTESTED_PASSPORTS: "rel.json" }]) {
    const b = start(env); assert.notEqual(await b.ready, true); assert.match(b.log(), /attested_transport_invalid/);
  }
  fs.chmodSync(REG, 0o666); const b = start(); assert.notEqual(await b.ready, true); assert.match(b.log(), /passports_invalid:group_or_world_writable/); fs.chmodSync(REG, 0o600);
});

test("ATT-TRANSPORT: positive read as juno through signed requests, with Apache-style forwarding headers present", async (t) => {
  const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const x = { "x-forwarded-for": "198.51.100.7", via: "1.1 apache" };
  const sid = await open(b.port, { extra: x });
  const ok = payload(await rpc(b.port, call(2, "toolbox_list", {}), sid, { extra: x }));
  assert.deepEqual([ok.forwarded, ok.backend_actor], [true, "juno"]);
  assert.ok(fs.readdirSync(NONCES).length >= 3, "one nonce file per request");
  assert.match(b.log(), /"actor":"juno"/);
});

test("ATT-TRANSPORT: unauthenticated, spoofed, tampered, replayed, expired, wrong-binding requests are all 403", async (t) => {
  const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  assert.equal((await rpc(b.port, init, undefined, { noSign: true })).status, 403, "no header");
  assert.equal((await rpc(b.port, init, undefined, { header: "e30" })).status, 403, "empty object");
  assert.equal((await rpc(b.port, init, undefined, { header: "!!!" })).status, 403, "garbage");
  assert.equal((await rpc(b.port, init, undefined, { sign: { keyId: "rogue", privateKey: rogue.privateKey } })).status, 403, "unknown key");
  assert.equal((await rpc(b.port, init, undefined, { sign: { privateKey: rogue.privateKey } })).status, 403, "known key id, wrong private key");
  assert.equal((await rpc(b.port, init, undefined, { sign: { keyId: "claude-t", actor: "claude", privateKey: claude.privateKey } })).status, 403, "other actor's valid passport: process_actor_mismatch");
  assert.equal((await rpc(b.port, init, undefined, { sign: { keyId: "juno-a", actor: "claude" } })).status, 403, "actor substitution");
  assert.equal((await rpc(b.port, init, undefined, { signBody: { ...init, id: 99 } })).status, 403, "body tampered after signing");
  assert.equal((await rpc(b.port, init, undefined, { sign: { path: "/other" } })).status, 403, "signed for another path");
  assert.equal((await rpc(b.port, init, undefined, { sign: { method: "GET" } })).status, 403, "signed for another method");
  assert.equal((await rpc(b.port, init, undefined, { sign: { nowSeconds: nowS() - 300 } })).status, 403, "expired");
  assert.equal((await rpc(b.port, init, undefined, { sign: { ttlSeconds: 500 } })).status, 403, "ttl > 120 s");
  assert.equal((await rpc(b.port, init, undefined, { sign: { nowSeconds: nowS() + 900 } })).status, 403, "issued in the future");
  const first = await rpc(b.port, init); assert.equal(first.status, 200);
  assert.equal((await rpc(b.port, init, undefined, { header: first.header })).status, 403, "replay of an accepted request");
  const sid = first.sid; await rpc(b.port, { jsonrpc: "2.0", method: "notifications/initialized" }, sid);
  assert.equal((await rpc(b.port, call(5, "toolbox_list", {}), undefined, { sign: { session: sid } })).status, 403, "signed for a session but sent without the session header: digest mismatch");
  const h = sig({ method: "POST", path: "/mcp", session: "other-session", body: call(6, "toolbox_list", {}) });
  assert.equal((await rpc(b.port, call(6, "toolbox_list", {}), sid, { header: h })).status, 403, "signature bound to another session id");
  assert.match(b.log(), /"event":"transport_attestation_denied"/);
  assert.doesNotMatch(b.log(), /BEGIN|PRIVATE/);
});

test("ATT-TRANSPORT: revocation per request without restart; session takeover by a second juno key refused; rotation", async (t) => {
  writeReg(); const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const sid = await open(b.port);
  assert.equal((await rpc(b.port, call(2, "toolbox_list", {}), sid)).status, 200);
  const other = { sign: { keyId: "juno-b", privateKey: juno2.privateKey } };
  assert.equal((await rpc(b.port, call(3, "toolbox_list", {}), sid, other)).status, 403, "second valid key cannot take over the session");
  writeReg(["juno-a"]);
  assert.equal((await rpc(b.port, call(4, "toolbox_list", {}), sid)).status, 403, "existing session dies with the revoked key");
  assert.equal((await rpc(b.port, init)).status, 403, "no new session with the revoked key");
  assert.equal((await rpc(b.port, init, undefined, other)).status, 200, "rotation: key juno-b works immediately");
  fs.unlinkSync(REG);
  assert.equal((await rpc(b.port, init, undefined, other)).status, 403, "missing registry denies everything");
  writeReg(); assert.equal((await rpc(b.port, call(5, "toolbox_list", {}), sid)).status, 200, "restored by operator file");
  assert.match(b.log(), /"reason":"passport_revoked"/); assert.match(b.log(), /"event":"passport_registry_invalid"/);
});

test("ATT-TRANSPORT: attested juno stays read-only (writes, mandates, proposals, toolbox escalation denied before the backend)", async (t) => {
  writeReg(); const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const sid = await open(b.port); let id = 10;
  for (const [tool, args, reason] of [
    ["nyxa_propose_action", { proposal: { actor: "juno", action: "nyxa_agent_message_send" } }, "read_only_actor_tool_denied"],
    ["nyxa_apply_patch", {}, "read_only_actor_tool_denied"], ["nyxa_mandate_issue", {}, "read_only_actor_tool_denied"],
    ["nyxa_authority_request", { root: "governed-dev" }, "read_only_actor_tool_denied"], ["nyxa_human_grant_issue", {}, "read_only_actor_tool_denied"],
    ["toolbox_execute", { name: "nyxa.admin.stage", input: {} }, "read_only_actor_capability_denied"],
    ["toolbox_execute", { name: "nyxa.agent.inbox", input: { proposal: { actor: "juno" } } }, "read_only_actor_proposal_denied"],
  ]) { const r = await rpc(b.port, call(id++, tool, args), sid); const d = payload(r); assert.deepEqual([r.json.result.isError, d.policy_decision, d.reason, d.forwarded], [true, "DENY", reason, undefined], tool); }
  assert.equal(payload(await rpc(b.port, call(id++, "toolbox_execute", { name: "nyxa.agent.inbox", input: { query: { limit: 1 } } }), sid)).forwarded, true, "own inbox read allowed");
});

test("ATT-TRANSPORT E2E: the real Juno reference client (CLI) against the real bridge - positive read as juno, write tool denied", async (t) => {
  const kf = path.join(tmp, "e2e.key"); const kg = (await import("node:child_process")).spawnSync(process.execPath, [path.join(HERE, "..", "juno-binding", "client", "juno_client.mjs"), "keygen", "--out", kf, "--key-id", "juno-e2e"], { encoding: "utf8" });
  const pub = JSON.parse(kg.stdout); assert.doesNotMatch(kg.stdout + kg.stderr, /PRIVATE/);
  fs.writeFileSync(REG, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: [], passports: [pp("juno-e2e", { publicKey: { export: () => pub.public_key_pem } }, "juno")] })); fs.chmodSync(REG, 0o600);
  const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const run = (tool, args) => JSON.parse((await_spawn(process.execPath, [path.join(HERE, "..", "juno-binding", "client", "juno_client.mjs"), "call", "--url", `http://127.0.0.1:${b.port}/mcp`, "--key", kf, "--key-id", "juno-e2e", "--audience", AUD, "--tool", tool, "--args", JSON.stringify(args)])).stdout);
  const ok = run("toolbox_list", {}); assert.equal(ok.status, 200, JSON.stringify(ok)); assert.equal(JSON.parse(ok.json.result.content[0].text).backend_actor, "juno");
  const bad = run("nyxa_propose_action", { proposal: { actor: "juno", action: "nyxa_agent_message_send" } });
  assert.equal(JSON.parse(bad.json.result.content[0].text).reason, "read_only_actor_tool_denied");
  await new Promise((r) => setTimeout(r, 300));   // spawnSync blocked this loop: let the child's log pipe drain
  assert.match(b.log(), /"event":"session_bound"/); assert.match(b.log(), /"actor":"juno"/); assert.match(b.log(), /"event":"read_only_actor_denied"/);
});
import { spawnSync as await_spawn } from "node:child_process";

test("RATE: attested route answers 429 per client before attestation work; other clients keep access; one audit line per run", async (t) => {
  writeReg();   // earlier tests revoke keys
  const b = start({ BRIDGE_RATE_PER_SEC: "0.5", BRIDGE_RATE_BURST: "5" }); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const hit = async (xff) => (await rpc(b.port, init, undefined, { header: "e30", extra: { "x-forwarded-for": xff } })).status;
  const got = []; for (let i = 0; i < 8; i++) got.push(await hit(`10.9.9.${i}, 198.51.100.9`));   // spoofed first entry changes, the appended one does not
  assert.deepEqual(got, [403, 403, 403, 403, 403, 429, 429, 429]);
  assert.equal((b.log().match(/"rate_limited"/g) || []).length, 1);
  await open(b.port, { extra: { "x-forwarded-for": "198.51.100.10" } });
});

test("AUDIT: unknown session on POST/GET/DELETE and foreign key on GET/DELETE leave an audit entry", async (t) => {
  writeReg();   // earlier tests revoke keys
  const b = start(); t.after(() => b.child.kill("SIGTERM")); assert.equal(await b.ready, true, b.log());
  const sid = await open(b.port); const other = { sign: { keyId: "juno-b", privateKey: juno2.privateKey, body: undefined } };
  for (const method of ["POST", "GET", "DELETE"]) await rpc(b.port, call(3, "toolbox_list", {}), "no-such-session", { method, ...(method === "POST" ? {} : { sign: { body: undefined } }) });
  for (const method of ["GET", "DELETE"]) assert.equal((await rpc(b.port, null, sid, { method, ...other })).status, 403);
  assert.equal((await rpc(b.port, call(4, "toolbox_list", {}))).status, 400, "no session, not initialize");
  const ev = b.log().split("\n").filter((l) => l.startsWith("{")).map((l) => JSON.parse(l));
  assert.deepEqual(ev.filter((e) => e.event === "session_unknown").map((e) => e.method), ["POST", "GET", "DELETE"], b.log());
  assert.deepEqual(ev.filter((e) => e.event === "session_missing").map((e) => e.method), ["POST"]);
  assert.deepEqual(ev.filter((e) => e.event === "session_peer_mismatch").map((e) => e.method), ["GET", "DELETE"]);
});

test("RATE unit: refill, bounded keys, last forwarded entry, IPv6 /64", async () => {
  const { createRateLimiter, clientKey } = (await import("node:module")).createRequire(import.meta.url)("./tailscaleIdentity.cjs");
  const l = createRateLimiter({ ratePerSec: 1, burst: 2, maxKeys: 3 });
  assert.deepEqual([l.take("a", 0), l.take("a", 0), l.take("a", 0), l.take("a", 0), l.take("a", 1000)].map((r) => [r.ok, r.first]), [[true, false], [true, false], [false, true], [false, false], [true, false]]);
  for (const k of ["b", "c", "d", "e"]) l.take(k, 0); assert.equal(l.size(), 3);
  assert.throws(() => createRateLimiter({ ratePerSec: NaN, burst: 1 }));
  assert.equal(clientKey("1.2.3.4, 5.6.7.8", "127.0.0.1"), "5.6.7.8"); assert.equal(clientKey("evil", "::ffff:127.0.0.1"), "127.0.0.1"); assert.equal(clientKey(undefined, undefined), "unknown");
  assert.equal(clientKey("2001:db8:0:1::5", ""), clientKey("2001:db8:0:1:ffff::9", "")); assert.notEqual(clientKey("2001:db8:0:1::5", ""), clientKey("2001:db8:0:2::5", ""));
});
