// Pure validators mirroring the live runtime write contracts (contracts.json). Read-only; used by tests and by Ari as preflight.
import fs from "node:fs";
export const CONTRACTS = JSON.parse(fs.readFileSync(new URL("./contracts.json", import.meta.url), "utf8"));
const ID = /^[A-Za-z0-9._:-]{1,96}$/;
const TAGS = CONTRACTS.proposal.claims.item.tag;
export function checkProposal(p) {
  const C = CONTRACTS.proposal, err = [];
  for (const k of C.required) if (p?.[k] === undefined) err.push(`missing:${k}`);
  for (const k of Object.keys(p ?? {})) if (![...C.required, ...C.optional].includes(k)) err.push(`unknown:${k}`);
  if (!Array.isArray(p?.claims) || !p.claims.length) err.push("claims_required_for_provenance");
  else for (const c of p.claims) { if (!TAGS.includes(c.tag) || !c.statement || !c.source || Object.keys(c).some((k) => !["tag", "statement", "source", "asOf"].includes(k))) err.push("claim_invalid"); }
  if (!(p?.uncertainty >= 0 && p?.uncertainty <= 1)) err.push("uncertainty_range");
  const pv = p?.provenance ?? {}; if (Object.keys(pv).sort().join() !== "requestingIdentity,runId,taskId") err.push("provenance_invalid");
  const A = CONTRACTS.actions[p?.action];
  if (A && p.requestedCapabilityClass !== A.capabilityClass) err.push(`capability_class_expected:${A.capabilityClass}`);
  if (p?.action === "nyxa_apply_patch") err.push(...checkPatch(p.target, p.payload?.patch));
  if (p?.action === "nyxa_agent_message_send") err.push(...checkSend(p.payload));
  if (p?.action === "nyxa_agent_message_transition") err.push(...checkTransition(p.payload));
  return err;
}
export function checkPatch(target, patch) {
  const m = /^([a-z0-9-]+):\/(.+)$/.exec(target ?? ""); if (!m || m[2].split("/").some((s) => !s || s === "." || s === "..")) return ["patch_noncanonical_target"];
  const rel = m[2], err = [];
  if (typeof patch !== "string") return ["patch_missing"];
  const d = [...patch.matchAll(/^diff --git a\/(.+) b\/(.+)$/gm)], o = [...patch.matchAll(/^--- (.+)$/gm)], n = [...patch.matchAll(/^\+\+\+ (.+)$/gm)];
  if (d.length !== 1 || o.length !== 1 || n.length !== 1) return ["patch_scope_invalid"];
  if (d[0][1] !== rel || d[0][2] !== rel || !(o[0][1] === `a/${rel}` || o[0][1] === "/dev/null") || n[0][1] !== `b/${rel}`) err.push("patch_target_mismatch");
  if (/^(?:rename from|rename to|deleted file mode|GIT binary patch|Binary files )/m.test(patch)) err.push("patch_operation_denied");
  if (/[ \t]$/m.test(patch.split("\n").filter((l) => /^[+-](?![+-])/.test(l)).join("\n"))) err.push("whitespace_error");
  if (!patch.endsWith("\n")) err.push("patch_missing_final_newline");
  return err;
}
export function checkSend(p) {
  const err = [], keys = ["to", "task_id", "correlation_id", "kind", "body", "reply_to"];
  if (!p || typeof p !== "object") return ["payload_invalid"];
  if (Object.keys(p).some((k) => !keys.includes(k))) err.push("payload_unknown_keys");
  for (const k of ["task_id", "correlation_id"]) if (!ID.test(p[k] ?? "")) err.push(`${k}_invalid`);
  if (!["request", "notice"].includes(p.kind)) err.push("kind_invalid");
  if (typeof p.body !== "string" || !p.body.length || Buffer.byteLength(JSON.stringify(p.body)) > 16000) err.push("body_invalid");
  if (p.reply_to !== undefined && !/^m-[0-9a-f]{32}$/.test(p.reply_to)) err.push("reply_to_invalid");
  return err;
}
export function checkTransition(p) {
  const err = [];
  if (!p || Object.keys(p).some((k) => !["message_id", "state", "note", "result", "expected_head_sha256"].includes(k))) return ["payload_invalid"];
  if (!/^m-[0-9a-f]{32}$/.test(p.message_id ?? "")) err.push("message_id_invalid");
  if (!/^[0-9a-f]{64}$/.test(p.expected_head_sha256 ?? "")) err.push("expected_head_required");
  if (!["ACCEPTED", "RUNNING", "BLOCKED", "COMPLETED", "VERIFIED", "DECLINED", "CANCELLED"].includes(p.state)) err.push("state_invalid");
  if (p.state === "COMPLETED" && !p.result) err.push("result_required");
  if (["BLOCKED", "DECLINED", "CANCELLED"].includes(p.state) && !p.note) err.push("note_required");
  return err;
}
/** Builds the canary forward/inverse patch pair for a probe nonce. */
export function canaryPatches(from, to, rel = "authority-v1/mandate-canary.txt") {
  const mk = (a, b) => `diff --git a/${rel} b/${rel}\n--- a/${rel}\n+++ b/${rel}\n@@ -1 +1 @@\n-${a}\n+${b}\n`;
  return { forward: mk(from, to), inverse: mk(to, from) };
}
