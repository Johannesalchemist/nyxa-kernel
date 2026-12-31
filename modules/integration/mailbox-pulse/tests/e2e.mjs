// End-to-end against the REAL mailbox module (agentMailboxV1.mjs) and the built binary. Run: cargo build --release && node --test tests/e2e.mjs
import test from "node:test"; import assert from "node:assert/strict";
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { spawn, spawnSync } from "node:child_process"; import { createHash } from "node:crypto";
import * as MB from "../../agent-mailbox/agentMailboxV1.mjs";
const BIN = process.env.PULSE_BIN ?? new URL("../target/release/nyxa-mailbox-pulse", import.meta.url).pathname;
const MAP = { ca: "ari", cc: "claude", cx: "codex" }, CH = { ari: "ca", claude: "cc", codex: "cx" };
let n = 0, clock = Date.parse("2026-12-20T10:00:00.000Z");
const ctx = (who) => ({ channel: CH[who], principalMap: MAP, now: new Date(clock += 1000).toISOString(), decision: { outcome: "ALLOW" }, proposal: { n: ++n } });
function env() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "pulse-")); const store = path.join(root, "store"), out = path.join(root, "out"), share = path.join(root, "share");
  fs.mkdirSync(store); fs.mkdirSync(share);
  const e = { root, store, out, share,
    send: async (from, to, body, o = {}) => (await MB.sendMessage(store, { to, task_id: "t", correlation_id: `c-${++n}`, kind: o.kind ?? "request", body, ...(o.reply_to ? { reply_to: o.reply_to } : {}) }, ctx(from))).id,
    move: async (who, id, state, o = {}) => MB.transition(store, { message_id: id, state, expected_head_sha256: (await MB.loadMessage(store, id)).head_sha256, ...o }, ctx(who)),
    args: (mode, ...x) => [mode, "--store", store, "--out", out, "--share", share, "--parties", "ari,claude", ...x],
    once: (...x) => spawnSync(BIN, e.args("once", ...x), { encoding: "utf8" }),
    json: (f, d = out) => JSON.parse(fs.readFileSync(path.join(d, f), "utf8")),
    end: () => fs.rmSync(root, { recursive: true, force: true }) };
  return e;
}
const hashTree = (d) => { const h = createHash("sha256"); for (const f of fs.readdirSync(d, { recursive: true }).sort()) { const p = path.join(d, f), s = fs.lstatSync(p); h.update(`${f} ${s.mtimeMs} ${s.mode} `); if (s.isFile()) h.update(fs.readFileSync(p)); } return h.digest("hex"); };
const until = async (f, ms = 8000) => { const end = Date.now() + ms; for (;;) { let v; try { v = f(); } catch { v = null; } if (v) return v; if (Date.now() > end) throw new Error("timeout"); await new Promise((r) => setTimeout(r, 25)); } };

test("same heads and states as the JavaScript reader, including awkward text", async () => {
  const e = env(); const ids = [];
  for (const b of ["äöü € 😀", "ctrl \u0001\u0007\b\f\n\r\t\u001f\u007f", "quote \" back \\ slash /", "\u2028\u2029 \u{1F468}\u200D\u{1F469}", "lone \ud800 surrogate"].slice(0, 4)) ids.push(await e.send("claude", "codex", b));
  await e.move("codex", ids[0], "ACCEPTED"); await e.move("codex", ids[0], "RUNNING"); await e.move("codex", ids[0], "COMPLETED", { result: "fertig \"ä\"\n" }); await e.move("codex", ids[1], "ACCEPTED");
  assert.equal(e.once().status, 0);
  const s = e.json("status.json"); assert.equal(s.total, 4); assert.deepEqual(s.broken, []);
  for (const r of s.open) { const m = await MB.loadMessage(e.store, r.id); assert.equal(r.head_sha256, m.head_sha256); assert.equal(r.stored, m.state); }
  assert.equal(s.open.length, 4); e.end();
});
test("the store is never touched and tampering is reported, not hidden", async () => {
  const e = env(); const a = await e.send("ari", "claude", "x"), b = await e.send("ari", "claude", "y"); const h = hashTree(e.store);
  assert.equal(e.once().status, 0); assert.equal(hashTree(e.store), h);
  const f = path.join(e.store, a, "message.json"); fs.chmodSync(f, 0o640); fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace('"body":"x"', '"body":"z"'));
  e.once(); const s = e.json("status.json"); assert.deepEqual(s.broken, [[a, "message_integrity"]]); assert.deepEqual(s.open.map((r) => r.id), [b]); e.end();
});
test("an unreadable store is an error and never an empty mailbox", async () => {
  const e = env(); await e.send("ari", "claude", "x"); e.once(); const before = fs.readFileSync(path.join(e.out, "status.json"));
  fs.renameSync(e.store, e.store + "-weg"); const r = e.once(); assert.equal(r.status, 1); assert.match(r.stderr, /missing/);
  assert.deepEqual(fs.readFileSync(path.join(e.out, "status.json")), before); e.end();
});
test("isolation: the shared copy shows nothing of a conversation with codex, no file contains message text", async () => {
  const e = env(); await e.send("ari", "claude", "GEHEIMTEXT-1"); const c = await e.send("claude", "codex", "GEHEIMTEXT-2"); e.once();
  const s = fs.readFileSync(path.join(e.share, "mailbox-status.json"), "utf8"); assert.equal(JSON.parse(s).total, 1); assert.ok(!s.includes(c)); assert.ok(!s.includes("codex"));
  for (const f of fs.readdirSync(e.out, { recursive: true })) { const p = path.join(e.out, f); if (fs.statSync(p).isFile()) assert.ok(!fs.readFileSync(p, "utf8").includes("GEHEIMTEXT"), f); } e.end();
});
test("K1: a random marker written by one agent is found by a fresh reader with source and age; both directions and codex", async () => {
  const e = env();
  for (const [from, to] of [["ari", "claude"], ["claude", "ari"], ["codex", "claude"]]) {
    const mark = createHash("sha256").update(`${from}${Math.random()}`).digest("hex").slice(0, 16); const id = await e.send(from, to, `Hallo\nNYXA-BLOCK ${from}\nNYXA-FACT probe.${from} | ${mark} | Test K1`, { kind: "notice" });
    e.once(); const k = e.json("knowledge.json", e.share).facts.find((f) => f.key === `probe.${from}`);
    assert.equal(k.entries[0].statement, mark); assert.equal(k.entries[0].author, from); assert.equal(k.entries[0].message, id); assert.ok(Date.parse(k.entries[0].at)); assert.equal(k.state, "current");
  } e.end();
});
test("work log: a claim is visible before the result, a second agent sees the overlap, the store stays untouched", async () => {
  const e = env(); clock = Date.now() - 60e3; const until = new Date(clock + 3 * 3600e3).toISOString();
  const say = (from, to, line) => e.send(from, to, `Hallo\nNYXA-BLOCK ${from}\n${line}`, { kind: "notice" });
  await say("claude", "ari", `NYXA-WORK mem.x | baut X | until ${until}`); await say("ari", "claude", `NYXA-WORK mem.x | baut auch X | until ${until}`); const h = hashTree(e.store);
  assert.equal(e.once().status, 0); assert.equal(hashTree(e.store), h);
  const w = e.json("work.json", e.share); assert.equal(w.schema, "nyxa-shared-work-v1"); assert.equal(w.work.length, 2);
  assert.deepEqual([w.running, w.overlaps], [1, 1]); assert.equal(w.work.find((x) => x.state === "overlap").leads, "claude");
  await say("claude", "ari", "NYXA-WORK-DONE mem.x | X steht | commit abc"); e.once();
  const d = e.json("work.json", e.share).work.find((x) => x.author === "claude"); assert.equal(d.state, "done"); assert.equal(d.result, "X steht"); e.end();
});
const procs = new Set(); test.after(() => { for (const p of procs) p.kill("SIGKILL"); });
test("watch: a new message signals within a second, once, and survives kill -9", async () => {
  const e = env(); await e.send("ari", "claude", "alt");
  const log = path.join(e.root, "hook.log"), hook = path.join(e.root, "hook.sh"); fs.writeFileSync(hook, `#!/bin/sh\necho "$1 $NYXA_WAKE_COUNT $NYXA_WAKE_IDS" >> ${log}\n`, { mode: 0o755 });
  const start = () => spawn(BIN, e.args("watch", "--hook", hook, "--rescan", "300"), { stdio: "ignore" }); const run = () => { const p = start(); procs.add(p); return p; }; let p = run();
  await until(() => e.json("wake/claude.json").count === 1); assert.ok(!fs.existsSync(log), "the existing backlog must not raise a storm");
  const t0 = Date.now(); const id = await e.send("ari", "claude", "neu"); await until(() => fs.readFileSync(log, "utf8")); const dt = Date.now() - t0;
  assert.ok(dt < 1000, `${dt} ms`); assert.equal(fs.readFileSync(log, "utf8"), `claude 1 ${id}\n`); assert.equal(e.json("wake/claude.json").count, 2);
  await e.move("claude", id, "ACCEPTED"); await until(() => e.json("status.json").by_stored.ACCEPTED === 1); // an event inside an existing directory is seen too
  p.kill("SIGKILL"); await new Promise((r) => p.on("exit", r));
  const id2 = await e.send("ari", "claude", "waehrend des Ausfalls"); p = run(); await until(() => fs.readFileSync(log, "utf8").includes(id2));
  await new Promise((r) => setTimeout(r, 400)); assert.equal(fs.readFileSync(log, "utf8").trim().split("\n").length, 2); p.kill("SIGKILL"); e.end();
});
test("hook: failure stays pending, the hourly limit holds, KILL stops it, answered items are dropped", async () => {
  const e = env(); e.once(); const hook = path.join(e.root, "h.sh"), log = path.join(e.root, "l"); const H = (code) => fs.writeFileSync(hook, `#!/bin/sh\necho x >> ${log}\nexit ${code}\n`, { mode: 0o755 }); const calls = () => (fs.existsSync(log) ? fs.readFileSync(log, "utf8").split("\n").length - 1 : 0);
  H(1); const o = ["--hook", hook, "--hook-per-hour", "2"]; const a = await e.send("ari", "claude", "x");
  fs.writeFileSync(path.join(e.out, "KILL"), ""); e.once(...o); assert.equal(calls(), 0); fs.rmSync(path.join(e.out, "KILL"));
  e.once(...o); assert.equal(calls(), 1); assert.deepEqual(e.json("state.json").pending, { claude: [a] });
  e.once(...o); e.once(...o); e.once(...o); assert.equal(calls(), 2);
  await e.send("claude", "ari", "antwort", { reply_to: a, kind: "notice" }); e.once(...o); assert.ok(!e.json("state.json").pending.claude); e.end();
});
test("a damaged state file stops the run instead of swallowing signals; output inside the store is refused", async () => {
  const e = env(); e.once(); fs.writeFileSync(path.join(e.out, "state.json"), "{"); const r = e.once(); assert.equal(r.status, 1); assert.match(r.stderr, /state_damaged/);
  assert.equal(spawnSync(BIN, ["once", "--store", e.store, "--out", path.join(e.store, "x")]).status, 2); e.end();
});

test("a running watch rewrites the shared knowledge when an entry runs out, without new mail", async () => {
  const e = env(), end = new Date(Date.now() + 2500).toISOString();
  const a = await e.send("ari", "claude", `x\nNYXA-BLOCK ari\nNYXA-FACT t.a | eins | q | valid-until: ${end}`, { kind: "notice" });
  await e.send("claude", "ari", `x\nNYXA-BLOCK claude\nNYXA-FACT t.a | zwei | q\nNYXA-FACT t.b | aus a | q | derived: ${a}`, { kind: "notice" });
  const p = spawn(BIN, e.args("watch", "--rescan", "1"), { stdio: "ignore" });
  const st = () => { const k = e.json("knowledge.json", e.share); return k.facts.map((f) => f.state).join() + ` ${k.conflicts}`; };
  try {
    await until(() => st() === "E0_conflict,current 1", 2400);
    await until(() => st() === "current,E0_upstream 0");
    assert.ok(Date.now() > Date.parse(end));
  } finally { p.kill(); e.end(); }
});
