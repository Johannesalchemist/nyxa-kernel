// INV-MAILBOX-01: drift preflight. Pure evaluation + a thin runner with injected IO (no new rights: it only uses the already-authorised
// read paths nyxa.agent.inbox {query:{contract:true}} and the registry manifest from toolbox.list). Runs before the first mailbox action of a
// session and inside the deployment pipeline. It never decides governance outcomes; it only says whether the runtime matches the registered release.

/** Which mailbox features the live generation supports, from its served states. */
const FEATURES = [["ack", "ACKNOWLEDGED"], ["superseded", "SUPERSEDED"]];

export function evaluatePreflight({ manifest, contractResponse, registry }) {
  const findings = []; const add = (code, severity, detail) => findings.push({ code, severity, detail });
  const mb = registry?.components?.find((c) => c.id === "mailbox"); const live = mb?.files?.[0];
  const gen = live ? manifest.lineage.find((g) => g.sha256 === live.sha256) : undefined;
  const target = manifest.files[0];
  if (!live) add("registry_mailbox_missing", "block", "registry has no mailbox component");
  else if (live.sha256 === target.sha256) { /* artifact equals the registered release */ }
  else if (gen?.patched_from) add("runtime_patched_generation", "warn", { live_commit: gen.commit, target_commit: manifest.source_commit, live_sha256: live.sha256, change: gen.change, patched_by: gen.patched_by });
  else if (gen) add("runtime_older_generation", "warn", { live_commit: gen.commit, target_commit: manifest.source_commit, live_sha256: live.sha256 });
  else add("runtime_artifact_unknown", "block", { live_sha256: live.sha256, note: "hash is in no known generation of the module" });
  const err = contractResponse?.error;
  if (err) add("contract_not_served", err.code === "query_invalid" ? "warn" : "block", { code: err.code, note: "runtime predates the self-describing contract (90bdf31) or the read failed" });
  else if (contractResponse?.contract_sha256 !== manifest.contract_sha256) add("contract_sha_mismatch", "block", { served: contractResponse?.contract_sha256, expected: manifest.contract_sha256 });
  const servedStates = new Set(err ? (gen?.states ?? []) : Object.keys(contractResponse?.contract?.transition?.states ?? {}).concat(Object.values(contractResponse?.contract?.transition?.states ?? {}).flat()));
  const gated = !err && contractResponse?.runtime?.v2_states_enabled === false;   // deployed but switched off by the migration gate
  const features = Object.fromEntries(FEATURES.map(([k, st]) => [k, servedStates.has(st) && !gated]));
  for (const [k, st] of FEATURES) if (manifest.states.includes(st) && !features[k]) add(gated ? "v2_states_not_enabled" : "state_unknown_to_runtime", "feature", { state: st, note: gated ? "deployed but off until the operator enable step (rollback boundary)" : "transitions to this state will be refused by the runtime" });
  const blocking = findings.some((f) => f.severity === "block");
  return { status: findings.length ? (blocking ? "DRIFT_BLOCKING" : "DRIFT") : "OK", base_ok: !blocking, features, findings, registry_epoch: registry?.epoch ?? null, live_commit: gen?.commit ?? null, target_commit: manifest.source_commit };
}

/** call(name, input) -> the tool result data (injected: toolbox_execute / toolbox_list). */
export async function runPreflight({ call, manifest }) {
  const [c, r] = await Promise.all([call("nyxa.agent.inbox", { query: { contract: true } }), call("toolbox.list", {})]);
  return evaluatePreflight({ manifest, contractResponse: c?.data?.result ?? c?.result ?? c, registry: r?.data?.registry ?? r?.registry ?? r });
}

/** Gate a feature use locally: base (send, readback, ACCEPTED..VERIFIED) needs base_ok; v2 states need their feature flag. */
export function allow(verdict, feature = "base") {
  if (!verdict.base_ok) return { ok: false, reason: "preflight_blocking_drift" };
  if (feature !== "base" && verdict.features[feature] !== true) return { ok: false, reason: "feature_not_deployed:" + feature };
  return { ok: true };
}

/** Separates the refusal classes that all surface as the same C5 ESCALATE. Needs only the served contract and a fresh read of the message. */
export function diagnoseRefusal({ payload, message, contract, runtime }) {
  const T = contract?.transition; if (!T) return { class: "contract_unavailable", hint: "run the preflight; the runtime may predate the served contract" };
  const known = new Set(Object.keys(T.states).concat(Object.values(T.states).flat()));
  if (!known.has(payload.state)) return { class: "state_unknown_to_runtime", hint: `state ${payload.state} is not in the served contract` };
  if (["ACKNOWLEDGED", "SUPERSEDED"].includes(payload.state) && runtime?.v2_states_enabled === false) return { class: "v2_states_not_enabled", hint: "deployed but switched off (rollback boundary); needs the separate operator enable step" };
  if (!message) return { class: "message_not_visible", hint: "message not readable by this principal" };
  if (!payload.expected_head_sha256) return { class: "head_missing" };
  if (payload.expected_head_sha256 !== message.head_sha256) return { class: "head_stale_or_truncated", hint: "pass the full 64-hex head from the latest read" };
  const allowedStates = T.who?.[message.role] ?? []; if (!allowedStates.includes(payload.state)) return { class: "not_permitted_for_role", hint: `${message.role} may set ${allowedStates.join(",")}` };
  if (!(T.states[message.state] ?? []).includes(payload.state)) return { class: "transition_not_allowed_from_state", hint: `${message.state} -> ${payload.state}` };
  return { class: "other_or_effect_radius_unknown", hint: "inputs look valid; compare note/result/superseded_by requirements and the rate limit" };
}
