// Needs a readable runtime dist (default: the live one on Server B, only read; everything is copied to a temp dir first). NYXA_DIST overrides.
import test from "node:test"; import assert from "node:assert/strict"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { execFileSync, spawnSync } from "node:child_process"; import { fileURLToPath, pathToFileURL } from "node:url";
import { childEnv, probe } from "./channelWriteProbe.mjs";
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
    const a = oldM.buildPolicyMode(cfg(m, p)), b = newM.buildPolicyMode(cfg(m, p)); delete b.proposable_capabilities; delete b.how_to_read; b.tools.forEach((t) => delete t.proposal_route);
    assert.deepEqual(b, a, `${m}/${p}`); } });
test("Ari's configuration: direct stays denied, the governed route is visible", () => {
  const r = newM.buildPolicyMode(cfg("draft", "chatgpt_governed_execute"));
  for (const t of ["nyxa_agent_message_send", "nyxa_agent_message_transition"]) { assert.equal(row(r, t).reason, "tool_not_allowed_by_profile"); assert.equal(row(r, t).proposal_route.baseline, "ALLOW"); assert.ok(r.proposable_capabilities.includes(t)); assert.ok(r.blocked_capabilities.includes(t)); } });
test("nothing is shown as open that needs a mandate or a person, or that no profile can propose", () => {
  for (const m of MODES) for (const p of PROFILES) { const r = newM.buildPolicyMode(cfg(m, p));
    for (const t of r.proposable_capabilities) { const pol = TOOL_POLICIES[t]; assert.equal(pol.capabilityClass, "I1"); assert.equal(pol.requiresHumanApproval, false); assert.notEqual(pol.executionRisk, "high"); assert.equal(pol.allowedInV01, true); }
    if (["chatgpt_readonly", "typo"].includes(p) || MODES.indexOf(m) < 3) assert.ok(!r.proposable_capabilities.includes("nyxa_agent_message_send"), `${m}/${p}`); } });
test("the patch refuses any other input", () => { const f = path.join(T, "x.js"); fs.writeFileSync(f, fs.readFileSync(path.join(LIVE, "tools/policy.mode.js"), "utf8") + "\n"); assert.notEqual(spawnSync("python3", ["-I", path.join(HERE, "policy_mode_patch.py"), f, path.join(T, "y.js")]).status, 0); assert.ok(!fs.existsSync(path.join(T, "y.js"))); });

const yaml = (mode = "draft", profile = "chatgpt_governed_execute", dir = "data-tunnel-v2") => `mcp:\n  commands:\n    # command: "NYXA_AGENT_MODE=observe_only node dist/index.js"\n    - channel: main\n      command: "env -C /r NYXA_DATA_DIR=/r/${dir} NYXA_AGENT_MODE=${mode} NYXA_MCP_TOOL_PROFILE=${profile} node /r/dist/index.js"\n`;
const store = (n, states = {}) => { const s = fs.mkdtempSync(path.join(T, "s-")); for (let i = 0; i < n; i++) { const d = path.join(s, "m-" + String(i).padStart(32, "0")); fs.mkdirSync(d); fs.writeFileSync(path.join(d, "message.json"), '{"from":"ari"}'); if (states[i]) fs.writeFileSync(path.join(d, "e-0001.json"), JSON.stringify({ state: states[i] })); } return s; };
const channels = { "data-tunnel-v2": "ari" }, run = (y, s = store(1), c = channels) => probe({ yaml: y, dist: D, channels: c, store: s });
test("probe: the deployed configuration is open", async () => { const r = await run(yaml()); assert.equal(r.ok, true, JSON.stringify(r)); assert.equal(r.principal, "ari"); });
test("probe: each real regression is caught", async () => {
  for (const [y, s, c, want] of [[yaml("suggest"), , , /mode_below_minimum/], [yaml("observe_only"), , , /mode_below_minimum/], [yaml("draft", "chatgpt_readonly"), , , /propose_action_not_in_profile/], [yaml("draft", "chatgpt_governed_exec"), , , /profile_unknown/],
    [yaml("draft", "chatgpt_governed_execute", "data-tunnel-v3"), , , /no_principal/], [yaml(), store(500), , /mailbox_full:500\/500/], [yaml("draft", "chatgpt_governed_execute", "constructor"), , , /no_principal/]]) {
    const r = await run(y, s ?? store(1), c ?? channels); assert.equal(r.ok, false, String(want)); assert.match(r.blocked.join(" "), want); } });
test("probe: filling mailbox warns, closed messages do not count, broken ones do", async () => {
  assert.match((await run(yaml(), store(400))).warn.join(), /mailbox_filling:400/); assert.equal((await run(yaml(), store(3, { 0: "VERIFIED", 1: "COMPLETED" }))).open, 2);
  const s = store(2); fs.writeFileSync(path.join(s, "m-" + "0".repeat(32), "message.json"), "{"); assert.match((await run(yaml(), s)).warn.join(), /unreadable_messages:1/); });
test("probe: no command line or two is an error, not an answer", () => { assert.throws(() => childEnv("mcp: {}")); assert.throws(() => childEnv(yaml() + yaml())); });
