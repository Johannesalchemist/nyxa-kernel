// JUNO-BIND-01: cryptographic binding of actor "juno" (read-only passport). Reuses the Attestation V1 verifier unchanged.
import { test } from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { generateKeyPairSync } from "node:crypto"; import { fileURLToPath, pathToFileURL } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nyxa-juno-")); const lib = path.join(tmp, "lib"); fs.mkdirSync(lib);
fs.copyFileSync(path.join(HERE, "actorAttestation.mjs"), path.join(lib, "actorAttestation.mjs"));
fs.copyFileSync(path.join(HERE, "passkeyAuthorityV1.excerpt.js"), path.join(lib, "passkeyAuthorityV1.js")); fs.writeFileSync(path.join(lib, "package.json"), '{"type":"module"}');
const A = await import(pathToFileURL(path.join(lib, "actorAttestation.mjs")));
const kp = () => generateKeyPairSync("ed25519"); const juno = kp(), claude = kp(), rogue = kp();
const AUD = "nyxa-governed-backend:server-b"; const pem = (k) => k.publicKey.export({ type: "spki", format: "pem" });
const NB = 1790000000, NA = 1800000000, NOW = 1795000000, UID = process.getuid();
// Juno's passport lists ONLY the read action and a read-only scope root; no write action is ever listed.
const passport = (id, k, actor, o = {}) => ({ key_id: id, actor, public_key_pem: pem(k), actions: ["nyxa_read_file"], scope_prefixes: ["juno-read:/"], not_before: NB, not_after: NA, ...o });
function setup(revoked = [], extra = []) {
  const f = path.join(tmp, `p-${Math.random().toString(16).slice(2)}.json`);
  fs.writeFileSync(f, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: revoked, passports: [passport("juno-read-2026-12", juno, "juno"),
    { ...passport("claude-dev-2026-11", claude, "claude"), actions: ["nyxa_apply_patch", "nyxa_agent_message_send"], scope_prefixes: ["governed-dev:/", "mailbox:/"] }, ...extra] })); fs.chmodSync(f, 0o600);
  const nd = fs.mkdtempSync(path.join(tmp, "n-")); fs.chmodSync(nd, 0o700);
  return { registry: A.loadPassports(f, { requiredOwnerUid: UID }), ledger: A.createNonceLedger(nd), file: f };
}
const prop = (o = {}) => ({ actor: "juno", action: "nyxa_read_file", target: "juno-read:/docs/a.md", scope: "juno-read:/", claims: [{ claim: "c", source: "s" }], uncertainty: 0.1,
  requestedCapabilityClass: "I0", estimatedIrreversibility: "I0", provenance: { taskId: "t", runId: "r", requestingIdentity: "juno" }, payload: {}, ...o });
const sign = (p, o = {}) => A.signActorAttestation({ proposal: p, keyId: "juno-read-2026-12", actor: "juno", privateKey: juno.privateKey, audience: AUD, nowSeconds: NOW, ...o });
const v = (s, p, att, extra = {}) => A.verifyActorAttestation({ proposal: p, attestation: att, registry: s.registry, ledger: s.ledger, nowSeconds: NOW, ...extra });

test("JUNO-ATT-01 positive: juno read attestation verifies, identity only (authorityGranted:false)", () => {
  const s = setup(); const p = prop(); const r = v(s, p, sign(p), { boundActor: "juno" });
  assert.deepEqual([r.ok, r.actor, r.keyId, r.authorityGranted], [true, "juno", "juno-read-2026-12", false]);
});
test("JUNO-ATT-02 no write action is attestable: patch, mailbox send/transition, mandate and grant tools", () => {
  for (const action of ["nyxa_apply_patch", "nyxa_agent_message_send", "nyxa_agent_message_transition", "nyxa_run_test", "nyxa_experience_record"]) {
    const s = setup(); const p = prop({ action, target: "juno-read:/x", scope: "juno-read:/" });
    assert.deepEqual(v(s, p, sign(p)), { ok: false, reason: "action_not_in_passport" }, action);
  }
  for (const tool of A.DIRECT_WRITE_TOOLS) {
    const s = setup(); const args = { scope_prefix: "governed-dev:/", target_prefix: "governed-dev:/" };
    const att = sign(null, { subject: A.toolSubject(tool, args) });
    assert.equal(A.verifyToolAttestation({ tool, args, attestation: att, registry: s.registry, ledger: s.ledger, nowSeconds: NOW, boundActor: "juno" }).reason, "action_not_in_passport", tool);
  }
});
test("JUNO-ATT-03 spoofing: juno key cannot sign as claude, claude key cannot sign as juno, rogue key unknown, foreign process binding refused", () => {
  const s = setup(); let p = prop({ actor: "claude" });
  assert.equal(v(s, p, sign(p)).reason, "actor_substitution");
  p = prop(); assert.equal(v(s, p, A.signActorAttestation({ proposal: p, keyId: "claude-dev-2026-11", actor: "juno", privateKey: claude.privateKey, audience: AUD, nowSeconds: NOW })).reason, "actor_substitution");
  assert.equal(v(s, p, A.signActorAttestation({ proposal: p, keyId: "juno-rogue", actor: "juno", privateKey: rogue.privateKey, audience: AUD, nowSeconds: NOW })).reason, "unknown_passport");
  assert.equal(v(s, p, sign(p), { boundActor: "claude" }).reason, "process_actor_mismatch");
  assert.equal(v(s, p, A.signActorAttestation({ proposal: p, keyId: "juno-read-2026-12", actor: "juno", privateKey: rogue.privateKey, audience: AUD, nowSeconds: NOW })).reason, "signature_invalid");
});
test("JUNO-ATT-04 scope: reads outside juno-read:/ and path traversal are refused", () => {
  for (const target of ["governed-dev:/authority-v1/x", "mailbox:/message", "juno-read:/../mailbox/x"]) {
    const s = setup(); const p = prop({ target }); assert.equal(v(s, p, sign(p)).reason, "scope_escalation", target);
  }
});
test("JUNO-ATT-05 replay: the same attestation works exactly once, also across a second verifier instance on the same ledger", () => {
  const s = setup(); const p = prop(); const att = sign(p);
  assert.equal(v(s, p, att).ok, true); assert.equal(v(s, p, att).reason, "replay");
  assert.equal(A.verifyActorAttestation({ proposal: p, attestation: att, registry: s.registry, ledger: A.createNonceLedger(path.dirname(path.join(tmp, "x")) && fs.readdirSync(tmp).filter((n) => n.startsWith("n-")).map((n) => path.join(tmp, n)).find((d) => fs.readdirSync(d).includes(att.nonce))), nowSeconds: NOW }).reason, "replay");
  const p2 = prop({ target: "juno-read:/docs/b.md" }); assert.equal(v(s, p2, att).reason, "proposal_digest_mismatch", "attestation is bound to its exact proposal");
});
test("JUNO-ATT-06 expired and not-yet-valid attestations / passports", () => {
  const s = setup(); const p = prop();
  assert.equal(v(s, p, sign(p, { nowSeconds: NOW - 200, ttlSeconds: 60 })).reason, "attestation_expired");
  assert.equal(v(s, p, sign(p, { ttlSeconds: 500 })).reason, "ttl_invalid");
  assert.equal(v(s, p, sign(p, { nowSeconds: NOW + 600 })).reason, "issued_in_future");
  assert.equal(A.verifyActorAttestation({ proposal: p, attestation: sign(p, { nowSeconds: NB + 5 }), registry: s.registry, ledger: s.ledger, nowSeconds: NB - 1 }).reason, "passport_not_valid_now");
  assert.equal(A.verifyActorAttestation({ proposal: p, attestation: sign(p, { nowSeconds: NA }), registry: s.registry, ledger: s.ledger, nowSeconds: NA }).reason, "passport_not_valid_now");
});
test("JUNO-ATT-07 revocation: a revoked key is refused at once; registry reload picks it up without restart", () => {
  const s0 = setup(); const p = prop();
  const reg = JSON.parse(fs.readFileSync(s0.file, "utf8")); reg.revoked_key_ids = ["juno-read-2026-12"]; fs.writeFileSync(s0.file, JSON.stringify(reg));
  const after = A.loadPassports(s0.file, { requiredOwnerUid: UID });
  assert.equal(A.verifyActorAttestation({ proposal: p, attestation: sign(p), registry: after, ledger: s0.ledger, nowSeconds: NOW }).reason, "passport_revoked");
  assert.equal(v(s0, p, sign(p)).ok, true, "control: the old in-memory registry would still accept (reload is what revokes)");
  assert.equal(v(setup(["juno-read-2026-12"]), p, sign(p)).reason, "passport_revoked");
});
test("JUNO-ATT-08 no self-registration: registry that is not operator-owned or is writable is refused", () => {
  const s = setup(); fs.chmodSync(s.file, 0o666); assert.throws(() => A.loadPassports(s.file, { requiredOwnerUid: UID }), /group_or_world_writable/);
  fs.chmodSync(s.file, 0o600); assert.throws(() => A.loadPassports(s.file, { requiredOwnerUid: UID + 1 }), /owner/);
});

// Codex review Q2 (MEDIUM): a passport is a bounded grant; a registry entry with a malformed type is refused as a whole.
test("JUNO-ATT-Q2a passport lifetime > 200 days refuses the registry (was accepted: not_before=1, not_after=9e9)", () => {
  const f = path.join(tmp, "long.json");
  fs.writeFileSync(f, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: [], passports: [passport("juno-read-2026-12", juno, "juno", { not_before: 1790000000, not_after: 1790000000 + 201 * 86400 })] })); fs.chmodSync(f, 0o640);
  assert.throws(() => A.loadPassports(f, { requiredOwnerUid: UID }), /passports_invalid:passport/);
  fs.writeFileSync(f, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: [], passports: [passport("juno-read-2026-12", juno, "juno", { not_before: 1790000000, not_after: 1790000000 + 200 * 86400 })] })); fs.chmodSync(f, 0o640);
  assert.ok(A.loadPassports(f, { requiredOwnerUid: UID }), "exactly 200 days still loads");
});
test("JUNO-ATT-Q2b a defective extra entry (numeric key_id / actor) refuses the WHOLE registry, a valid Juno passport next to it is not accepted", () => {
  for (const bad of [{ key_id: 123 }, { actor: 42 }, { public_key_pem: 7 }]) {
    const f = path.join(tmp, `bad-${Math.random().toString(16).slice(2)}.json`);
    fs.writeFileSync(f, JSON.stringify({ version: 1, audience: AUD, revoked_key_ids: [], passports: [passport("juno-read-2026-12", juno, "juno"), { ...passport("other-key-2026", rogue, "rogue"), ...bad }] })); fs.chmodSync(f, 0o640);
    assert.throws(() => A.loadPassports(f, { requiredOwnerUid: UID }), /passports_invalid/, JSON.stringify(Object.keys(bad)));
  }
});
