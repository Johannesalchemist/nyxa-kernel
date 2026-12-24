// Identity chain check (2026-12-06, Claude Code). Read-only: resolves
// transport channel -> data dir -> mailbox principal (agent-channels) -> authority principal (NYXA_DEVELOPMENT_ACTOR)
// -> allowed dev frames (frame families). Creates no identity and no authority.
/** Read-only actors (JUNO-BIND-01): an authority principal that must NEVER have a dev frame / mandate. */
export const READ_ONLY_ACTORS = Object.freeze(["juno"]);
export const WINDOWS = Object.freeze(["regular", "extended"]);   // "24h"/"7d" are NOT window values

/** Parse `KEY=value` tokens from a tunnel/channel command line (no secrets are returned). */
export function envFromCommand(cmd) {
  const env = {};
  for (const t of String(cmd).split(/\s+/)) { const m = /^(NYXA_[A-Z_]+)=(\S+)$/.exec(t); if (m) env[m[1]] = m[2]; }
  return env;
}
export function frameOperation({ root, window, actor }) { return `nyxa-dev-frame-v2-${root}-${window}-${actor}`; }
export function frameAllowed(op, families) {
  const m = /^nyxa-dev-frame-v2-([a-z0-9-]+)-(regular|extended)-([a-z][a-z0-9]{1,15})$/.exec(op);
  const f = m && families.find((x) => x.root === m[1]);
  return !!f && f.actors.includes(m[3]);
}
/**
 * @param channels  /etc/nyxa-agent-channels.json  (dataDirName -> mailbox principal)
 * @param transports [{name, command}]  transport launch commands
 * @param families  frame families (registry or DEFAULT)
 * @param mandates  nyxa_mandate_list().mandates (optional, for history consistency)
 */
export function resolveChain({ channels, transports, families, mandates = [] }) {
  const rows = [], problems = [];
  for (const t of transports) {
    const env = envFromCommand(t.command);
    const dataDir = env.NYXA_DATA_DIR?.split("/").filter(Boolean).at(-1) ?? null;
    const mailbox = dataDir ? channels[dataDir] ?? null : null;
    const authority = env.NYXA_DEVELOPMENT_ACTOR ?? null;
    const frames = authority ? families.flatMap((f) => WINDOWS.map((w) => frameOperation({ root: f.root, window: w, actor: authority }))).filter((op) => frameAllowed(op, families)) : [];
    const pastMandates = mandates.filter((m) => m.actor === authority).length;
    const row = { transport: t.name, dataDir, mailboxPrincipal: mailbox, authorityPrincipal: authority, executionIdentity: authority, frames, pastMandates };
    if (!dataDir) problems.push(`${t.name}:data_dir_missing`);
    else if (!mailbox) problems.push(`${t.name}:mailbox_principal_unmapped`);
    const ro = READ_ONLY_ACTORS.includes(authority);
    if (ro && (frames.length || pastMandates)) problems.push(`${t.name}:read_only_actor_has_authority`);
    if (authority && !ro && !frames.length) problems.push(`${t.name}:authority_principal_has_no_frame`);
    if (authority && !ro && mandates.length && !pastMandates) problems.push(`${t.name}:no_mandate_history_for_principal`);
    rows.push(row);
  }
  // one authority principal must never be reachable from two different mailbox principals
  const by = new Map();
  for (const r of rows.filter((r) => r.authorityPrincipal)) { const s = by.get(r.authorityPrincipal) ?? new Set(); s.add(r.mailboxPrincipal); by.set(r.authorityPrincipal, s); }
  for (const [a, s] of by) if (s.size > 1) problems.push(`authority_principal_shared:${a}`);
  // and the converse (Codex review Q1/MEDIUM): one mailbox principal must be bound to exactly one authority principal
  const byMailbox = new Map();
  for (const r of rows.filter((r) => r.mailboxPrincipal)) { const s = byMailbox.get(r.mailboxPrincipal) ?? new Set(); s.add(r.authorityPrincipal ?? null); byMailbox.set(r.mailboxPrincipal, s); }
  for (const [m, s] of byMailbox) if (s.size > 1) problems.push(`mailbox_principal_multiple_authorities:${m}`);
  return { ok: problems.length === 0, rows, problems };
}
