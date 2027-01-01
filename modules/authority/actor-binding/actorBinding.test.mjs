// WP-A1-ACTOR-BINDING isolated tests. Mock tailscaled LocalAPI + stub backend.
import { test, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BRIDGE = path.join(HERE, "bridge-actor-bound.cjs");
const STUB = path.join(HERE, "stub");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nyxa-ab-"));
const SOCK = path.join(tmp, "ts.sock");
let whoisAnswer = "PEER_A"; // stable id the mock reports for any address, or null
let whoisDown = false;
let selfId = "SELFNODE01"; // StableID the mock reports for the bridge host itself, or null
const lapi = http.createServer((req, res) => {
  if (whoisDown) { req.socket.destroy(); return; }
  if (req.url.startsWith("/localapi/v0/status")) {
    if (selfId === null) { res.writeHead(503); return res.end(); }
    res.writeHead(200, { "content-type": "application/json" });
    return res.end(JSON.stringify({ Self: { ID: selfId } }));
  }
  if (!req.url.startsWith("/localapi/v0/whois?addr=") || whoisAnswer === null) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": "application/json" });
  res.end(JSON.stringify({ Node: { StableID: whoisAnswer }, UserProfile: { LoginName: "owner@example.test" } }));
});
await new Promise((r) => lapi.listen(SOCK, r));
after(() => { lapi.closeAllConnections(); lapi.close(); });

function writeBinding(name, obj, mode = 0o600) {
  const p = path.join(tmp, name);
  fs.writeFileSync(p, typeof obj === "string" ? obj : JSON.stringify(obj));
  fs.chmodSync(p, mode);
  return p;
}
const good = { version: 1, actor: "claude", localApiSocket: SOCK,
  allowedPeers: [{ nodeStableId: "PEERAAAA1" }, { nodeStableId: "PEERBBBB2" }] };

let portSeq = 39400 + Math.floor(Math.random() * 400);
function startBridge(env) {
  const port = portSeq++;
  const child = spawn(process.execPath, [BRIDGE], {
    env: { PATH: process.env.PATH, HOME: process.env.HOME, ...(process.env.NODE_PATH ? { NODE_PATH: process.env.NODE_PATH } : {}), BRIDGE_PORT: String(port),
      BRIDGE_BIND_HOST: "127.0.0.1", BRIDGE_MCP_RUNTIME_CWD: STUB, BRIDGE_MCP_DATA_DIR: tmp, ...env },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let out = "";
  child.stdout.on("data", (d) => { out += d; });
  child.stderr.on("data", (d) => { out += d; });
  const ready = new Promise((resolve) => {
    const iv = setInterval(() => { if (out.includes("broker_ready")) { clearInterval(iv); resolve(true); } }, 25);
    child.on("exit", (code) => { clearInterval(iv); resolve(code); });
  });
  return { child, port, ready, log: () => out };
}

async function rpc(port, body, sid) {
  const headers = { "content-type": "application/json", accept: "application/json, text/event-stream" };
  if (sid) headers["mcp-session-id"] = sid;
  const r = await fetch(`http://127.0.0.1:${port}/mcp`, { method: "POST", headers, body: JSON.stringify(body) });
  const text = await r.text();
  let json = null;
  const line = text.split("\n").find((l) => l.startsWith("data: "));
  try { json = JSON.parse(line ? line.slice(6) : text); } catch { /* non-json */ }
  return { status: r.status, sid: r.headers.get("mcp-session-id"), json };
}
const init = { jsonrpc: "2.0", id: 1, method: "initialize",
  params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "t", version: "0" } } };
async function open(port) {
  const r = await rpc(port, init);
  assert.equal(r.status, 200);
  await rpc(port, { jsonrpc: "2.0", method: "notifications/initialized" }, r.sid);
  return r.sid;
}
const call = (id, name, args) => ({ jsonrpc: "2.0", id, method: "tools/call", params: { name, arguments: args } });
const payload = (r) => JSON.parse(r.json.result.content[0].text);

test("startup fails closed: authority env without binding", async () => {
  const b = startBridge({ NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  assert.notEqual(await b.ready, true);
  assert.match(b.log(), /actor_binding_required_for_authority_route/);
});

for (const [name, obj, mode, code] of [
  ["extra-key", { ...good, extra: 1 }, 0o600, "shape"],
  ["bad-actor", { ...good, actor: "root" }, 0o600, "actor"],
  ["world-writable", good, 0o666, "group_or_world_writable"],
  ["no-peers", { ...good, allowedPeers: [] }, 0o600, "peers"],
  ["bad-json", "{", 0o600, "json"],
]) {
  test(`startup fails closed: invalid binding ${name}`, async () => {
    const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding(name + ".json", obj, mode) });
    assert.notEqual(await b.ready, true);
    assert.match(b.log(), new RegExp("actor_binding_invalid:" + code));
  });
}

test("startup fails closed: symlinked binding", async () => {
  const real = writeBinding("real.json", good);
  const link = path.join(tmp, "link.json");
  fs.symlinkSync(real, link);
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: link });
  assert.notEqual(await b.ready, true);
  assert.match(b.log(), /not_regular_file/);
});

test("review R1: bridge host itself in allowedPeers refuses start (device != agent)", async () => {
  selfId = "PEERAAAA1";
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding("self.json", good) });
  assert.notEqual(await b.ready, true);
  assert.match(b.log(), /self_node_not_allowed/);
  selfId = "SELFNODE01";
});

test("review R1: unknown host identity refuses start (fail closed)", async () => {
  selfId = null;
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding("noself.json", good) });
  assert.notEqual(await b.ready, true);
  assert.match(b.log(), /self_identity_unavailable/);
  selfId = "SELFNODE01";
});

test("bound bridge: identity, actor propagation, proposal mismatch, session takeover, LocalAPI outage", async (t) => {
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding("good.json", good),
    NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());

  whoisAnswer = "UNKNOWNNODE9";
  assert.equal((await rpc(b.port, init)).status, 403, "unknown tailnet node denied");
  whoisAnswer = null;
  assert.equal((await rpc(b.port, init)).status, 403, "unresolvable peer denied");

  // WP1 R2: proxied requests never count as transport-authenticated, even from an allowed node.
  whoisAnswer = "PEERAAAA1";
  for (const h of ["x-forwarded-for", "forwarded", "via", "x-real-ip"]) {
    const r = await fetch(`http://127.0.0.1:${b.port}/mcp`, { method: "POST", body: JSON.stringify(init),
      headers: { "content-type": "application/json", accept: "application/json, text/event-stream", [h]: "198.51.100.7" } });
    assert.equal(r.status, 403, "forwarded via " + h + " denied");
  }
  assert.match(b.log(), /"event":"forwarded_request_rejected"/);

  const sid = await open(b.port);
  const who = payload(await rpc(b.port, call(2, "stub_whoami", {}), sid));
  assert.equal(who.backend_actor, "claude", "backend env carries bound actor");

  const deny = await rpc(b.port, call(3, "nyxa_propose_action", { proposal: { actor: "chatgpt", action: "nyxa_apply_patch" } }), sid);
  const d = payload(deny);
  assert.equal(deny.json.result.isError, true);
  assert.deepEqual([d.policy_decision, d.domain, d.reason], ["DENY", "TRANSPORT_IDENTITY", "authenticated_actor_mismatch"]);
  assert.equal(d.forwarded, undefined, "mismatched proposal never forwarded");

  const missing = payload(await rpc(b.port, call(4, "nyxa_propose_action", {}), sid));
  assert.equal(missing.policy_decision, "DENY", "missing proposal denied");

  const ok = payload(await rpc(b.port, call(5, "nyxa_propose_action", { proposal: { actor: "claude", action: "x" } }), sid));
  assert.deepEqual([ok.forwarded, ok.proposal_actor, ok.backend_actor], [true, "claude", "claude"]);

  // Review R2: alternative governed paths carrying a proposal (toolbox wrapper, nesting, arrays).
  for (const [i, args] of [
    { name: "nyxa.dev.run_test", input: { proposal: { actor: "chatgpt", action: "nyxa_run_test" } } },
    { batch: [{ deep: { proposal: { actor: "sophia" } } }] },
    { input: { proposal: null } },
    { input: { proposal: [{ actor: "claude" }] } },
  ].entries()) {
    const r = payload(await rpc(b.port, call(20 + i, "toolbox_execute", args), sid));
    assert.equal(r.domain, "TRANSPORT_IDENTITY", "nested/alternative proposal path denied #" + i);
    assert.equal(r.forwarded, undefined);
  }
  const tb = payload(await rpc(b.port, call(30, "toolbox_execute", { name: "nyxa.dev.run_test", input: { proposal: { actor: "claude" } } }), sid));
  assert.equal(tb.forwarded, true, "matching toolbox proposal forwarded");
  const plain = payload(await rpc(b.port, call(31, "toolbox_list", {}), sid));
  assert.equal(plain.forwarded, true, "calls without proposals unaffected");

  whoisAnswer = "PEERBBBB2"; // also allowed, but did not open this session
  assert.equal((await rpc(b.port, call(6, "stub_whoami", {}), sid)).status, 403, "session takeover by other node denied");
  const r = await fetch(`http://127.0.0.1:${b.port}/mcp`, { method: "DELETE", headers: { "mcp-session-id": sid } });
  assert.equal(r.status, 403, "foreign node cannot delete session");

  whoisAnswer = "PEERAAAA1";
  whoisDown = true;
  assert.equal((await rpc(b.port, call(7, "stub_whoami", {}), sid)).status, 403, "LocalAPI outage fails closed");
  whoisDown = false;
  assert.equal((await rpc(b.port, call(8, "stub_whoami", {}), sid)).status, 200, "recovers after outage");
  assert.match(b.log(), /"event":"proposal_actor_denied"/);
  assert.match(b.log(), /"event":"session_peer_mismatch"/);
});

test("unbound legacy mode unchanged without authority env (regression)", async (t) => {
  const b = startBridge({});
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = null;
  const sid = await open(b.port);
  const who = payload(await rpc(b.port, call(2, "stub_whoami", {}), sid));
  assert.equal(who.backend_actor, null, "no actor without binding -> backend V2 frame mandates stay unusable");
});

// ---- JUNO-BIND-01: standalone read-only actor "juno" -------------------------------------------------------------------
const junoBinding = { version: 1, actor: "juno", localApiSocket: SOCK, allowedPeers: [{ nodeStableId: "JUNONODE01" }] };
test("JUNO-BIND: actor juno binds; read set forwarded with backend actor juno; everything else denied before the backend", async (t) => {
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding("juno.json", junoBinding),
    NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = "PEERAAAA1";                                   // claude's node is NOT juno's node
  assert.equal((await rpc(b.port, init)).status, 403, "spoof: a foreign (claude) tailnet node cannot speak as juno");
  whoisAnswer = "JUNONODE01";
  const sid = await open(b.port);
  const ok = payload(await rpc(b.port, call(2, "toolbox_list", {}), sid));
  assert.deepEqual([ok.forwarded, ok.backend_actor], [true, "juno"], "positive read call carries actor juno");
  const inbox = payload(await rpc(b.port, call(3, "toolbox_execute", { name: "nyxa.agent.inbox", input: { query: { limit: 1 } } }), sid));
  assert.equal(inbox.forwarded, true, "own inbox read allowed");
  for (const [i, p] of ["ARBEITSLISTE.md", "status/ORCHESTRATOR.md", "interfaces/TEAMREGELN.md"].entries()) {
    const r = payload(await rpc(b.port, call(40 + i, "nyxa_read_file", { path: "governed-dev:/experiments/artifact-exchange/" + p }), sid));
    assert.deepEqual([r.forwarded, r.backend_actor], [true, "juno"], "allowlisted path " + p);
  }
  const denyCases = [
    ["nyxa_propose_action", { proposal: { actor: "juno", action: "nyxa_agent_message_send" } }, "read_only_actor_tool_denied"],
    ["nyxa_apply_patch", {}, "read_only_actor_tool_denied"],
    ["nyxa_authority_request", { root: "governed-dev", window: "regular", purpose: "x" }, "read_only_actor_tool_denied"],
    ["nyxa_mandate_issue", {}, "read_only_actor_tool_denied"],
    ["nyxa_human_grant_issue", {}, "read_only_actor_tool_denied"],
    ["toolbox_execute", { name: "nyxa.admin.stage", input: {} }, "read_only_actor_capability_denied"],
    ["toolbox_execute", { name: "nyxa.agent.inbox", input: { proposal: { actor: "juno", action: "nyxa_agent_message_send" } } }, "read_only_actor_proposal_denied"],
    ["toolbox_execute", { batch: [{ name: "nyxa.agent.inbox" }] }, "read_only_actor_capability_denied"],
    ["nyxa_read_file", { path: "governed-dev:/authority-v1/mandate-canary.txt" }, "read_only_actor_path_denied"],
    ["nyxa_read_file", { path: "governed-dev:/experiments/artifact-exchange/../authority-v1/x" }, "read_only_actor_path_denied"],
    ["nyxa_read_file", { path: "governed-dev:/experiments/artifact-exchange/ARBEITSLISTE.md/" }, "read_only_actor_path_denied"],
    ["nyxa_read_file", { path: "/home/jo/nyxa-graph/graph.json" }, "read_only_actor_path_denied"],
    ["nyxa_read_file", { path: "governed-dev:/experiments/artifact-exchange/ARBEITSLISTE.md", extra: 1 }, "read_only_actor_path_denied"],
    ["nyxa_read_file", {}, "read_only_actor_path_denied"],
  ];
  for (const [i, [tool, args, reason]] of denyCases.entries()) {
    const r = await rpc(b.port, call(10 + i, tool, args), sid);
    const d = payload(r);
    assert.equal(r.json.result.isError, true, tool);
    assert.deepEqual([d.policy_decision, d.reason, d.forwarded], ["DENY", reason, undefined], `${tool} #${i}`);
  }
  assert.match(b.log(), /"event":"read_only_actor_denied"/);
  assert.match(b.log(), /"actor":"juno"/);
});

test("JUNO-BIND: revocation without restart - peer removed, binding deleted or actor swapped ends existing sessions at once", async (t) => {
  const file = writeBinding("juno-live.json", { ...junoBinding, allowedPeers: [{ nodeStableId: "JUNONODE01" }, { nodeStableId: "JUNONODE02" }] });
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: file, NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = "JUNONODE01";
  const sid = await open(b.port);
  assert.equal((await rpc(b.port, call(2, "toolbox_list", {}), sid)).status, 200);
  // 1. revoke this node by shortening the root-owned list
  writeBinding("juno-live.json", { ...junoBinding, allowedPeers: [{ nodeStableId: "JUNONODE02" }] });
  assert.equal((await rpc(b.port, call(3, "toolbox_list", {}), sid)).status, 403, "existing session dies with the revoked node");
  assert.equal((await rpc(b.port, init)).status, 403, "and no new session can be opened from it");
  // 2. actor swapped in the file (juno -> claude) must NOT re-bind a running bridge
  writeBinding("juno-live.json", { ...good, actor: "claude", allowedPeers: [{ nodeStableId: "JUNONODE01" }] });
  assert.equal((await rpc(b.port, call(4, "toolbox_list", {}), sid)).status, 403, "actor change: fail closed");
  // 3. invalid or deleted binding: deny everything
  writeBinding("juno-live.json", "{");
  assert.equal((await rpc(b.port, init)).status, 403, "invalid binding denies");
  fs.unlinkSync(file);
  assert.equal((await rpc(b.port, init)).status, 403, "missing binding denies");
  // 4. re-enrolment restores service only through the operator-owned file
  writeBinding("juno-live.json", junoBinding);
  assert.equal((await rpc(b.port, call(5, "toolbox_list", {}), sid)).status, 200, "restored by operator file");
  assert.match(b.log(), /"event":"binding_revoked_or_invalid"/);
});

// Codex review Q2 (MEDIUM): an open SSE stream must end when its identity is revoked (defined deadline = BRIDGE_REVALIDATE_INTERVAL_MS).
test("Q2: an OPEN SSE stream is closed within the revalidation deadline after the peer is revoked", async (t) => {
  const file = writeBinding("juno-sse.json", { ...junoBinding, allowedPeers: [{ nodeStableId: "JUNONODE01" }, { nodeStableId: "JUNONODE02" }] });
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: file, BRIDGE_REVALIDATE_INTERVAL_MS: "100", NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = "JUNONODE01";
  const sid = await open(b.port);
  const ac = new AbortController();
  const r = await fetch(`http://127.0.0.1:${b.port}/mcp`, { method: "GET", headers: { accept: "text/event-stream", "mcp-session-id": sid }, signal: ac.signal });
  assert.equal(r.status, 200, "stream opened while the node is valid");
  const reader = r.body.getReader();
  const ended = reader.read().then(() => "ended", () => "ended");
  writeBinding("juno-sse.json", { ...junoBinding, allowedPeers: [{ nodeStableId: "JUNONODE02" }] });      // revoke JUNONODE01
  const outcome = await Promise.race([ended, new Promise((res) => setTimeout(() => res("still-open"), 3000))]);
  ac.abort();
  assert.equal(outcome, "ended", "open stream must be terminated by the bridge, not left to the 300 s idle timeout");
  assert.match(b.log(), /"event":"session_identity_revoked"/);
});

test("Q2: a foreign peer hitting someone else's session id does NOT refresh that session's idle clock", async (t) => {
  const file = writeBinding("juno-idle.json", { ...junoBinding, allowedPeers: [{ nodeStableId: "JUNONODE01" }, { nodeStableId: "JUNONODE02" }] });
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: file, BRIDGE_SESSION_IDLE_TIMEOUT_MS: "600", BRIDGE_IDLE_SWEEP_INTERVAL_MS: "100", BRIDGE_REVALIDATE_INTERVAL_MS: "60000",
    NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = "JUNONODE01"; const sid = await open(b.port);
  whoisAnswer = "JUNONODE02";                                              // allowed node, but not the session owner
  for (let i = 0; i < 8; i++) { assert.ok([403, 404].includes((await rpc(b.port, call(20 + i, "toolbox_list", {}), sid)).status)); await new Promise((r) => setTimeout(r, 120)); }
  whoisAnswer = "JUNONODE01";
  assert.equal((await rpc(b.port, call(40, "toolbox_list", {}), sid)).status, 404, "owner's session expired by idle although the foreign peer kept knocking");
});

// Codex review Q3: allowed AND rejected calls are audited with the authenticated caller, tool and capability (no bodies).
test("Q3: audit records caller, tool, capability and outcome for allowed and for rejected calls; no arguments are logged", async (t) => {
  const b = startBridge({ BRIDGE_ACTOR_BINDING_FILE: writeBinding("juno-audit.json", junoBinding), NYXA_MANDATE_DATA_DIR: "/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1" });
  t.after(() => b.child.kill("SIGTERM"));
  assert.equal(await b.ready, true, b.log());
  whoisAnswer = "JUNONODE01"; const sid = await open(b.port);
  await rpc(b.port, call(2, "toolbox_execute", { name: "nyxa.agent.inbox", input: { query: { limit: 1 }, secretmarker: "NOT-IN-AUDIT" } }), sid);
  await rpc(b.port, call(3, "toolbox_execute", { name: "nyxa.admin.stage", input: {} }), sid);       // rejected before the backend
  const lines = b.log().split("\n").filter((l) => l.startsWith("{")).map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
  const fwd = lines.find((l) => l.event === "tool_call_forwarded" && l.capability === "nyxa.agent.inbox");
  assert.ok(fwd && fwd.caller === "JUNONODE01" && fwd.tool === "toolbox_execute" && fwd.actor === "juno", "allowed call audited with authenticated caller");
  assert.ok(lines.find((l) => l.event === "tool_call_result" && l.capability === "nyxa.agent.inbox" && l.outcome), "outcome audited");
  assert.ok(lines.find((l) => l.event === "read_only_actor_denied" && l.node === "JUNONODE01" && l.reason === "read_only_actor_capability_denied"), "rejection audited with caller and reason");
  assert.ok(!b.log().includes("NOT-IN-AUDIT"), "request bodies never reach the audit log");
});
