#!/usr/bin/env node
// JUNO-BIND-01 reference client for Juno's own environment (Node >= 20, no dependencies).
//  keygen : creates Juno's Ed25519 key pair LOCALLY. The private key is written to a 0600 file and is never printed.
//           Only the PUBLIC key and the key id are printed - that is all Johannes/Claude need for the registry. No secret goes into chat.
//  call   : MCP over HTTP with a fresh signed attestation on EVERY request (initialize, initialized, tools/call, delete).
// Signature contract (nyxa-agent-attestation-v1, subject nyxa-transport-request-v1):
//   subject     = {kind:"nyxa-transport-request-v1", method:"POST", path:"/mcp", session:"<mcp-session-id or empty>", body_sha256:<hex>}
//   body_sha256 = sha256(canonical(JSON body)) or sha256("") when there is no body; canonical = recursively key-sorted JSON (as below)
//   attestation = {schema, key_id, actor:"juno", audience, proposal_sha256: sha256(canonical(subject)), nonce(uuid v4), issued_at, expires_at (<=120 s), signature}
//   signature   = Ed25519 over canonical(attestation without signature), base64url; header X-Nyxa-Attestation = base64url(JSON attestation)
// "path" is the path the BRIDGE sees ("/mcp"), not the public path ("/juno/mcp") that Apache maps onto it.
import { createHash, generateKeyPairSync, createPrivateKey, createPublicKey, sign as edSign, randomUUID } from "node:crypto";
import fs from "node:fs";

export const canonical = (v) => {
  if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
  if (v && typeof v === "object") return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",") + "}";
  const s = JSON.stringify(v); if (s === undefined) throw Error("invalid_signed_value"); return s;
};
const sha = (s) => createHash("sha256").update(s).digest("hex");
export const requestSubject = ({ method, path, session = "", body }) => ({ kind: "nyxa-transport-request-v1", method: method.toUpperCase(), path, session,
  body_sha256: sha(body && typeof body === "object" ? canonical(body) : "") });
export function attest({ method, path = "/mcp", session = "", body, keyId, privateKey, audience, nowSeconds = Math.floor(Date.now() / 1000), ttlSeconds = 60 }) {
  if (ttlSeconds > 120) throw Error("ttl_max_120");
  const att = { schema: "nyxa-agent-attestation-v1", key_id: keyId, actor: "juno", audience, proposal_sha256: sha(canonical(requestSubject({ method, path, session, body }))),
    nonce: randomUUID(), issued_at: nowSeconds, expires_at: nowSeconds + ttlSeconds };
  return { ...att, signature: edSign(null, Buffer.from(canonical(att)), privateKey).toString("base64url") };
}
export const header = (att) => Buffer.from(JSON.stringify(att)).toString("base64url");

function keygen(out, keyId) {
  if (!out || !keyId) throw Error("usage: keygen --out <private-key-file> --key-id <id>");
  if (fs.existsSync(out)) throw Error("refusing to overwrite an existing key file");
  const { publicKey, privateKey } = generateKeyPairSync("ed25519");
  fs.writeFileSync(out, privateKey.export({ type: "pkcs8", format: "pem" }), { mode: 0o600, flag: "wx" });
  console.log(JSON.stringify({ key_id: keyId, actor: "juno", public_key_pem: publicKey.export({ type: "spki", format: "pem" }) }, null, 2));
  console.error(`private key written to ${out} (0600). It never leaves this environment and is not printed.`);
}
function fingerprint(file) { // public information only: SHA-256 of the raw 32-byte Ed25519 public key + its base64 form
  const raw = createPublicKey(createPrivateKey(fs.readFileSync(file))).export({ type: "spki", format: "der" }).subarray(-32);
  console.log(JSON.stringify({ raw_public_key_base64: raw.toString("base64"), raw_public_key_sha256: createHash("sha256").update(raw).digest("hex") }, null, 2));
}
async function post(url, keyId, privateKey, audience, session, body, method = "POST") {
  const att = attest({ method, path: new URL(url).pathname.replace(/^\/juno/, ""), session, body, keyId, privateKey, audience });
  const h = { "content-type": "application/json", accept: "application/json, text/event-stream", "x-nyxa-attestation": header(att) };
  if (session) h["mcp-session-id"] = session;
  const r = await fetch(url, { method, headers: h, body: method === "POST" ? JSON.stringify(body) : undefined });
  const text = await r.text(); const line = text.split("\n").find((l) => l.startsWith("data: "));
  let json = null; try { json = JSON.parse(line ? line.slice(6) : text); } catch { /* not json */ }
  return { status: r.status, session: r.headers.get("mcp-session-id"), json, text: json ? undefined : text.slice(0, 200) };
}
export async function call({ url, keyFile, keyId, audience, tool, args }) {
  const privateKey = createPrivateKey(fs.readFileSync(keyFile));
  const init = await post(url, keyId, privateKey, audience, "", { jsonrpc: "2.0", id: 1, method: "initialize",
    params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "juno", version: "1" } } });
  if (init.status !== 200) return { stage: "initialize", ...init };
  await post(url, keyId, privateKey, audience, init.session, { jsonrpc: "2.0", method: "notifications/initialized" });
  const res = await post(url, keyId, privateKey, audience, init.session, { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: tool, arguments: args } });
  await post(url, keyId, privateKey, audience, init.session, undefined, "DELETE").catch(() => undefined);
  return { stage: "tools/call", ...res };
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const a = Object.fromEntries(process.argv.slice(3).reduce((p, v, i, all) => (v.startsWith("--") ? [...p, [v.slice(2), all[i + 1]]] : p), []));
  try {
    if (process.argv[2] === "keygen") keygen(a.out, a["key-id"]);
    else if (process.argv[2] === "fingerprint") fingerprint(a.key);
    else if (process.argv[2] === "call") console.log(JSON.stringify(await call({ url: a.url ?? "https://mcp.future24.eu/juno/mcp", keyFile: a.key, keyId: a["key-id"],
      audience: a.audience ?? "nyxa-juno-mcp:server-b", tool: a.tool ?? "toolbox_list", args: JSON.parse(a.args ?? "{}") }), null, 2));
    else console.error("usage: juno_client.mjs keygen --out F --key-id ID | call --key F --key-id ID [--tool T --args JSON --url U --audience A]");
  } catch (e) { console.error("error:", e.message); process.exit(1); }
}
