// H6 v2 credential proxy (Codex re-review m-a962bbb4, H6 HIGH #1): the Claude CLI never sees a credential.
// Runs as its own user (nyxa-claude-cred) that alone can read the long-lived OAuth token; listens on a Unix socket that only the
// runner group can connect to; forwards ONLY allow-listed method+path pairs to ONE fixed upstream host over TLS; strips every
// client credential header and injects the real one; never logs, echoes or returns the token. The runner has no network of its
// own (PrivateNetwork), so this socket is the only way out. Lessons: docs/lessons (L-H6). Provenance: Claude Code, 2026-12-09.
import http from "node:http"; import https from "node:https"; import fs from "node:fs";
export const UPSTREAM = "api.anthropic.com";
export const ALLOW = Object.freeze([
  { method: "POST", path: /^\/v1\/messages(\?beta=true)?$/ },
  { method: "POST", path: /^\/v1\/messages\/count_tokens(\?beta=true)?$/ },
]);
// request headers passed upstream (everything else, incl. authorization/x-api-key/cookie/proxy-*, is dropped)
export const PASS_HEADERS = Object.freeze(["content-type", "accept", "anthropic-version", "anthropic-beta", "user-agent", "x-stainless-retry-count", "x-stainless-timeout"]);
const DROP_RESPONSE = new Set(["set-cookie", "connection", "transfer-encoding", "keep-alive"]);
export function allowed(method, url) { return ALLOW.some((a) => a.method === method && a.path.test(url)); }
export function upstreamHeaders(inHeaders, token, bodyLength) {
  const h = {}; for (const k of PASS_HEADERS) if (typeof inHeaders[k] === "string") h[k] = inHeaders[k];
  h.authorization = `Bearer ${token}`; h.host = UPSTREAM; h["content-length"] = String(bodyLength);
  const beta = (h["anthropic-beta"] ?? "").split(",").map((s) => s.trim()).filter(Boolean);
  if (!beta.includes("oauth-2025-04-20")) beta.push("oauth-2025-04-20"); h["anthropic-beta"] = beta.join(",");
  return h;
}
/** loadToken: () => string (read per request, never cached in logs). upstream: (opts, body) => Promise<{status, headers, body}> (injectable). */
export function createProxy({ loadToken, upstream = httpsUpstream, maxBodyBytes = 8 * 1024 * 1024, log = () => undefined }) {
  return http.createServer((req, res) => {
    const deny = (code, why) => { log({ method: req.method, path: String(req.url).slice(0, 80), status: code, why }); res.writeHead(code, { "content-type": "text/plain" }); res.end(why); };
    if (!allowed(req.method, req.url)) { req.resume(); return deny(403, "path_not_allowed"); }
    const chunks = []; let n = 0, over = false;
    req.on("data", (d) => { n += d.length; if (n > maxBodyBytes) over = true; else chunks.push(d); });
    req.on("end", async () => {
      if (over) return deny(413, "body_too_large");
      let token; try { token = String(loadToken()).trim(); } catch { return deny(503, "credential_unavailable"); }
      if (!/^[\x21-\x7e]{20,4096}$/.test(token)) return deny(503, "credential_unavailable");
      const body = Buffer.concat(chunks);
      try {
        const r = await upstream({ host: UPSTREAM, path: req.url, method: req.method, headers: upstreamHeaders(req.headers, token, body.length) }, body);
        const out = Buffer.isBuffer(r.body) ? r.body : Buffer.from(String(r.body ?? ""));
        if (out.includes(token)) return deny(502, "upstream_echoed_credential");   // never hand the token to the runner
        const headers = {}; for (const [k, v] of Object.entries(r.headers ?? {})) if (!DROP_RESPONSE.has(k.toLowerCase()) && !String(v).includes(token)) headers[k] = v;
        headers["content-length"] = String(out.length); res.writeHead(r.status, headers); res.end(out);
        log({ method: req.method, path: req.url, status: r.status, bytes: out.length });
      } catch { deny(502, "upstream_failed"); }
    });
  });
}
export function httpsUpstream(opts, body) {
  return new Promise((resolve, reject) => {
    const q = https.request({ ...opts, port: 443, servername: UPSTREAM, timeout: 600_000 }, (r) => { const c = []; r.on("data", (d) => c.push(d)); r.on("end", () => resolve({ status: r.statusCode, headers: r.headers, body: Buffer.concat(c) })); });
    q.on("error", reject); q.on("timeout", () => q.destroy(new Error("timeout"))); q.end(body);
  });
}
/** Service entry: socket path from argv, token file readable only by the proxy user. */
if (process.argv[1] && process.argv[1].endsWith("credProxy.mjs")) {
  const [sock = "/run/nyxa-claude-proxy/api.sock", tokenFile = "/var/lib/nyxa-claude-cred/oauth-token"] = process.argv.slice(2);
  try { fs.unlinkSync(sock); } catch { /* fresh */ }
  const s = createProxy({ loadToken: () => fs.readFileSync(tokenFile, "utf8"), log: (o) => process.stdout.write(JSON.stringify({ at: new Date().toISOString(), ...o }) + "\n") });
  s.listen(sock, () => fs.chmodSync(sock, 0o660));
}
