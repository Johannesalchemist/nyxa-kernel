// Needs a readable runtime dist (default: the live one on Server B, only read; everything is copied to a temp dir first). NYXA_DIST overrides.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath, pathToFileURL } from "node:url";
import crypto from "node:crypto"; import { childEnv, distOf, probe } from "./channelWriteProbe.mjs";
const HERE = path.dirname(fileURLToPath(import.meta.url)), LIVE = process.env.NYXA_DIST ?? "/opt/nyxa-governed-memory-mcp-runtime/dist";
if (!fs.existsSync(path.join(LIVE, "tools/policy.mode.js"))) { console.error("no runtime dist at " + LIVE); process.exit(1); }   // never a silent skip
const T = fs.mkdtempSync(path.join(os.tmpdir(), "pol-")); process.on("exit", () => fs.rmSync(T, { recursive: true, force: true }));
const D = path.join(T, "dist"); for (const s of ["policy", "governance", "connector", "tools", "toolbox"]) fs.cpSync(path.join(LIVE, s), path.join(D, s), { recursive: true });
fs.writeFileSync(path.join(T, "package.json"), '{"type":"module"}'); fs.symlinkSync(path.join(path.dirname(LIVE), "node_modules"), path.join(T, "node_modules"));
const out = path.join(D, "tools/policy.mode.new.js"); execFileSync("python3", ["-I", path.join(HERE, "policy_mode_patch.py"), path.join(LIVE, "tools/policy.mode.js"), out]);
const imp = (p) => import(pathToFileURL(path.join(D, p)).href);
const [oldM, newM, { resolveToolProfile }, { TOOL_POLICIES }] = await Promise.all([imp("tools/policy.mode.js"), imp("tools/policy.mode.new.js"), imp("policy/toolProfile.js"), imp("policy/toolPolicy.js")]);
const MODES = ["observe_only", "document", "suggest", "draft", "supervised_execute"], PROFILES = [undefined, "chatgpt_governed_execute", "chatgpt_readonly", "typo"];
const cfg = (agentMode, p) => ({ agentMode, toolProfile: resolveToolProfile(p) }), row = (r, t) => r.tools.find((x) => x.tool === t);
test("only information is added: every old field is identical in all modes and profiles", () => {
  for (const m of MODES) for (const p of PROFILES) {
    const a = oldM.buildPolicyMode(cfg(m, p)), b = newM.buildPolicyMode(cfg(m, p)); delete b.how_to_read; b.tools.forEach((t) => delete t.proposal_route);
    assert.deepEqual(b, a, `${m}/${p}`); } });
test("Ari's configuration: direct stays denied, the governed route is visible", () => {
  const r = newM.buildPolicyMode(cfg("draft", "chatgpt_governed_execute"));
  for (const t of ["nyxa_agent_message_send", "nyxa_agent_message_transition"]) { assert.equal(row(r, t).reason, "tool_not_allowed_by_profile"); assert.equal(row(r, t).proposal_route.gamma_baseline, "ALLOW"); assert.equal(row(r, t).proposal_route.identity_checked, false); assert.ok(r.blocked_capabilities.includes(t)); } });
test("no ALLOW for a tool that needs a mandate or a person; no per-tool detail when the profile cannot propose; no reachability promise", () => {
  for (const m of MODES) for (const p of PROFILES) { const r = newM.buildPolicyMode(cfg(m, p));
    assert.ok(!("proposable_capabilities" in r)); assert.doesNotMatch(r.how_to_read, /reachable/); const open = r.tools.filter((t) => t.proposal_route?.gamma_baseline === "ALLOW").map((t) => t.tool);
    if (["chatgpt_readonly", "typo"].includes(p)) assert.equal(new Set(r.tools.filter((t) => t.proposal_route).map((t) => JSON.stringify(t.proposal_route))).size, 1);
    for (const t of open) { const pol = TOOL_POLICIES[t]; assert.equal(pol.capabilityClass, "I1"); assert.equal(pol.requiresHumanApproval, false); assert.notEqual(pol.executionRisk, "high"); assert.equal(pol.allowedInV01, true); }
    if (["chatgpt_readonly", "typo"].includes(p) || MODES.indexOf(m) < 3) assert.ok(!open.includes("nyxa_agent_message_send"), `${m}/${p}`); } });
test("the patch refuses any other input", () => { const f = path.join(T, "x.js"); fs.writeFileSync(f, fs.readFileSync(path.join(LIVE, "tools/policy.mode.js"), "utf8") + "\n"); assert.notEqual(spawnSync("python3", ["-I", path.join(HERE, "policy_mode_patch.py"), f, path.join(T, "y.js")]).status, 0); assert.ok(!fs.existsSync(path.join(T, "y.js"))); });

const yaml = (mode = "draft", profile = "chatgpt_governed_execute", dir = "data-tunnel-v2") => `mcp:\n  commands:\n    # command: "NYXA_AGENT_MODE=observe_only node dist/index.js"\n    - channel: main\n      command: "env -C /r NYXA_DATA_DIR=/r/${dir} NYXA_AGENT_MODE=${mode} NYXA_MCP_TOOL_PROFILE=${profile} node /r/dist/index.js"\n`;
const MB = await imp("toolbox/agentMailboxV1.js"), MAP = { "data-tunnel-v2": "ari", c: "claude" }, ctx = (channel) => ({ channel, principalMap: MAP, now: "2026-12-29T12:00:00Z", decision: { outcome: "ALLOW" }, proposal: { n: crypto.randomUUID() } });
/** Real messages, written by the deployed module itself. */
const store = async (n, close = []) => { const s = fs.mkdtempSync(path.join(T, "s-")); fs.chmodSync(s, 0o750);
  for (let i = 0; i < n; i++) { const r = await MB.sendMessage(s, { to: "claude", task_id: "t", correlation_id: "c" + i, kind: "notice", body: "x" }, ctx("data-tunnel-v2"));
    if (close.includes(i)) await MB.transition(s, { message_id: r.id, state: "CANCELLED", note: "n", expected_head_sha256: r.message_sha256 }, ctx("data-tunnel-v2")); } return s; };
const ONE = await store(1), FULL = await store(500);
const channels = { "data-tunnel-v2": "ari" }, run = (y, s = ONE, c = channels) => probe({ yaml: y, dist: D, channels: c, store: s });
test("probe: judges the dist the command starts, not another one", () => { assert.equal(distOf(yaml()), "/r/dist"); assert.throws(() => distOf(yaml().replace("/r/dist/", "a/b/dist/"))); assert.equal(distOf('subcommand: "node /old/dist/index.js"\n' + yaml()), "/r/dist"); });
test("probe: the deployed configuration is open", async () => { const r = await run(yaml()); assert.equal(r.ok, true, JSON.stringify(r)); assert.equal(r.principal, "ari"); });
test("probe: each real regression is caught", async () => {
  for (const [y, s, c, want] of [[yaml("suggest"), , , /mode_below_minimum/], [yaml("observe_only"), , , /mode_below_minimum/], [yaml("draft", "chatgpt_readonly"), , , /propose_action_not_in_profile/], [yaml("draft", "chatgpt_governed_exec"), , , /profile_unknown/],
    [yaml("draft", "chatgpt_governed_execute", "data-tunnel-v3"), , , /no_principal/], [yaml(), FULL, , /mailbox_full:500\/500/], [yaml("draft", "chatgpt_governed_execute", "constructor"), , , /no_principal/]]) {
    const r = await run(y, s ?? ONE, c ?? channels); assert.equal(r.ok, false, String(want)); assert.match(r.blocked.join(" "), want); } });
test("probe: malformed principal is refused like in the deployed module", async () => { const r = await run(yaml(), ONE, { "data-tunnel-v2": "a b!" }); assert.equal(r.ok, false); assert.match(r.blocked.join(), /no_principal/); });
test("probe: a principal the module treats as read-only is blocked (seam: a module that exports mayWrite)", async () => {
  const f = path.join(D, "toolbox/agentMailboxV1.js"), keep = fs.readFileSync(f), D2 = path.join(T, "dist2"); fs.cpSync(D, D2, { recursive: true });
  fs.writeFileSync(path.join(D2, "toolbox/agentMailboxV1.js"), keep + '\nexport function mayWrite(p) { return p !== "ari"; }\n');
  const r = await probe({ yaml: yaml(), dist: D2, channels, store: ONE }); assert.match(r.blocked.join(), /principal_read_only/); });
test("probe: count equals the module's own rule - closed do not count, broken chains do", async () => {
  assert.match((await run(yaml(), await store(400))).warn.join(), /mailbox_filling:400/); const s = await store(3, [0, 1]); assert.equal((await run(yaml(), s)).open, 1);
  const d = fs.readdirSync(s).map((n) => path.join(s, n)).find((n) => fs.existsSync(path.join(n, "e-0001.json"))), e = path.join(d, "e-0001.json"); fs.chmodSync(e, 0o640); fs.appendFileSync(e, "x");
  const r = await run(yaml(), s); assert.equal(r.open, 2); assert.match(r.warn.join(), /unreadable_messages:1/); });
test("probe: anything but one plain command line is an error, not an answer", () => {
  const cmd = (c) => `mcp:\n  commands:\n    - channel: main\n      command: ${c}\n`, ok = 'env -C /r NYXA_AGENT_MODE=draft node /r/dist/index.js'; assert.equal(childEnv(cmd(`"${ok}"`)).NYXA_AGENT_MODE, "draft");
  for (const y of ["mcp: {}", yaml() + yaml(), cmd(`"${ok}" # NYXA_AGENT_MODE=observe_only`), cmd(ok), cmd(`"${ok.replace("=draft", "='draft'")}"`), cmd(`"env NYXA_AGENT_MODE=draft NYXA_AGENT_MODE=observe_only node /r/dist/index.js"`), cmd(`"${ok} # NYXA_AGENT_MODE=observe_only"`), cmd(`"${ok}"`) + `    - command: "${ok}"\n`, cmd('"env NYXA_AGENT_MODE=draft sh -c x"')]) assert.throws(() => childEnv(y), y); });
