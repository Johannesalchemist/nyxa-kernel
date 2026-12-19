import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { readAdminReceiptStatus } from "./adminReceiptStatusV1.mjs";
const G = "a96d197b-ccfe-4c5e-a361-945ccdad1923", H = "3fb6ef715c40d53c505e91479d120b7ceddb2dfa2f88f8bf607b3e2b72801543";
const uid = process.getuid();
const fake = (dirUid = 0, fileUid = 0) => ({ ...fs, statSync: (p) => { const s = fs.statSync(p); return { isDirectory: () => s.isDirectory(), uid: dirUid, mode: s.mode }; },
  fstatSync: (fd) => { const s = fs.fstatSync(fd); return { isFile: () => s.isFile(), uid: fileUid, mode: s.mode, size: s.size }; } });
function dir(rec) { const d = fs.mkdtempSync(path.join(os.tmpdir(), "ars-")); fs.chmodSync(d, 0o750); if (rec) { fs.writeFileSync(`${d}/${G}.json`, JSON.stringify(rec)); fs.chmodSync(`${d}/${G}.json`, 0o640); } return d; }
const ok = { grant_id: G, bundle_sha256: H, status: "APPLIED", verification: "PASSED" };
test("returns exactly the four projected fields", () => {
  const r = readAdminReceiptStatus(dir(ok), { grant_id: G }, { fsImpl: fake() });
  assert.deepEqual({ grant_id: r.grant_id, bundle_sha256: r.bundle_sha256, status: r.status, verification: r.verification }, ok);
});
test("rejects paths, extra keys, unknown grants and untrusted owners", () => {
  const d = dir(ok);
  assert.equal(readAdminReceiptStatus(d, { grant_id: "../receipts/x" }, { fsImpl: fake() }).error.code, "invalid_grant_id");
  assert.equal(readAdminReceiptStatus(d, { grant_id: G, path: "/etc" }, { fsImpl: fake() }).error.code, "invalid_grant_id");
  assert.equal(readAdminReceiptStatus(d, { grant_id: "00000000-0000-0000-0000-000000000000" }, { fsImpl: fake() }).error.code, "unknown_grant");
  assert.equal(readAdminReceiptStatus(d, { grant_id: G }, { fsImpl: fake(1000) }).error.code, "untrusted_status_directory");
  assert.equal(readAdminReceiptStatus(d, { grant_id: G }, { fsImpl: fake(0, 1000) }).error.code, "invalid_status_record");
});
test("a record carrying anything beyond the four fields is refused", () => {
  assert.equal(readAdminReceiptStatus(dir({ ...ok, bundle_path: "/x" }), { grant_id: G }, { fsImpl: fake() }).error.code, "invalid_status_record");
  assert.equal(readAdminReceiptStatus(dir({ ...ok, status: "OK" }), { grant_id: G }, { fsImpl: fake() }).error.code, "invalid_status_record");
});
test("symlinked record is refused", () => {
  const d = dir(null); const t = `${d}/t.json`; fs.writeFileSync(t, JSON.stringify(ok)); fs.symlinkSync(t, `${d}/${G}.json`);
  assert.equal(readAdminReceiptStatus(d, { grant_id: G }, { fsImpl: fake() }).error.code, "status_unavailable");
});
import { adminStatusForCaller } from "./adminReceiptStatusV1.mjs";
import { principalOf } from "../agent-mailbox/agentMailboxV1.mjs";
test("caller gate uses principalOf: ari/claude allowed, codex and unknown refused", () => {
  const d = dir(ok), map = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
  for (const ch of ["data-tunnel-v2", "data-claude-epoch-20261106"]) assert.equal(adminStatusForCaller(d, { grant_id: G }, { channel: ch, principalMap: map }, principalOf, { fsImpl: fake() }).status, "APPLIED");
  assert.equal(adminStatusForCaller(d, { grant_id: G }, { channel: "data-codex-worker", principalMap: map }, principalOf, { fsImpl: fake() }).error.code, "caller_not_permitted");
  assert.equal(adminStatusForCaller(d, { grant_id: G }, { channel: "x", principalMap: map }, principalOf, { fsImpl: fake() }).error.code, "caller_unauthenticated");
  assert.equal(adminStatusForCaller(d, { grant_id: G }, undefined, principalOf).error.code, "caller_unauthenticated");
});
