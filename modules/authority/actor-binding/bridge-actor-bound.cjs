#!/usr/bin/env node
"use strict";
/**
 * NYXA Claude MCP Bridge V3 (candidate) -- transport-authenticated actor binding.
 * Baseline: /opt/nyxa-claude-mcp-bridge/bridge.cjs sha256 0492f1e1...57804 (V2).
 * WP-A1-ACTOR-BINDING, 2026-11-26 Europe/Berlin. Owner: Johannes Suess.
 * Generated with Claude Code (cloud session). Status: DRAFT / NOT DEPLOYED.
 *
 * Changes vs V2 (everything else unchanged):
 *  1. BRIDGE_ACTOR_BINDING_FILE pins exactly one actor + allowed Tailscale nodes.
 *  2. Every HTTP request is authenticated by tailscaled LocalAPI whois on the
 *     real TCP peer; unknown/unresolvable peers get 403 (fail closed).
 *  3. A session is bound to the node that initialized it (no session takeover).
 *  4. The backend child receives NYXA_DEVELOPMENT_ACTOR = bound actor, so the
 *     existing V2 server check (authenticated_actor_mismatch) has a trusted source.
 *  5. nyxa_propose_action whose proposal.actor != bound actor is denied at the
 *     bridge before forwarding (defense in depth; backend still re-checks).
 *  6. If authority env (mandate data dir / adapter) is configured, a valid
 *     binding is mandatory, otherwise the process refuses to start.
 * No effect path bypass: tools/list and permitted tools/call go verbatim to the
 * governed backend; this bridge implements no new capabilities.
 */
const { randomUUID } = require("node:crypto");
const { Client } = require("@modelcontextprotocol/sdk/client/index.js");
const { StdioClientTransport } = require("@modelcontextprotocol/sdk/client/stdio.js");
const { Server } = require("@modelcontextprotocol/sdk/server/index.js");
const { StreamableHTTPServerTransport } = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
const { createMcpExpressApp } = require("@modelcontextprotocol/sdk/server/express.js");
const { ListToolsRequestSchema, CallToolRequestSchema } = require("@modelcontextprotocol/sdk/types.js");
const { pathToFileURL } = require("node:url");
const { createHash } = require("node:crypto");
const { loadActorBinding, whois, authorizePeer, localSelfStableId, collectProposals, readOnlyDenial, READ_ONLY_ACTORS, createRateLimiter, clientKey } = require("./tailscaleIdentity.cjs");

const BIND_HOST = process.env.BRIDGE_BIND_HOST || "127.0.0.1";
if (BIND_HOST === "0.0.0.0" || BIND_HOST === "::") {
  throw new Error("BRIDGE_BIND_HOST must not be a wildcard");
}
const PORT = Number(process.env.BRIDGE_PORT || 39281);
if (!Number.isInteger(PORT) || PORT < 1 || PORT > 65535) {
  throw new Error("Invalid BRIDGE_PORT");
}
const MCP_RUNTIME_CWD = process.env.BRIDGE_MCP_RUNTIME_CWD || "/opt/nyxa-governed-memory-mcp-runtime";
const MCP_DATA_DIR = process.env.BRIDGE_MCP_DATA_DIR || "/opt/nyxa-governed-memory-mcp-runtime/data-claude-bridge";
const CHILD_AGENT_MODE = process.env.BRIDGE_CHILD_AGENT_MODE || null;
const CHILD_CONNECTOR_CONFIG = process.env.BRIDGE_CHILD_CONNECTOR_CONFIG || null;
const SESSION_IDLE_TIMEOUT_MS = Number(process.env.BRIDGE_SESSION_IDLE_TIMEOUT_MS || 300000);
const IDLE_SWEEP_INTERVAL_MS = Number(process.env.BRIDGE_IDLE_SWEEP_INTERVAL_MS || 60000);
if (!(SESSION_IDLE_TIMEOUT_MS > 0 && IDLE_SWEEP_INTERVAL_MS > 0)) {
  throw new Error("Invalid idle timeout");
}
const AUTHORITY_ENV_PRESENT =
  process.env.NYXA_MANDATE_DATA_DIR === '/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1' ||
  process.env.NYXA_AUTHORITY_ADAPTER_CONFIG === '/opt/nyxa-authority-v1/adapter.json';
const BINDING_FILE = process.env.BRIDGE_ACTOR_BINDING_FILE || null;
// Fail closed at startup: an authority-capable bridge must be actor-bound.
// JUNO-BIND-01 attested transport: identity = Ed25519 request signature (agent passport) instead of a Tailscale node. Read-only actors only.
const ATTESTED_ACTOR = process.env.BRIDGE_ATTESTED_ACTOR || null;
const ATTESTED = ATTESTED_ACTOR ? {
  passports: process.env.BRIDGE_ATTESTED_PASSPORTS || "", nonceDir: process.env.BRIDGE_ATTESTED_NONCE_DIR || "",
  module: process.env.BRIDGE_ATTESTATION_MODULE || "", ownerUid: process.env.BRIDGE_ATTESTED_OWNER_UID ? Number(process.env.BRIDGE_ATTESTED_OWNER_UID) : 0,
} : null;
if (ATTESTED) {
  if (process.env.BRIDGE_ACTOR_BINDING_FILE) throw new Error("attested_transport_invalid:binding_file_conflict");
  if (!READ_ONLY_ACTORS.has(ATTESTED_ACTOR)) throw new Error("attested_transport_invalid:actor_not_read_only");
  if (![ATTESTED.passports, ATTESTED.nonceDir, ATTESTED.module].every((v) => v.startsWith("/")) || !Number.isInteger(ATTESTED.ownerUid))
    throw new Error("attested_transport_invalid:config");
}
let ATT = null, LEDGER = null;   // loaded in main() (fail closed before listening)
if (AUTHORITY_ENV_PRESENT && !BINDING_FILE && !ATTESTED) {
  throw new Error("actor_binding_required_for_authority_route");
}
const BINDING = BINDING_FILE ? loadActorBinding(BINDING_FILE) : null;
const ACTOR = BINDING ? BINDING.actor : ATTESTED_ACTOR;

const sessions = new Map();
let closing = false;
let backendReady = false;

function childEnv() {
  const env = { NYXA_DATA_DIR: MCP_DATA_DIR };
  if (CHILD_AGENT_MODE) env.NYXA_AGENT_MODE = CHILD_AGENT_MODE;
  if (CHILD_CONNECTOR_CONFIG) env.NYXA_CONNECTOR_CONFIG = CHILD_CONNECTOR_CONFIG;
  if (process.env.NYXA_MANDATE_DATA_DIR === '/opt/nyxa-governed-memory-mcp-runtime/data-authority-v1')
    env.NYXA_MANDATE_DATA_DIR = process.env.NYXA_MANDATE_DATA_DIR;
  if (process.env.NYXA_AUTHORITY_ADAPTER_CONFIG === '/opt/nyxa-authority-v1/adapter.json')
    env.NYXA_AUTHORITY_ADAPTER_CONFIG = process.env.NYXA_AUTHORITY_ADAPTER_CONFIG;
  // R9: one-click lifecycle + attestation (observe) for the bound backend; each value pinned exactly, never free-form.
  const PINNED = { NYXA_AUTHORITY_LIFECYCLE_DIR: ['/var/lib/nyxa-authority-lifecycle'], NYXA_ACTOR_ATTESTATION_MODE: ['off', 'observe', 'required'],
    NYXA_AGENT_PASSPORTS: ['/etc/nyxa-authority/agent-passports.json'], NYXA_ATTESTATION_NONCE_DIR: ['/var/lib/nyxa-attestation/nonces'],
    NYXA_ATTESTATION_OBSERVE_LOG: ['/var/lib/nyxa-attestation/observe.jsonl'], NYXA_PASSPORTS_OWNER_UID: ['0'] };
  for (const [k, allowed] of Object.entries(PINNED)) if (allowed.includes(process.env[k])) env[k] = process.env[k];
  // Process-level authenticated actor: sourced only from the pinned binding.
  if (ACTOR) env.NYXA_DEVELOPMENT_ACTOR = ACTOR;
  return env;
}
const backendTransport = new StdioClientTransport({
  command: "node",
  args: ["dist/index.js"],
  cwd: MCP_RUNTIME_CWD,
  env: childEnv(),
});
const backend = new Client(
  { name: "nyxa-claude-bridge-broker", version: "3.0.0-candidate" },
  { capabilities: {} }
);

function audit(event, fields) {
  console.log(JSON.stringify({ at: new Date().toISOString(), event, actor: ACTOR, ...fields }));
}

/** Transport authentication: returns verified node id, or null when unbound legacy mode. */
// R2/WP1: a request that passed through a proxy carries the proxy's tailnet identity, not the
// originator's. Forwarding markers mean the transport identity is NOT the agent identity.
const FORWARDING_HEADERS = ["forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-real-ip", "via"];
// JUNO-BIND-01: revocation without restart. The binding file is re-read on every request (it is small and root-owned); a missing,
// invalid or actor-changed file denies EVERYTHING (fail closed), a shortened peer list takes effect for existing sessions at once.
function liveBinding() {
  if (!BINDING) return null;
  try { const b = loadActorBinding(BINDING_FILE); return b.actor === BINDING.actor ? b : null; } catch { return null; }
}
// Attested transport: every request carries X-Nyxa-Attestation (base64url JSON, <= 4 KiB), bound to method, path, session id and body hash.
// The passport registry is re-read per request (revocation / rotation without restart). A failing reload denies everything.
async function authenticateAttested(req) {
  const h = req.headers["x-nyxa-attestation"];
  if (typeof h !== "string" || h.length > 4096) { audit("attestation_missing", {}); return null; }
  let attestation; try { attestation = JSON.parse(Buffer.from(h, "base64url").toString("utf8")); } catch { audit("attestation_unparseable", {}); return null; }
  let registry; try { registry = ATT.loadPassports(ATTESTED.passports, { requiredOwnerUid: ATTESTED.ownerUid }); } catch (e) { audit("passport_registry_invalid", { reason: e && e.message }); return null; }
  const r = ATT.verifyRequestAttestation({ method: req.method, path: String(req.originalUrl || req.url).split("?")[0], session: String(req.headers["mcp-session-id"] || ""),
    body: req.body, attestation, registry, ledger: LEDGER, nowSeconds: Math.floor(Date.now() / 1000), boundActor: ATTESTED_ACTOR });
  if (!r.ok) { audit("transport_attestation_denied", { reason: r.reason, caller_authenticated: false, claimed_key_id: typeof attestation?.key_id === "string" ? attestation.key_id.slice(0, 80) : null }); return null; }
  audit("transport_attestation_ok", { caller: "key:" + r.keyId, method: req.method });
  return { nodeStableId: "key:" + r.keyId };
}
async function authenticate(req) {
  if (ATTESTED) return authenticateAttested(req);
  if (!BINDING) return { nodeStableId: null };
  const LIVE = liveBinding();
  if (!LIVE) { audit("binding_revoked_or_invalid", {}); return null; }
  const fwd = FORWARDING_HEADERS.find((h) => req.headers[h] !== undefined);
  if (fwd) {
    audit("forwarded_request_rejected", { header: fwd });
    return null;
  }
  const peer = await whois(LIVE.localApiSocket, req.socket.remoteAddress, req.socket.remotePort);
  const node = authorizePeer(LIVE, peer);
  if (!node) {
    audit("transport_identity_denied", { peer: peer ? peer.nodeStableId : "unresolved" });
    return null;
  }
  return { nodeStableId: node };
}
function denyIdentity(res, code) {
  res.status(403).json({ jsonrpc: "2.0", error: { code: -32003, message: code }, id: null });
}

// Q2 (MEDIUM): looking a session up must NOT refresh its idle clock; only a request whose identity matches the session owner does (touchSession).
function sessionEntry(sid) { return sessions.get(sid); }
function touchSession(s) { if (s) s.lastActivityAt = Date.now(); }
async function cleanupSession(sid, reason) {
  const entry = sessions.get(sid);
  if (!entry || entry.cleanedUp) return;
  entry.cleanedUp = true;
  sessions.delete(sid);
  try { await entry.front.close(); } catch (_) { /* already closed */ }
  try { await entry.transport.close(); } catch (_) { /* already closed */ }
  console.log("bridge_session_cleaned_up", sid, reason);
}
async function closeAll(reason) {
  await Promise.all([...sessions.keys()].map((sid) => cleanupSession(sid, reason)));
}

// Review fix R2: every proposal reachable in the arguments (direct, toolbox-wrapped or
// otherwise nested) must name the bound actor; nyxa_propose_action must carry one.
function proposalActorMismatch(params) {
  if (!ACTOR || !params) return false;
  const found = collectProposals(params.arguments);
  if (found.truncated) return true; // fail-closed: nesting too deep to prove every proposal names the bound actor
  if (params.name === "nyxa_propose_action" && found.length === 0) return true;
  return found.some((p) => !p || typeof p !== "object" || Array.isArray(p) || p.actor !== ACTOR);
}

async function createSession(nodeStableId) {
  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: () => randomUUID(),
    onsessioninitialized: (sid) => {
      sessions.set(sid, {
        front, transport, lastActivityAt: Date.now(), cleanedUp: false, nodeStableId
      });
      console.log("bridge_session_initialized", sid);
      audit("session_bound", { session: sid, node: nodeStableId });
    },
    onsessionclosed: (sid) => {
      cleanupSession(sid, "client_closed").catch((err) =>
        console.error("bridge_session_close_failed", err && err.message)
      );
    },
  });
  const front = new Server(
    { name: "nyxa-governed-memory-mcp", version: "0.1.1" },
    {
      capabilities: { tools: {} },
      instructions:
        "NYXA is deny-by-default. Only the governed underlying MCP tools execute. " +
        "Server route preflight never grants execution authority. " +
        "Do not bypass the existing NYXA capability gate or human authority.",
    }
  );
  front.setRequestHandler(ListToolsRequestSchema, async (req) => {
    if (!backendReady) throw new Error("governed_backend_unavailable");
    const params = req.params && req.params.cursor ? { cursor: req.params.cursor } : undefined;
    return await backend.listTools(params);
  });
  front.setRequestHandler(CallToolRequestSchema, async (req) => {
    if (!backendReady) throw new Error("governed_backend_unavailable");
    const ro = ACTOR && readOnlyDenial(ACTOR, req.params);
    if (ro) {
      audit("read_only_actor_denied", { node: nodeStableId, tool: req.params && req.params.name, reason: ro });
      return { isError: true, content: [{ type: "text", text: JSON.stringify({ policy_decision: "DENY", domain: "TRANSPORT_IDENTITY", reason: ro }) }] };
    }
    if (proposalActorMismatch(req.params)) {
      audit("proposal_actor_denied", { node: nodeStableId, tool: req.params.name });
      return {
        isError: true,
        content: [{ type: "text", text: JSON.stringify({
          policy_decision: "DENY", domain: "TRANSPORT_IDENTITY", reason: "authenticated_actor_mismatch" }) }],
      };
    }
    // Q3 (Audit): every forwarded call is auditable with the AUTHENTICATED caller (node/key id of the verified transport identity), tool and
    // capability name, plus the outcome - including rejections that happen below the bridge (mailbox gates). No arguments/bodies are logged.
    const cap = req.params && req.params.name === "toolbox_execute" && req.params.arguments && typeof req.params.arguments.name === "string" ? req.params.arguments.name.slice(0, 80) : undefined;
    const base = { caller: nodeStableId, tool: req.params && req.params.name, capability: cap };
    audit("tool_call_forwarded", base);
    try {
      const out = await backend.callTool(req.params);
      let reason; if (out && out.isError === true) { try { reason = String(JSON.parse(out.content?.[0]?.text ?? "{}").reason ?? "backend_error").slice(0, 80); } catch { reason = "backend_error"; } }
      audit("tool_call_result", { ...base, outcome: out && out.isError === true ? "error_or_denied" : "ok", reason });
      return out;
    } catch (err) {
      audit("tool_call_result", { ...base, outcome: "exception", reason: String(err && err.message).slice(0, 80) });
      throw err;
    }
  });
  await front.connect(transport);
  return { front, transport };
}

const app = BIND_HOST === "127.0.0.1"
  ? createMcpExpressApp()
  : createMcpExpressApp({ host: BIND_HOST, allowedHosts: [BIND_HOST] });

// Codex m-9584d614 (HIGH): the attested route is public, so requests are limited per client address before any signature, registry or
// nonce work. Apache 2.4 on the host has no request-rate module; mod_ratelimit only limits bandwidth. Other (tailnet) modes are unchanged.
if (ATTESTED) {
  const limiter = createRateLimiter({ ratePerSec: Number(process.env.BRIDGE_RATE_PER_SEC || 2), burst: Number(process.env.BRIDGE_RATE_BURST || 40) });
  app.use((req, res, next) => {
    const client = clientKey(req.headers["x-forwarded-for"], req.socket.remoteAddress); const r = limiter.take(client);
    if (r.ok) return next();
    if (r.first) audit("rate_limited", { client });
    res.set("Retry-After", "5").status(429).json({ jsonrpc: "2.0", error: { code: -32029, message: "rate_limited" }, id: null });
  });
}
app.post("/mcp", async (req, res) => {
  const ident = await authenticate(req);
  if (!ident) return denyIdentity(res, "transport_identity_denied");
  if (!backendReady) {
    res.set("Retry-After", "5").status(503).json({
      jsonrpc: "2.0", error: { code: -32000, message: "Backend unavailable" }, id: null
    });
    return;
  }
  const sid = req.headers["mcp-session-id"];
  const existing = sid ? sessionEntry(sid) : null;
  if (sid && !existing) {
    audit("session_unknown", { session: String(sid).slice(0, 80), node: ident.nodeStableId, method: req.method });
    res.status(404).json({ jsonrpc: "2.0", error: { code: -32001, message: "Session not found" }, id: null });
    return;
  }
  if (existing && existing.nodeStableId !== ident.nodeStableId) {
    audit("session_peer_mismatch", { session: sid, node: ident.nodeStableId });
    return denyIdentity(res, "session_peer_mismatch");
  }
  touchSession(existing);
  if (!sid && (req.body?.method !== "initialize" || req.body?.jsonrpc !== "2.0")) {
    audit("session_missing", { node: ident.nodeStableId, method: req.method });
    res.status(400).json({ jsonrpc: "2.0", error: { code: -32600, message: "Initialize first" }, id: null });
    return;
  }
  let session = existing;
  try {
    if (!session) session = await createSession(ident.nodeStableId);
    await session.transport.handleRequest(req, res, req.body);
  } catch (err) {
    console.error("bridge_http_handler_error", err && err.message);
    if (!res.headersSent) res.status(500).json({
      jsonrpc: "2.0", error: { code: -32603, message: "Bridge error" }, id: null
    });
    if (!sid && !session?.transport?.sessionId && session) {
      try { await session.front.close(); } catch (_) { /* noop */ }
    }
  }
});
async function sessionScoped(req, res, missingStatus, label) {
  const ident = await authenticate(req);
  if (!ident) return denyIdentity(res, "transport_identity_denied");
  const sid = req.headers["mcp-session-id"];
  const s = sid ? sessionEntry(sid) : null;
  if (!s) {
    audit(sid ? "session_unknown" : "session_missing", { session: sid ? String(sid).slice(0, 80) : undefined, node: ident.nodeStableId, method: req.method });
    res.status(missingStatus).json({ jsonrpc: "2.0", error: { code: missingStatus === 404 ? -32001 : -32000,
      message: missingStatus === 404 ? "Session not found" : "No valid session" }, id: null });
    return;
  }
  if (s.nodeStableId !== ident.nodeStableId) {
    audit("session_peer_mismatch", { session: sid, node: ident.nodeStableId, method: req.method });
    return denyIdentity(res, "session_peer_mismatch");
  }
  touchSession(s);
  try { await s.transport.handleRequest(req, res); }
  catch (e) {
    console.error(label, e && e.message);
    if (!res.headersSent) res.status(500).end();
  }
}
app.get("/mcp", (req, res) => sessionScoped(req, res, 400, "bridge_get_error"));
app.delete("/mcp", (req, res) => sessionScoped(req, res, 404, "bridge_delete_error"));

const sweepTimer = setInterval(() => {
  const now = Date.now();
  for (const [sid, s] of sessions) {
    if (now - s.lastActivityAt > SESSION_IDLE_TIMEOUT_MS) {
      cleanupSession(sid, "idle_timeout").catch(() => {});
    }
  }
}, IDLE_SWEEP_INTERVAL_MS);
sweepTimer.unref();

// Q2 (MEDIUM): an open SSE stream authenticated once must not outlive the identity. Every REVALIDATE_INTERVAL_MS (default 15 s = the
// defined revocation deadline) every session's identity is checked against the live registry/binding; revoked, expired, unknown,
// registry unreadable or binding invalid/actor-changed -> the session (and its stream) is closed. Fail closed.
const REVALIDATE_INTERVAL_MS = Number(process.env.BRIDGE_REVALIDATE_INTERVAL_MS || 15000);
if (!(REVALIDATE_INTERVAL_MS >= 50 && REVALIDATE_INTERVAL_MS <= 300000)) throw new Error("Invalid BRIDGE_REVALIDATE_INTERVAL_MS");
function sessionIdentityStillValid(s) {
  if (ATTESTED) {
    let registry; try { registry = ATT.loadPassports(ATTESTED.passports, { requiredOwnerUid: ATTESTED.ownerUid }); } catch { return false; }
    const keyId = String(s.nodeStableId || "").startsWith("key:") ? s.nodeStableId.slice(4) : null;
    const pp = keyId && registry.byKey.get(keyId); const now = Math.floor(Date.now() / 1000);
    return !!pp && !pp.revoked && pp.actor === ATTESTED_ACTOR && now >= pp.notBefore && now < pp.notAfter;
  }
  if (BINDING) { const live = liveBinding(); return !!live && live.allowedPeers.some((p) => p.nodeStableId === s.nodeStableId); }
  return true;
}
const revalidateTimer = setInterval(() => {
  for (const [sid, s] of sessions) {
    let ok = false; try { ok = sessionIdentityStillValid(s); } catch { ok = false; }
    if (!ok) { audit("session_identity_revoked", { session: sid, node: s.nodeStableId }); cleanupSession(sid, "identity_revoked").catch(() => {}); }
  }
}, REVALIDATE_INTERVAL_MS);
revalidateTimer.unref();

async function shutdown(reason, code) {
  if (closing) return;
  closing = true;
  clearInterval(sweepTimer); clearInterval(revalidateTimer);
  backendReady = false;
  console.log("bridge_shutdown", reason);
  await closeAll(reason);
  try { await backend.close(); } catch (_) { /* noop */ }
  process.exit(code);
}
async function main() {
  backend.onerror = (err) => console.error("bridge_backend_error", err && err.message);
  backend.onclose = () => {
    if (!closing) {
      console.error("bridge_backend_disconnected");
      shutdown("backend_disconnected", 1).catch(() => process.exit(1));
    }
  };
  if (ATTESTED) {
    ATT = await import(pathToFileURL(ATTESTED.module).href);
    ATT.loadPassports(ATTESTED.passports, { requiredOwnerUid: ATTESTED.ownerUid });   // fail closed at start
    LEDGER = ATT.createNonceLedger(ATTESTED.nonceDir);
  }
  if (BINDING) {
    // Review fix R1: refuse to start if the bridge host itself is an allowed peer, or if
    // the host identity cannot be established (fail closed before the backend starts).
    const self = await localSelfStableId(BINDING.localApiSocket);
    if (!self) throw new Error("actor_binding_invalid:self_identity_unavailable");
    if (BINDING.allowedPeers.some((p) => p.nodeStableId === self))
      throw new Error("actor_binding_invalid:self_node_not_allowed");
  }
  await backend.connect(backendTransport);
  const discovered = await backend.listTools();
  if (!discovered || !Array.isArray(discovered.tools)) throw new Error("backend_tools_list_invalid");
  backendReady = true;
  app.listen(PORT, BIND_HOST, () => {
    console.log("nyxa_claude_mcp_broker_ready", BIND_HOST, PORT, "tools", discovered.tools.length,
      "actor", ACTOR || "UNBOUND", ATTESTED ? "transport=attested" : "");
  });
}
process.on("SIGTERM", () => { shutdown("SIGTERM", 0).catch(() => process.exit(1)); });
process.on("SIGINT", () => { shutdown("SIGINT", 0).catch(() => process.exit(1)); });
main().catch((err) => {
  console.error("bridge_backend_startup_failed", err && err.message);
  shutdown("startup_failed", 1).catch(() => process.exit(1));
});
