// Read-only: is the governed mailbox write path of an agent channel open in the DEPLOYED configuration? Uses the live policy/gamma modules
// themselves, so it cannot drift from them. It proves configuration, not delivery: only a real send with readback proves the effect.
// usage: node channelWriteProbe.mjs <tunnel.yaml> [--dist DIR] [--channels FILE] [--store DIR]     exit 0 open, 1 blocked, 2 could not check
import fs from "node:fs"; import path from "node:path"; import { pathToFileURL } from "node:url";
const ACTIONS = ["nyxa_agent_message_send", "nyxa_agent_message_transition"], TERMINAL = new Set(["VERIFIED", "DECLINED", "CANCELLED", "ACKNOWLEDGED", "SUPERSEDED"]);
/** NAME=value pairs of the ONE command line that starts dist/index.js. More or fewer than one is an error, never a guess. */
export function childEnv(yaml) {
  const lines = yaml.split("\n").filter((l) => !/^\s*#/.test(l) && /^\s*command:/.test(l) && /dist\/index\.js/.test(l));
  if (lines.length !== 1) throw new Error("command_line_count_" + lines.length);
  return Object.fromEntries([...lines[0].matchAll(/(?:^|[\s"'])([A-Z][A-Z0-9_]*)=([^\s"']*)/g)].map((m) => [m[1], m[2]]));
}
export function openCount(store, principal) {
  let open = 0, unreadable = 0;
  for (const id of fs.readdirSync(store).filter((n) => /^m-[0-9a-f]{32}$/.test(n))) {
    try {
      const d = path.join(store, id), m = JSON.parse(fs.readFileSync(path.join(d, "message.json"), "utf8")); if (m.from !== principal) continue;
      const last = fs.readdirSync(d).filter((n) => /^e-\d{4}\.json$/.test(n)).sort().pop();
      if (!last || !TERMINAL.has(JSON.parse(fs.readFileSync(path.join(d, last), "utf8")).state)) open++;
    } catch { unreadable++; }
  }
  return { open, unreadable };
}
export async function probe({ yaml, dist, channels, store }) {
  const imp = (p) => import(pathToFileURL(path.join(dist, p)).href);
  const [{ evaluateProposal }, { TOOL_POLICIES }, { enforcePolicy }, P] = await Promise.all([imp("governance/gamma.js"), imp("policy/toolPolicy.js"), imp("policy/enforcePolicy.js"), imp("policy/toolProfile.js")]);
  const env = childEnv(yaml), blocked = [], warn = [], mode = env.NYXA_AGENT_MODE ?? "(unset)", profile = P.resolveToolProfile(env.NYXA_MCP_TOOL_PROFILE);
  const channel = path.basename(env.NYXA_DATA_DIR ?? ""), principal = Object.hasOwn(channels, channel) ? channels[channel] : null;
  if (profile.active && !profile.recognized) blocked.push("profile_unknown:" + profile.name);
  if (!P.isToolAllowedByProfile(profile, "nyxa_propose_action")) blocked.push("propose_action_not_in_profile");
  if (!enforcePolicy("nyxa_propose_action", mode).allowed) blocked.push("propose_action_denied_in_mode:" + mode);
  if (!principal) blocked.push("channel_has_no_principal:" + channel);
  for (const a of ACTIONS) {
    const d = evaluateProposal({ action: a, target: "mailbox:/message", estimatedIrreversibility: "I1", claims: [{ tag: "FACT", statement: "probe", source: "channelWriteProbe" }] }, { toolPolicy: TOOL_POLICIES[a], mode, now: Date.now(), effectRadius: 1 });
    if (d.outcome !== "ALLOW") blocked.push(`${a}:${d.outcome}:${d.reason}`);
  }
  const lim = [...fs.readFileSync(path.join(dist, "toolbox/agentMailboxV1.js"), "utf8").matchAll(/MAX_OPEN_PER_SENDER = (\d+)/g)];
  if (lim.length !== 1) throw new Error("limit_not_found");
  const limit = Number(lim[0][1]), { open, unreadable } = openCount(store, principal);
  if (open + unreadable >= limit) blocked.push(`mailbox_full:${open + unreadable}/${limit}`); else if (open + unreadable >= 0.8 * limit) warn.push(`mailbox_filling:${open + unreadable}/${limit}`);
  if (unreadable) warn.push("unreadable_messages:" + unreadable);
  return { ok: !blocked.length, channel, principal, mode, profile: profile.active ? profile.name : null, open, limit, blocked, warn };
}
if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const a = process.argv.slice(2), opt = (k, d) => (a.includes(k) ? a[a.indexOf(k) + 1] : d);
  try {
    const r = await probe({ yaml: fs.readFileSync(a[0], "utf8"), dist: opt("--dist", "/opt/nyxa-governed-memory-mcp-runtime/dist"),
      channels: JSON.parse(fs.readFileSync(opt("--channels", "/etc/nyxa-agent-channels.json"), "utf8")), store: opt("--store", "/var/lib/nyxa-agent-mailbox") });
    console.log(JSON.stringify(r)); process.exit(r.ok ? 0 : 1);
  } catch (e) { console.log(JSON.stringify({ ok: null, error: String(e.code ?? e.message) })); process.exit(2); }
}
