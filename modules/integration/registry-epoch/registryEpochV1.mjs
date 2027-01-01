// WP5 Mission Control: registry epoch + capability/component versions (runtime module, deployed as dist/toolbox/registryEpochV1.js).
// Exposed through toolbox.list as `registry`. The epoch is a content hash over the capability set (name/version/risk/governedAction)
// and the sha256 of every component file, so it changes exactly when the served code or registry changes, and stays identical
// across restarts of identical code. process_started_at distinguishes restarts; a client holding an older epoch is a stale session.
import { createHash } from "node:crypto";
import fs from "node:fs";
const sha = (b) => createHash("sha256").update(b).digest("hex");
const canonical = (v) => Array.isArray(v) ? `[${v.map(canonical).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",")}}` : JSON.stringify(v ?? null);
const STARTED = new Date().toISOString();
const D = "/opt/nyxa-governed-memory-mcp-runtime/dist";
export const COMPONENTS = [
  { id: "runtime.server", kind: "core", files: [`${D}/server.js`] },
  { id: "runtime.registry", kind: "core", files: [`${D}/toolbox/registry.js`] },
  { id: "runtime.policy", kind: "core", files: [`${D}/policy/toolPolicy.js`] },
  { id: "order_passport", kind: "module", version: "1.0.0", files: [`${D}/toolbox/orderPassportV1.js`], capabilities: ["nyxa.order.passport"], actions: ["nyxa_run_test (server radius)"] },
  { id: "experience", kind: "module", version: "1.0.0", files: [`${D}/toolbox/orderPassportV1.js`], capabilities: ["nyxa.experience.recall"], actions: ["nyxa_experience_record"] },
  { id: "evidence", kind: "module", version: "1.0.0", files: [`${D}/toolbox/newsroomEvidenceStoreV1.js`], capabilities: ["nyxa.evidence.newsroom"], actions: ["nyxa_newsroom_consult (capture)"] },
  { id: "mailbox", kind: "module", version: "1.0.0", files: [`${D}/toolbox/agentMailboxV1.js`], capabilities: ["nyxa.agent.inbox"], actions: ["nyxa_agent_message_send", "nyxa_agent_message_transition"] },
  { id: "codex_worker", kind: "external_worker", version: "1.0.0", files: ["/opt/nyxa-mailbox-worker/workerCore.mjs", "/opt/nyxa-mailbox-worker/worker.mjs", "/opt/nyxa-mailbox-worker/runner.mjs"], principal: "codex" },
  { id: "channel_map", kind: "config", files: ["/etc/nyxa-agent-channels.json"] }];
function fileState(p, readFile) { try { const b = readFile(p); return { sha256: sha(b), bytes: b.length }; } catch (e) { return { missing: e?.code ?? "unreadable" }; } }
/** capabilities: toolbox.list() output. Never throws. */
export function registryManifest(capabilities, opts = {}) {
  try {
    const readFile = opts.readFile ?? ((p) => fs.readFileSync(p));
    const caps = (Array.isArray(capabilities) ? capabilities : []).map((c) => ({ name: c?.name ?? null, version: c?.version ?? null, risk: c?.risk ?? null, governedAction: c?.governedAction ?? null }))
      .sort((a, b) => String(a.name).localeCompare(String(b.name)));
    const components = COMPONENTS.map((c) => ({ id: c.id, kind: c.kind, version: c.version ?? null, ...(c.capabilities ? { capabilities: c.capabilities } : {}), ...(c.actions ? { actions: c.actions } : {}),
      ...(c.principal ? { principal: c.principal } : {}), files: c.files.map((f) => ({ path: f, ...fileState(f, readFile) })) }));
    const missingCaps = COMPONENTS.flatMap((c) => c.capabilities ?? []).filter((n) => !caps.some((x) => x.name === n));
    const basis = { capabilities: caps, components: components.map((c) => ({ id: c.id, version: c.version, files: c.files.map((f) => f.sha256 ?? `missing:${f.missing}`) })) };
    return { schema: "nyxa-registry-epoch-v1", epoch: sha(canonical(basis)).slice(0, 16), epoch_full: sha(canonical(basis)), generated_at: new Date(opts.now ?? Date.now()).toISOString(),
      process_started_at: opts.startedAt ?? STARTED, capability_count: caps.length, capabilities: caps, components,
      consistency: { missing_capabilities: missingCaps, missing_files: components.flatMap((c) => c.files.filter((f) => f.missing).map((f) => f.path)) },
      stale_session_rule: "a client whose cached epoch differs from a fresh toolbox.list epoch runs on an outdated registry and must reconnect" };
  } catch { return { schema: "nyxa-registry-epoch-v1", error: "manifest_unavailable" }; }
}
