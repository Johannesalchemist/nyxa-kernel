// Newsroom provenance for the audit log (runtime module, deployed as dist/toolbox/newsroomProvenanceV1.js).
// Returns a ConnectorEvidence object (shape accepted by server.extractEvidence) so the EXISTING audit path persists, per
// consultation: task_id, run provenance, input_sha256 and per participant request_id / actual_model / output_sha256 /
// status / timestamps. It never includes the prompt, the model output, headers or keys.
import { createHash } from "node:crypto";
const sha = (s) => createHash("sha256").update(String(s)).digest("hex");
const ID = /^[A-Za-z0-9._:\/@+-]{1,200}$/;
const clean = (v) => (typeof v === "string" && ID.test(v) ? v : v === undefined || v === null ? "-" : "invalid");
const ts = (v) => (typeof v === "string" && Number.isFinite(Date.parse(v)) ? v : "-");
export function newsroomEvidence(result, input, provenance) {
  const contributions = Array.isArray(result?.contributions) ? result.contributions.slice(0, 5) : [];
  const obs = [
    `newsroom task_id=${clean(result?.task_id)} run=${clean(provenance?.taskId)}/${clean(provenance?.runId)} requested_by=${clean(provenance?.requestingIdentity)}`,
    `input_sha256=${sha(input?.prompt ?? "")} modality=${clean(input?.modality)} participants=${(input?.participants ?? []).map(clean).join(",")}`,
    ...contributions.map((c) => `participant=${clean(c.participant)} status=${clean(c.status)} requested_model=${clean(c.requested_model)} actual_model=${clean(c.actual_model)} request_id=${clean(c.request_id)} output_sha256=${/^[0-9a-f]{64}$/.test(c.output_sha256 ?? "") ? c.output_sha256 : "-"} started_at=${ts(c.started_at)} completed_at=${ts(c.completed_at)}${c.error_code ? " error=" + clean(c.error_code) : ""}`)
  ];
  return { claim: "Newsroom consultation provenance recorded (hashes and identifiers only; no prompt, no output).",
    implementation: "nyxa_newsroom_consult/newsroomProvenanceV1", status: "SUPPORTED", trust: "VERIFIED_SOURCE", gamma: "SUPPORTED", observations: obs };
}
