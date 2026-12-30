// H6 v2: credential proxy. POS: an allowed call reaches the fixed upstream with the real token; NEG: the client never sees the
// token (response body, headers, errors, logs), cannot choose host/path/method, cannot smuggle its own credential, cannot
// exceed the body budget. Lessons: docs/lessons (L-H6).
import test from "node:test"; import assert from "node:assert/strict"; import http from "node:http";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { validateBody, leaksToken, createProxy, allowed, upstreamHeaders, UPSTREAM } from "./credProxy.mjs";
const TOKEN = "sk-ant-oat01-" + "Z".repeat(40);
const VALID = JSON.stringify({ model: "claude-sonnet-4-5", max_tokens: 16, messages: [{ role: "user", content: "hi" }] });
async function withProxy(upstream, fn, extra = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cp-")); const sock = path.join(dir, "s"); const logs = [];
  const s = createProxy({ loadToken: () => TOKEN, upstream, log: (o) => logs.push(JSON.stringify(o)), ...extra });
  await new Promise((r) => s.listen(sock, r));
  // one connection per call: node sends a GET body without length, the server reads it as a second, broken request and closes; a reused connection would then fail the next call
  const call = (method, p, body = VALID, headers = {}) => new Promise((resolve) => {
    const q = http.request({ agent: false, socketPath: sock, method, path: p, headers: { "content-type": "application/json", ...headers } }, (r) => {
      const c = []; r.on("data", (d) => c.push(d)); r.on("end", () => resolve({ status: r.statusCode, headers: r.headers, body: Buffer.concat(c).toString() })); });
    q.on("error", (e) => resolve({ status: 0, body: String(e) })); q.end(body); });
  try { await fn(call, logs); } finally { s.close(); fs.rmSync(dir, { recursive: true, force: true }); }
}
test("POS: allowed call is forwarded to the fixed upstream with the injected token; client headers cannot override it", async () => {
  let seen; await withProxy(async (o, b) => { seen = { ...o, body: b.toString() }; return { status: 200, headers: { "content-type": "application/json", "set-cookie": "x=1" }, body: '{"ok":1}' }; },
    async (call, logs) => {
      const r = await call("POST", "/v1/messages?beta=true", VALID, { authorization: "Bearer stolen", "x-api-key": "k", cookie: "c", "proxy-authorization": "p", host: "evil.example", "anthropic-beta": "x" });
      assert.equal(r.status, 200); assert.equal(r.body, '{"ok":1}'); assert.equal(r.headers["set-cookie"], undefined);
      assert.equal(seen.host, UPSTREAM); assert.equal(seen.headers.host, UPSTREAM); assert.equal(seen.headers.authorization, `Bearer ${TOKEN}`);
      for (const h of ["x-api-key", "cookie", "proxy-authorization"]) assert.equal(seen.headers[h], undefined, h);
      assert.match(seen.headers["anthropic-beta"], /oauth-2025-04-20/); assert.equal(seen.body, VALID);
      assert.ok(!logs.join("").includes(TOKEN), "token never logged");
    });
});
test("NEG: other paths, methods, CONNECT-style and traversal are refused before the upstream is contacted", async () => {
  let hits = 0; await withProxy(async () => { hits++; return { status: 200, body: "" }; }, async (call) => {
    for (const [m, p] of [["GET", "/v1/messages"], ["POST", "/v1/files"], ["POST", "/v1/messages/../organizations"], ["POST", "/api/oauth/token"], ["DELETE", "/v1/messages"], ["POST", "//evil.example/v1/messages"], ["POST", "/v1/messages?beta=true&x=1"]])
      assert.equal((await call(m, p)).status, 403, `${m} ${p}`);
    assert.equal(hits, 0);
  });
  assert.equal(allowed("POST", "/v1/messages"), true); assert.equal(allowed("POST", "/v1/messages/count_tokens"), true);
});
test("NEG: an upstream that echoes the token (body or header) never reaches the client; failures do not leak it either", async () => {
  await withProxy(async () => ({ status: 200, headers: {}, body: `echo ${TOKEN}` }), async (call) => {
    const r = await call("POST", "/v1/messages"); assert.equal(r.status, 502); assert.ok(!r.body.includes(TOKEN)); });
  await withProxy(async () => ({ status: 200, headers: { "x-debug": TOKEN }, body: "ok" }), async (call) => {
    const r = await call("POST", "/v1/messages"); assert.equal(r.status, 200); assert.ok(!JSON.stringify(r.headers).includes(TOKEN)); });
  await withProxy(async () => { throw new Error(`connect failed with ${TOKEN}`); }, async (call, logs) => {
    const r = await call("POST", "/v1/messages"); assert.equal(r.status, 502); assert.ok(!r.body.includes(TOKEN) && !logs.join("").includes(TOKEN)); });
});
test("NEG: oversized body, missing or malformed credential -> refused without contacting upstream", async () => {
  let hits = 0; const up = async () => { hits++; return { status: 200, body: "" }; };
  await withProxy(up, async (call) => assert.equal((await call("POST", "/v1/messages", "x".repeat(2048))).status, 413), { maxBodyBytes: 1024 });
  await withProxy(up, async (call) => assert.equal((await call("POST", "/v1/messages")).status, 503), { loadToken: () => { throw new Error("ENOENT"); } });
  await withProxy(up, async (call) => assert.equal((await call("POST", "/v1/messages")).status, 503), { loadToken: () => "short\nx" });
  assert.equal(hits, 0);
});
test("static: only allow-listed headers pass; the oauth beta flag is added once", () => {
  const h = upstreamHeaders({ "anthropic-beta": "a, oauth-2025-04-20", "x-forwarded-for": "1.2.3.4", via: "x" }, TOKEN, 3);
  assert.equal(h["anthropic-beta"], "oauth-2025-04-20");
  assert.equal(upstreamHeaders({ "anthropic-beta": "claude-code-20250219,mcp-client-2025-04-04" }, TOKEN, 1)["anthropic-beta"], "claude-code-20250219,oauth-2025-04-20"); assert.equal(h["x-forwarded-for"], undefined); assert.equal(h.via, undefined);
});
test("NEG m-4a4e8a1f: server tools, MCP connectors, containers, foreign models and non-JSON bodies are refused before upstream", async () => {
  let hits = 0; await withProxy(async () => { hits++; return { status: 200, body: "" }; }, async (call) => {
    const base = JSON.parse(VALID);
    for (const b of ["not json", "[]", JSON.stringify({ ...base, mcp_servers: [{ url: "https://evil.example" }] }), JSON.stringify({ ...base, container: "x" }),
      JSON.stringify({ ...base, model: "gpt-4" }), JSON.stringify({ ...base, tools: [{ type: "web_fetch_20250910", name: "web_fetch" }] }),
      JSON.stringify({ ...base, tools: [{ type: "code_execution_20250825", name: "x" }] })])
      assert.equal((await call("POST", "/v1/messages", b)).status, 400, b.slice(0, 60));
  });
  assert.equal(hits, 0);
  assert.equal(validateBody(Buffer.from(JSON.stringify({ ...JSON.parse(VALID), tools: [{ name: "Read", input_schema: { type: "object" } }] }))), null);
});
test("NEG m-4a4e8a1f: an upstream echoing the token base64-, hex- or URL-encoded is refused too", async () => {
  for (const enc of [Buffer.from(TOKEN).toString("base64"), Buffer.from("x" + TOKEN).toString("base64url"), Buffer.from(TOKEN).toString("hex").toUpperCase(), encodeURIComponent(TOKEN)])
    await withProxy(async () => ({ status: 200, headers: {}, body: `data: ${enc}` }), async (call) => assert.equal((await call("POST", "/v1/messages")).status, 502, enc.slice(0, 12)));
  assert.equal(leaksToken(Buffer.from('{"content":"hello"}'), TOKEN), false);
  // m-c7119c0d: every character percent-escaped (encodeURIComponent would leave them alone)
  const allPct = [...TOKEN].map((c) => "%" + c.charCodeAt(0).toString(16).padStart(2, "0")).join("");
  assert.equal(leaksToken(Buffer.from(`x=${allPct}`), TOKEN), true);
});
