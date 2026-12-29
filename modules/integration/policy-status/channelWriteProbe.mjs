// Read-only: is the governed mailbox write path of an agent channel open in the DEPLOYED configuration? Uses the live policy/gamma modules
// themselves, so it cannot drift from them. It proves configuration, not delivery: only a real send with readback proves the effect.
// usage: node channelWriteProbe.mjs <tunnel.yaml> [--channels FILE] [--store DIR]     exit 0 open, 1 blocked, 2 could not check
import fs from "node:fs"; import * as fsp from "node:fs/promises"; import path from "node:path"; import { pathToFileURL } from "node:url";
const ACTIONS = ["nyxa_agent_message_send", "nyxa_agent_message_transition"], TERMINAL = new Set(["VERIFIED", "DECLINED", "CANCELLED", "ACKNOWLEDGED", "SUPERSEDED"]);
/** Environment of the ONE command. Accepts only the plain layout that is deployed: `command: "env [-C dir] NAME=value... node .../dist/index.js"`. Everything else is an error. */
export function childEnv(yaml) {
  const lines = yaml.split("\n").filter((l) => !/^\s*#/.test(l) && /(^|[\s{,"'-])command["']?\s*:/.test(l)); if (lines.length !== 1) throw new Error("command_line_count_" + lines.length);
  const m = /^\s*(?:-\s*)?command:\s*"([^"\\]*)"\s*$/.exec(lines[0]); if (!m) throw new Error("command_format");
  const t = m[1].trim().split(/\s+/), env = {}; let i = 0; if (t[i++] !== "env") throw new Error("command_format"); if (t[i] === "-C") i += 2;
  for (let a; (a = /^([A-Za-z_][A-Za-z0-9_]*)=([A-Za-z0-9_.\/:@,-]*)$/.exec(t[i] ?? "")); i++) { if (Object.hasOwn(env, a[1])) throw new Error("variable_twice:" + a[1]); env[a[1]] = a[2]; }
  if (!/^(\/\S+\/)?node$/.test(t[i] ?? "") || !/\/dist\/index\.js$/.test(t[i + 1] ?? "") || t.length !== i + 2) throw new Error("command_format");
  return env;
}
/** The dist directory the command really starts. */
export const distOf = (yaml) => { childEnv(yaml); return /(\/\S*\/dist)\/index\.js"\s*$/m.exec(yaml.split("\n").find((l) => !/^\s*#/.test(l) && /command:/.test(l)))[1]; };
/** Counts with the deployed module's own loadMessage, so a broken chain counts as open exactly like in a real send. The uid check is satisfied for a reading user. */
export async function openCount(store, principal, M) {
  const uid = process.getuid(), rfs = { ...fsp, lstat: async (p) => { const s = await fsp.lstat(p); s.uid = uid; return s; } }; let open = 0, unreadable = 0;
  for (const id of fs.readdirSync(store).filter((n) => /^m-[0-9a-f]{32}$/.test(n)))
    try { const m = await M.loadMessage(store, id, { fs: rfs }); if (m.message.from === principal && !TERMINAL.has(m.state)) open++; } catch { open++; unreadable++; }
  return { open, unreadable };
}
export async function probe({ yaml, dist, channels, store }) {
  const imp = (p) => import(pathToFileURL(path.join(dist, p)).href);
  const [{ evaluateProposal }, { TOOL_POLICIES }, { enforcePolicy }, P, M] = await Promise.all([imp("governance/gamma.js"), imp("policy/toolPolicy.js"), imp("policy/enforcePolicy.js"), imp("policy/toolProfile.js"), imp("toolbox/agentMailboxV1.js")]);
  const env = childEnv(yaml), blocked = [], warn = [], mode = env.NYXA_AGENT_MODE ?? "(unset)", profile = P.resolveToolProfile(env.NYXA_MCP_TOOL_PROFILE);
  const channel = path.basename(env.NYXA_DATA_DIR ?? ""), principal = Object.hasOwn(channels, channel) ? M.principalOf(channel, channels) : null;
  if (profile.active && !profile.recognized) blocked.push("profile_unknown:" + profile.name);
  if (!P.isToolAllowedByProfile(profile, "nyxa_propose_action")) blocked.push("propose_action_not_in_profile");
  if (!enforcePolicy("nyxa_propose_action", mode).allowed) blocked.push("propose_action_denied_in_mode:" + mode);
  if (!principal) blocked.push("channel_has_no_principal:" + channel);
  else if (typeof M.mayWrite === "function" && !M.mayWrite(principal)) blocked.push("principal_read_only:" + principal);
  for (const a of ACTIONS) {
    const d = evaluateProposal({ action: a, target: "mailbox:/message", estimatedIrreversibility: "I1", claims: [{ tag: "FACT", statement: "probe", source: "channelWriteProbe" }] }, { toolPolicy: TOOL_POLICIES[a], mode, now: Date.now(), effectRadius: 1 });
    if (d.outcome !== "ALLOW") blocked.push(`${a}:${d.outcome}:${d.reason}`);
  }
  const lim = [...fs.readFileSync(path.join(dist, "toolbox/agentMailboxV1.js"), "utf8").matchAll(/MAX_OPEN_PER_SENDER = (\d+)/g)];
  if (lim.length !== 1) throw new Error("limit_not_found");
  const limit = Number(lim[0][1]), { open, unreadable } = await openCount(store, principal, M);
  if (open >= limit) blocked.push(`mailbox_full:${open}/${limit}`); else if (open >= 0.8 * limit) warn.push(`mailbox_filling:${open}/${limit}`);
  if (unreadable) warn.push("unreadable_messages:" + unreadable);
  return { ok: !blocked.length, channel, principal, mode, profile: profile.active ? profile.name : null, open, limit, blocked, warn };
}
if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const a = process.argv.slice(2), opt = (k, d) => (a.includes(k) ? a[a.indexOf(k) + 1] : d);
  try {
    const yaml = fs.readFileSync(a[0], "utf8"), r = await probe({ yaml, dist: distOf(yaml),
      channels: JSON.parse(fs.readFileSync(opt("--channels", "/etc/nyxa-agent-channels.json"), "utf8")), store: opt("--store", "/var/lib/nyxa-agent-mailbox") });
    console.log(JSON.stringify(r)); process.exit(r.ok ? 0 : 1);
  } catch (e) { console.log(JSON.stringify({ ok: null, error: String(e.code ?? e.message) })); process.exit(2); }
}
