// MAILBOX-DRIFT-01 / INV-MAILBOX-01 regression tests (local, no network, no live access).
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync } from "node:child_process"; import { pathToFileURL, fileURLToPath } from "node:url";
import { buildRelease, SRC, DEST, assertNoExternalDeps } from "./buildRelease.mjs";
import { evaluatePreflight, allow, diagnoseRefusal } from "./mailboxPreflight.mjs";
import * as NEW0 from "../agentMailboxV1.mjs";
// production gates the v2-only states behind a root-owned marker; NEW = target generation with the marker simulated unless a test says otherwise
const on = (f) => (a, b, c, o = {}) => f(a, b, c, { v2Enabled: true, ...o }), onR = (f) => (a, b, c, d, o = {}) => f(a, b, c, d, { v2Enabled: true, ...o });
const NEW = { ...NEW0, transition: on(NEW0.transition), planTransition: on(NEW0.planTransition), radius: onR(NEW0.radius) };
import { enqueue, attempt, drain } from "../handoffOutbox.mjs";

const REPO = execFileSync("git", ["rev-parse", "--show-toplevel"], { cwd: path.dirname(fileURLToPath(import.meta.url)) }).toString().trim();
const git = (...a) => execFileSync("git", ["-C", REPO, ...a]).toString().trim();
const LIVE_COMMIT = "8621327";                                  // generation currently deployed on Server B (sha256 98be5810...)
const LIVE_SHA = "98be58105239d68f30924d5b82ba2f249b70c2ddecd96e8a332414ef3ca5ac1b";
const TARGET = git("log", "-1", "--format=%H", "--", SRC);
const HEADC = git("rev-parse", "HEAD");   // the patch bundles live in commits after the last source change, so the lineage of the patched artifacts is only complete here
const tmp = (p) => fs.mkdtempSync(path.join(os.tmpdir(), p));
async function oldModule() {                                      // the exact bytes that run live
  const d = tmp("mbold-"), f = path.join(d, "old.mjs"); fs.writeFileSync(f, execFileSync("git", ["-C", REPO, "show", `${LIVE_COMMIT}:${SRC}`]));
  return import(pathToFileURL(f).href);
}
const MAP = { "data-tunnel-v2": "ari", "data-claude-epoch-20261106": "claude", "data-codex-worker": "codex" };
const ctx = (channel) => ({ channel, principalMap: MAP, decision: { outcome: "ALLOW" }, now: "2026-12-11T12:00:00Z", proposal: { n: Math.random() } });
const [ari, claude, codex] = [() => ctx("data-tunnel-v2"), () => ctx("data-claude-epoch-20261106"), () => ctx("data-codex-worker")];
const send = (M, d, c, o) => M.sendMessage(d, { to: "ari", task_id: "t1", correlation_id: "c", kind: "request", body: "b", ...o }, c);
const head = async (M, d, id) => (await M.loadMessage(d, id)).head_sha256;

test("BUILD: two independent builds (different dirs, different cwd) are byte- and manifest-identical", async () => {
  const [a, b] = [tmp("rel-a-"), tmp("rel-b-")];
  const m1 = await buildRelease({ repo: REPO, commit: TARGET, outDir: a });
  const cwd = process.cwd(); process.chdir(os.tmpdir()); let m2; try { m2 = await buildRelease({ repo: REPO, commit: TARGET, outDir: b }); } finally { process.chdir(cwd); }
  assert.equal(m1.manifest_sha256, m2.manifest_sha256);
  assert.deepEqual(fs.readFileSync(path.join(a, DEST)), fs.readFileSync(path.join(b, DEST)));
  assert.deepEqual(fs.readFileSync(path.join(a, "release-manifest.json")), fs.readFileSync(path.join(b, "release-manifest.json")));
  assert.deepEqual(fs.readFileSync(path.join(a, DEST)), execFileSync("git", ["-C", REPO, "show", `${TARGET}:${SRC}`]), "artifact == git blob (verbatim copy)");
  assert.equal(m1.source_commit, TARGET); assert.ok(m1.states.includes("SUPERSEDED") && m1.states.includes("ACKNOWLEDGED"));
});
test("BUILD: the approved single-token patch is derived from the bundle itself and lands in the lineage", async () => {
  const m = await buildRelease({ repo: REPO, commit: HEADC, outDir: tmp("rel-p-") });
  const p = m.lineage.filter((g) => g.patched_from);
  assert.ok(p.length >= 1, "at least the limit-500 patch");
  const lim = p.find((g) => /limit/.test(g.patched_by));
  assert.equal(lim.sha256, "fbfa545ed63be2e6a39b1ce6812da6ab8b436e185501dbcf150145282ae275bc");   // the artifact deployed on Server B
  assert.equal(lim.patched_from, git("rev-parse", LIVE_COMMIT + "^{commit}"));
  assert.match(lim.change, /MAX_OPEN_PER_SENDER = 100; -> MAX_OPEN_PER_SENDER = 500;/);
  const base = m.lineage.find((g) => g.sha256 === LIVE_SHA);
  assert.equal(lim.bytes, base.bytes);                       // 100/500 are the same length: size alone cannot reveal the patch
  assert.deepEqual(lim.states, base.states);                 // a limit patch changes no state
  assert.ok(m.lineage.filter((g) => g.sha256 === lim.sha256).length === 1);
  const old = await buildRelease({ repo: REPO, commit: TARGET, outDir: tmp("rel-o-") });   // built before the bundle existed: knows nothing of it, and says so by omission
  assert.equal(old.lineage.filter((g) => g.patched_from).length, 0);
  assert.equal(old.files[0].sha256, m.files[0].sha256);
});

test("PREFLIGHT: the patched live artifact is known and only a warning; an unknown one still blocks", async () => {
  const m = await buildRelease({ repo: REPO, commit: HEADC, outDir: tmp("rel-q-") });
  const reg = (sha256) => ({ epoch: "e", components: [{ id: "mailbox", files: [{ sha256 }] }] });
  const served = { contract_sha256: m.contract_sha256, contract: { transition: { states: { QUEUED: ["ACCEPTED"] } } }, runtime: { v2_states_enabled: true } };
  const lim = m.lineage.find((g) => /limit/.test(g.patched_by ?? ""));
  const v = evaluatePreflight({ manifest: m, contractResponse: served, registry: reg(lim.sha256) });
  assert.deepEqual(v.findings.map((f) => f.code), ["runtime_patched_generation", "state_unknown_to_runtime", "state_unknown_to_runtime"]);
  assert.equal(v.findings[0].severity, "warn"); assert.equal(v.findings[0].detail.change, lim.change);
  assert.equal(v.findings[0].detail.live_commit, lim.patched_from);
  assert.equal(v.status, "DRIFT"); assert.equal(v.base_ok, true); assert.deepEqual(allow(v), { ok: true });
  assert.equal(allow(v, "ack").ok, false);            // the patch is based on a generation without the v2 states: those stay denied
  assert.deepEqual(v.features, { ack: false, superseded: false });
  const u = evaluatePreflight({ manifest: m, contractResponse: served, registry: reg("00".repeat(32)) });
  assert.deepEqual(u.findings.map((f) => f.code), ["runtime_artifact_unknown", "state_unknown_to_runtime", "state_unknown_to_runtime"]);  // one changed byte more and it blocks again
  assert.equal(u.base_ok, false); assert.equal(allow(u).ok, false);
});

test("BUILD: lineage names the live generation by hash (8621327 = 98be5810...) and it is older than the target", async () => {
  const m = await buildRelease({ repo: REPO, commit: TARGET, outDir: tmp("rel-l-") });
  const live = m.lineage.find((g) => g.sha256 === LIVE_SHA); assert.ok(live, "live hash is a known generation");
  assert.ok(live.commit.startsWith(LIVE_COMMIT)); assert.ok(!live.states.includes("SUPERSEDED")); assert.equal(live.bytes, 15262);
  assert.notEqual(m.files[0].sha256, LIVE_SHA);
});
test("BUILD: external imports are refused", () => {
  assert.throws(() => assertNoExternalDeps('import x from "left-pad";\n'), /external_import/);
  assert.doesNotThrow(() => assertNoExternalDeps('import path from "node:path";\n'));
});

test("REPRO: the six ESCALATEs - the live generation refuses SUPERSEDED (payload_invalid / state_invalid, radius unknown); the target accepts the same payload", async () => {
  const OLD = await oldModule(), dir = tmp("mbr-");
  const a = await send(NEW, dir, claude(), { to: "ari", correlation_id: "a" }), b = await send(NEW, dir, claude(), { to: "ari", correlation_id: "b" });
  const payload = { message_id: a.id, state: "SUPERSEDED", expected_head_sha256: await head(NEW, dir, a.id), superseded_by: b.id, note: "replaced by newer request" };
  await assert.rejects(OLD.planTransition(dir, payload, claude()), (e) => e.code === "payload_invalid", "live: the key superseded_by is unknown to v1 -> payload_invalid (checked before the state)");
  const { superseded_by, ...noKey } = payload;
  await assert.rejects(OLD.planTransition(dir, noKey, claude()), (e) => e.code === "state_invalid", "live: even without the key the state SUPERSEDED is unknown");
  assert.equal(await OLD.radius(dir, "nyxa_agent_message_transition", payload, claude()), undefined, "live: radius unknown -> gamma C5 ESCALATE");
  assert.equal(await NEW.radius(dir, "nyxa_agent_message_transition", payload, claude()), 1, "target: radius 1");
});
test("REPRO: same ESCALATE surface for a stale head - but the error class differs (stale_head)", async () => {
  const dir = tmp("mbs-"), a = await send(NEW, dir, claude());
  const p = { message_id: a.id, state: "CANCELLED", note: "n", expected_head_sha256: "0".repeat(64) };
  await assert.rejects(NEW.planTransition(dir, p, claude()), (e) => e.code === "stale_head");
  assert.equal(await NEW.radius(dir, "nyxa_agent_message_transition", p, claude()), undefined);
});

test("COMPAT: a store written by the live generation reads unchanged under the target, and the chain continues", async () => {
  const OLD = await oldModule(), dir = tmp("mbc-");
  const m = await send(OLD, dir, claude(), { to: "codex" });
  await OLD.transition(dir, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: await head(OLD, dir, m.id) }, codex());
  const before = await OLD.loadMessage(dir, m.id), after = await NEW.loadMessage(dir, m.id);
  assert.equal(after.head_sha256, before.head_sha256); assert.equal(after.state, "ACCEPTED"); assert.equal(after.events.length, before.events.length);
  await NEW.transition(dir, { message_id: m.id, state: "RUNNING", expected_head_sha256: after.head_sha256 }, codex());
  await NEW.transition(dir, { message_id: m.id, state: "COMPLETED", result: "r", expected_head_sha256: await head(NEW, dir, m.id) }, codex());
  await NEW.transition(dir, { message_id: m.id, state: "VERIFIED", note: "gelesen", expected_head_sha256: await head(NEW, dir, m.id) }, claude());
  const oldView = await OLD.loadMessage(dir, m.id); assert.equal(oldView.state, "VERIFIED", "v1-only states written by the target stay readable by the live generation");
  assert.equal((await NEW.inbox(dir, { limit: 50 }, claude())).messages.length, 1);
});
test("COMPAT: idempotent send, id and sha are identical across generations (client outbox ids stay valid)", async () => {
  const OLD = await oldModule(), [d1, d2] = [tmp("mbi-1-"), tmp("mbi-2-")];
  const x = await send(OLD, d1, claude()), y = await send(NEW, d2, claude());
  assert.equal(x.id, y.id); assert.equal(NEW.messageId("claude", "ari", "t1", "c", "request"), x.id);
});
test("ROLLBACK LIMIT: a v2-only state (ACKNOWLEDGED/SUPERSEDED) makes the message unreadable for the old generation -> rollback guard is required", async () => {
  const OLD = await oldModule(), dir = tmp("mbk-");
  const n = await send(NEW, dir, claude(), { kind: "notice" });
  await NEW.transition(dir, { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(NEW, dir, n.id) }, ari());
  assert.equal((await NEW.loadMessage(dir, n.id)).state, "ACKNOWLEDGED");
  await assert.rejects(OLD.loadMessage(dir, n.id), "old code cannot interpret the v2 state: rollback after v2 states exist would show BROKEN");
  assert.equal((await OLD.inbox(dir, {}, claude())).messages?.[0]?.state ?? "BROKEN", "BROKEN");
});

test("TARGET: ACKNOWLEDGED (notice, recipient only) and SUPERSEDED (sender, live successor) behave per contract", async () => {
  const dir = tmp("mbt-");
  const n = await send(NEW, dir, claude(), { kind: "notice", correlation_id: "n" });
  await assert.rejects(NEW.transition(dir, { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(NEW, dir, n.id) }, claude()), (e) => e.code === "transition_not_authorised", "sender cannot acknowledge its own notice");
  const r = await send(NEW, dir, claude(), { correlation_id: "r1" });
  await assert.rejects(NEW.transition(dir, { message_id: r.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(NEW, dir, r.id) }, ari()), (e) => e.code === "acknowledge_notice_only");
  const r2 = await send(NEW, dir, claude(), { correlation_id: "r2" });
  await assert.rejects(NEW.transition(dir, { message_id: r.id, state: "SUPERSEDED", note: "x", expected_head_sha256: await head(NEW, dir, r.id) }, claude()), (e) => e.code === "successor_required");
  await NEW.transition(dir, { message_id: r.id, state: "SUPERSEDED", note: "newer", superseded_by: r2.id, expected_head_sha256: await head(NEW, dir, r.id) }, claude());
  assert.equal((await NEW.loadMessage(dir, r.id)).state, "SUPERSEDED");
  await assert.rejects(NEW.transition(dir, { message_id: r.id, state: "CANCELLED", note: "x", expected_head_sha256: await head(NEW, dir, r.id) }, claude()), "terminal");
  await NEW.transition(dir, { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(NEW, dir, n.id) }, ari());
  const e = await NEW.inbox(dir, { state: "ACKNOWLEDGED" }, ari()); assert.equal(e.messages.length, 1);
});
test("TARGET: invalid/stale/missing heads, unauthorised actors and the per-sender cap are refused without writing", async () => {
  const dir = tmp("mbn-"), m = await send(NEW, dir, claude(), { to: "codex" }); const h = await head(NEW, dir, m.id);
  for (const bad of [undefined, h.slice(0, 8), "0".repeat(64)]) await assert.rejects(NEW.transition(dir, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: bad }, codex()));
  await assert.rejects(NEW.transition(dir, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: h }, claude()), (e) => e.code === "transition_not_authorised", "sender cannot accept");
  await assert.rejects(NEW.transition(dir, { message_id: m.id, state: "ACCEPTED", expected_head_sha256: h }, ari()), "a third party is not a party");
  assert.equal(await head(NEW, dir, m.id), h, "nothing written");
  assert.equal(NEW.WRITE_CONTRACT.transition.who.recipient.includes("ACKNOWLEDGED"), true);
});
test("TARGET: the cap of 100 open messages per sender stays (not raised) and reports capacity", async () => {
  const dir = tmp("mbcap-"); let last;
  for (let i = 0; i < 100; i++) last = await send(NEW, dir, claude(), { correlation_id: "k" + i, kind: "notice" });
  await assert.rejects(send(NEW, dir, claude(), { correlation_id: "k100", kind: "notice" }), (e) => e.code === "too_many_open_messages");
  const cap = await NEW.capacityOf(dir, "claude"); assert.equal(cap.open, 100); assert.ok(last.id);
});

const manifestFor = async () => buildRelease({ repo: REPO, commit: TARGET, outDir: tmp("rel-p-") });
const regOf = (sha) => ({ epoch: "d9685c309eb011c8", components: [{ id: "mailbox", files: [{ sha256: sha }] }] });
test("PREFLIGHT: live generation (8621327) -> DRIFT (not blocking), base allowed, v2 states denied locally, class named", async () => {
  const man = await manifestFor();
  const v = evaluatePreflight({ manifest: man, contractResponse: { error: { code: "query_invalid" } }, registry: regOf(LIVE_SHA) });
  assert.equal(v.status, "DRIFT"); assert.equal(v.base_ok, true); assert.ok(v.live_commit.startsWith(LIVE_COMMIT));
  assert.deepEqual(v.findings.map((f) => f.code).sort(), ["contract_not_served", "runtime_older_generation", "state_unknown_to_runtime", "state_unknown_to_runtime"]);
  assert.equal(allow(v, "base").ok, true); assert.equal(allow(v, "superseded").reason, "feature_not_deployed:superseded"); assert.equal(allow(v, "ack").ok, false);
});
test("PREFLIGHT: matching release -> OK; unknown artifact hash or served-contract mismatch -> blocking", async () => {
  const man = await manifestFor(), cx = { channel: "c", principalMap: { c: "claude" } }, served = await NEW0.inbox("/x", { contract: true }, cx, { v2Enabled: true });
  const gatedResp = await NEW0.inbox("/x", { contract: true }, cx, { v2Enabled: false });
  const g = evaluatePreflight({ manifest: man, contractResponse: gatedResp, registry: regOf(man.files[0].sha256) });
  assert.equal(g.status, "DRIFT"); assert.equal(g.base_ok, true); assert.deepEqual(g.findings.map((f) => f.code), ["v2_states_not_enabled", "v2_states_not_enabled"]); assert.equal(allow(g, "superseded").ok, false);
  const ok = evaluatePreflight({ manifest: man, contractResponse: served, registry: regOf(man.files[0].sha256) });
  assert.equal(ok.status, "OK"); assert.equal(allow(ok, "superseded").ok, true);
  const unk = evaluatePreflight({ manifest: man, contractResponse: served, registry: regOf("f".repeat(64)) }); assert.equal(unk.status, "DRIFT_BLOCKING"); assert.equal(allow(unk).ok, false);
  const mis = evaluatePreflight({ manifest: man, contractResponse: { ...served, contract_sha256: "e".repeat(64) }, registry: regOf(man.files[0].sha256) }); assert.equal(mis.status, "DRIFT_BLOCKING");
});
test("DIAGNOSE: the refusal classes that look identical at the gate are told apart", async () => {
  const { contract } = await NEW0.inbox("/x", { contract: true }, { channel: "c", principalMap: { c: "claude" } });
  const msg = { head_sha256: "a".repeat(64), role: "sender", state: "QUEUED" };
  const d = (payload, m = msg, c = contract) => diagnoseRefusal({ payload, message: m, contract: c }).class;
  assert.equal(d({ state: "SUPERSEDED", expected_head_sha256: msg.head_sha256 }, msg, { transition: { states: { QUEUED: ["ACCEPTED"] }, who: { sender: [] } } }), "state_unknown_to_runtime");
  assert.equal(d({ state: "CANCELLED" }), "head_missing"); assert.equal(d({ state: "CANCELLED", expected_head_sha256: "a".repeat(8) }), "head_stale_or_truncated");
  assert.equal(d({ state: "ACCEPTED", expected_head_sha256: msg.head_sha256 }), "not_permitted_for_role");
  assert.equal(d({ state: "CANCELLED", expected_head_sha256: msg.head_sha256 }), "other_or_effect_radius_unknown");
  assert.equal(diagnoseRefusal({ payload: { state: "X" }, message: msg, contract: undefined }).class, "contract_unavailable");
  assert.equal(diagnoseRefusal({ payload: { state: "SUPERSEDED", expected_head_sha256: msg.head_sha256 }, message: msg, contract, runtime: { v2_states_enabled: false } }).class, "v2_states_not_enabled");
});
test("OUTBOX: a blocking drift verdict keeps the handoff PENDING before any send; no verdict/ok -> unchanged behaviour", async () => {
  const dir = tmp("mbo-"), calls = []; const e = await enqueue(dir, "claude", { to: "ari", task_id: "t", correlation_id: "c", kind: "notice", body: "x" });
  const io = { send: async () => { calls.push("send"); return { id: e.id, message_sha256: "s" }; }, readback: async () => ({ message_sha256: "s" }) };
  const r1 = await attempt(dir, e.id, { ...io, preflight: async () => ({ base_ok: false, findings: [{ code: "runtime_artifact_unknown" }] }) });
  assert.equal(r1.status, "PENDING"); assert.match(r1.last_error, /^preflight_blocked/); assert.deepEqual(calls, []);
  const r2 = await attempt(dir, e.id, { ...io, preflight: async () => ({ base_ok: true, findings: [{ code: "runtime_older_generation" }] }) });
  assert.equal(r2.status, "DELIVERED"); assert.deepEqual(calls, ["send"]);
});

test("GATE: v2-only states stay OFF until a root-owned marker exists (default = production before the enable step); the refusal is diagnosable", async () => {
  const dir = tmp("mbg-"), a = await send(NEW0, dir, claude(), { correlation_id: "a" }), b = await send(NEW0, dir, claude(), { correlation_id: "b" });
  const n = await send(NEW0, dir, claude(), { kind: "notice", correlation_id: "n" });
  const sup = { message_id: a.id, state: "SUPERSEDED", note: "newer", superseded_by: b.id, expected_head_sha256: await head(NEW0, dir, a.id) };
  const ack = { message_id: n.id, state: "ACKNOWLEDGED", expected_head_sha256: await head(NEW0, dir, n.id) };
  await assert.rejects(NEW0.planTransition(dir, sup, claude()), (e) => e.code === "v2_states_not_enabled");
  await assert.rejects(NEW0.transition(dir, ack, ari()), (e) => e.code === "v2_states_not_enabled");
  assert.equal(await NEW0.radius(dir, "nyxa_agent_message_transition", sup, claude()), undefined, "gate: radius unknown -> C5 ESCALATE (same surface as today, now diagnosable)");
  assert.equal((await NEW0.inbox(dir, { contract: true }, claude())).runtime.v2_states_enabled, false);
  // v1 states are unaffected by the gate
  await NEW0.transition(dir, { message_id: a.id, state: "CANCELLED", note: "n", expected_head_sha256: sup.expected_head_sha256 }, claude());
  // marker semantics: regular file, not a symlink, owner uid (0 in production; the test uses its own uid), not group/world-writable
  const uid = process.getuid(), mk = path.join(dir, NEW0.V2_MARKER), o = { markerUid: uid };
  fs.writeFileSync(mk, "enabled\n", { mode: 0o644 }); assert.equal(await NEW0.v2StatesEnabled(dir, o), true);
  assert.equal(await NEW0.v2StatesEnabled(dir, {}), uid === 0, "production check requires uid 0");
  fs.chmodSync(mk, 0o666); assert.equal(await NEW0.v2StatesEnabled(dir, o), false, "writable by others -> off");
  fs.rmSync(mk); fs.symlinkSync("/etc/hostname", mk); assert.equal(await NEW0.v2StatesEnabled(dir, o), false, "symlink -> off");
  fs.rmSync(mk); fs.writeFileSync(mk, "x", { mode: 0o644 }); await NEW0.transition(dir, ack, ari(), o);
  assert.equal((await NEW0.loadMessage(dir, n.id)).state, "ACKNOWLEDGED"); assert.equal((await NEW0.inbox(dir, { contract: true }, claude(), o)).runtime.v2_states_enabled, true);
});

test("OUTBOX: blocking drift keeps handoffs PENDING; after compatibility is restored drain() continues them exactly once (no duplicates, ids stable)", async () => {
  const dir = tmp("mbq-"), sent = [], store = new Map();
  const es = [];
  for (const c of ["a", "b", "c"]) es.push(await enqueue(dir, "claude", { to: "ari", task_id: "t", correlation_id: c, kind: "notice", body: "x" + c }));
  assert.equal((await enqueue(dir, "claude", { to: "ari", task_id: "t", correlation_id: "a", kind: "notice", body: "xa" })).id, es[0].id, "re-enqueue = same id (no duplicate entry)");
  let blocking = true;
  const io = { preflight: async () => ({ base_ok: !blocking, findings: [{ code: "contract_sha_mismatch", severity: "block" }] }),
    send: async (p) => { const id = NEW0.messageId("claude", p.to, p.task_id, p.correlation_id, p.kind); sent.push(id); store.set(id, "sha-" + id); return { id, message_sha256: store.get(id) }; },
    readback: async (id) => store.has(id) ? { message_sha256: store.get(id) } : null };
  const d1 = await drain(dir, io); assert.deepEqual([d1.pending, d1.delivered], [3, 0]); assert.deepEqual(sent, [], "nothing sent while blocked");
  assert.ok(d1.items.every((i) => i.status === "PENDING"));
  blocking = false; const d2 = await drain(dir, io); assert.deepEqual([d2.pending, d2.delivered], [0, 3]); assert.equal(sent.length, 3); assert.equal(new Set(sent).size, 3);
  const d3 = await drain(dir, io); assert.equal(d3.delivered, 3); assert.equal(sent.length, 3, "DELIVERED entries are never re-sent");
});

test("GATE race (Codex HIGH): marker removed after planTransition but before the write => no v2 event is written", async () => {
  const dir = tmp("mbr-"), a = await send(NEW0, dir, claude(), { correlation_id: "a" }), b = await send(NEW0, dir, claude(), { correlation_id: "b" });
  const sup = { message_id: a.id, state: "SUPERSEDED", note: "newer", superseded_by: b.id, expected_head_sha256: await head(NEW0, dir, a.id) };
  let calls = 0; const marker = async () => ++calls === 1;   // present for the plan, gone for the write-time re-check
  await assert.rejects(NEW0.transition(dir, sup, claude(), { v2Enabled: marker }), (e) => e.code === "v2_states_not_enabled");
  assert.equal(calls, 2, "gate checked in plan AND immediately before the write");
  assert.equal(fs.readdirSync(path.join(dir, a.id)).filter((x) => /^e-/.test(x)).length, 0, "no event file");
  assert.equal((await NEW0.loadMessage(dir, a.id)).state, "QUEUED");
});
