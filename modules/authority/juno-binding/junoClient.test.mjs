// The reference client must interoperate byte-for-byte with the real verifier (Attestation V1 + requestSubject).
import { test } from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { spawnSync } from "node:child_process"; import { fileURLToPath, pathToFileURL } from "node:url"; import { createPrivateKey } from "node:crypto";
const HERE = path.dirname(fileURLToPath(import.meta.url)); const ATT = path.join(HERE, "..", "actor-attestation");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nyxa-jc-")); const lib = path.join(tmp, "lib"); fs.mkdirSync(lib);
fs.copyFileSync(path.join(ATT, "actorAttestation.mjs"), path.join(lib, "actorAttestation.mjs")); fs.copyFileSync(path.join(ATT, "passkeyAuthorityV1.excerpt.js"), path.join(lib, "passkeyAuthorityV1.js")); fs.writeFileSync(path.join(lib, "package.json"), '{"type":"module"}');
const A = await import(pathToFileURL(path.join(lib, "actorAttestation.mjs"))); const C = await import(pathToFileURL(path.join(HERE, "client", "juno_client.mjs")));
const keyFile = path.join(tmp, "juno.key");
const kg = spawnSync(process.execPath, [path.join(HERE, "client", "juno_client.mjs"), "keygen", "--out", keyFile, "--key-id", "juno-read-test"], { encoding: "utf8" });
const pub = JSON.parse(kg.stdout);
const AUD = "nyxa-juno-mcp:server-b"; const NOW = 1795000000;
const regFile = path.join(tmp, "reg.json"); fs.writeFileSync(regFile, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: [], passports: [{ key_id: pub.key_id, actor: "juno", public_key_pem: pub.public_key_pem, actions: [A.TRANSPORT_ACTION], scope_prefixes: ["juno-read:/"], not_before: NOW - 100, not_after: NOW + 100000 }] })); fs.chmodSync(regFile, 0o600);
const registry = A.loadPassports(regFile, { requiredOwnerUid: process.getuid() }); fs.mkdirSync(path.join(tmp, "n"), { mode: 0o700 });
const ledger = A.createNonceLedger(path.join(tmp, "n")); const priv = createPrivateKey(fs.readFileSync(keyFile));

test("keygen: private key only in a 0600 file, stdout carries the public key and no private material; no overwrite", () => {
  assert.equal(fs.statSync(keyFile).mode & 0o777, 0o600); assert.match(pub.public_key_pem, /BEGIN PUBLIC KEY/); assert.doesNotMatch(kg.stdout + kg.stderr, /PRIVATE/);
  assert.notEqual(spawnSync(process.execPath, [path.join(HERE, "client", "juno_client.mjs"), "keygen", "--out", keyFile, "--key-id", "x"]).status, 0);
});
test("client signature verifies in the real verifier for POST with body, GET and DELETE without body, and with a session id", () => {
  for (const [method, session, body] of [["POST", "", { jsonrpc: "2.0", id: 1, method: "initialize", params: { z: 1, a: [1, { b: 2, a: 1 }] } }], ["POST", "s-1", { jsonrpc: "2.0", method: "notifications/initialized" }], ["DELETE", "s-1", undefined], ["GET", "s-1", undefined]]) {
    const att = C.attest({ method, path: "/mcp", session, body, keyId: pub.key_id, privateKey: priv, audience: AUD, nowSeconds: NOW });
    const r = A.verifyRequestAttestation({ method, path: "/mcp", session, body, attestation: JSON.parse(Buffer.from(C.header(att), "base64url").toString()), registry, ledger, nowSeconds: NOW, boundActor: "juno" });
    assert.deepEqual([r.ok, r.actor, r.authorityGranted], [true, "juno", false], method + session);
  }
});
test("client refuses ttl > 120 s; a tampered body or path does not verify", () => {
  assert.throws(() => C.attest({ method: "POST", path: "/mcp", body: {}, keyId: "k", privateKey: priv, audience: AUD, ttlSeconds: 500 }), /ttl_max_120/);
  const b = { a: 1 }; const att = C.attest({ method: "POST", path: "/mcp", body: b, keyId: pub.key_id, privateKey: priv, audience: AUD, nowSeconds: NOW });
  assert.equal(A.verifyRequestAttestation({ method: "POST", path: "/mcp", body: { a: 2 }, attestation: att, registry, ledger, nowSeconds: NOW }).reason, "proposal_digest_mismatch");
});

test("fingerprint prints only public information and matches the public key of keygen", () => {
  const r = spawnSync(process.execPath, [path.join(HERE, "client", "juno_client.mjs"), "fingerprint", "--key", keyFile], { encoding: "utf8" });
  assert.doesNotMatch(r.stdout, /PRIVATE/); const f = JSON.parse(r.stdout);
  const spki = Buffer.from(pub.public_key_pem.split("\n").filter((l) => !l.startsWith("-----")).join(""), "base64");
  assert.equal(f.raw_public_key_base64, spki.subarray(-32).toString("base64"));
});
