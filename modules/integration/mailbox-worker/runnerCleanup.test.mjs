// Run as a normal user: root ignores the missing write permission and would hide the fault.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { removeScratch } from "./runner.mjs";
const mk = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "codex-job-t-")), s = path.join(d, "copy/deep"); fs.mkdirSync(s, { recursive: true }); fs.writeFileSync(path.join(s, "README.md"), "x", { mode: 0o444 }); return [d, s]; };
test("a write-protected copy is removed", { skip: process.getuid() === 0 && "needs a normal user" }, () => { const [d, s] = mk(); fs.chmodSync(s, 0o555); fs.chmodSync(path.dirname(s), 0o555);
  assert.throws(() => fs.rmSync(d, { recursive: true, force: true }), /EACCES/); assert.equal(removeScratch(d), true); assert.equal(fs.existsSync(d), false); });
test("a symlink is removed, its target keeps its content and mode", () => { const [d] = mk(), out = fs.mkdtempSync(path.join(os.tmpdir(), "keep-")); fs.writeFileSync(path.join(out, "f"), "k"); fs.chmodSync(out, 0o555); fs.symlinkSync(out, path.join(d, "link"));
  assert.equal(removeScratch(d), true); assert.equal(fs.readFileSync(path.join(out, "f"), "utf8"), "k"); assert.equal(fs.statSync(out).mode & 0o777, 0o555); fs.chmodSync(out, 0o700); fs.rmSync(out, { recursive: true }); });
test("a failing removal is reported, never thrown", (t) => { const [d] = mk(); t.mock.method(fs, "rmSync", () => { throw Object.assign(new Error("x"), { code: "EBUSY" }); }); assert.equal(removeScratch(d), false); t.mock.restoreAll(); assert.equal(removeScratch(d), true); assert.equal(removeScratch(d), true); });
test("a directory swapped for a link after it was opened: the outside directory is never touched", () => { const [d] = mk(), out = fs.mkdtempSync(path.join(os.tmpdir(), "keep-")); fs.chmodSync(out, 0o555);
  const real = fs.chmodSync, victim = path.join(d, "copy"); let swapped = false;   // the swap happens exactly between opening the directory and changing its mode
  fs.chmodSync = (p, m) => { if (!swapped && fs.realpathSync(p) === victim) { swapped = true; fs.renameSync(victim, `${victim}.old`); fs.symlinkSync(out, victim); } return real(p, m); };
  try { removeScratch(d); } finally { fs.chmodSync = real; }
  assert.equal(swapped, true); assert.equal(fs.statSync(out).mode & 0o777, 0o555); fs.chmodSync(out, 0o700); fs.rmSync(out, { recursive: true }); fs.rmSync(d, { recursive: true, force: true }); });
test("a directory without any permission is opened and removed", { skip: process.getuid() === 0 && "needs a normal user" }, () => { const [d, s] = mk(); fs.chmodSync(s, 0); assert.equal(removeScratch(d), true); assert.equal(fs.existsSync(d), false); });
