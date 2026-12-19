// Newsroom provenance for the audit log (runtime module, deployed as dist/toolbox/newsroomProvenanceV1.js).
// Returns a ConnectorEvidence object (shape accepted by server.extractEvidence) so the EXISTING audit path persists, per
// consultation: task_id, run provenance, input_sha256 and per participant request_id / actual_model / output_sha256 /
// status / timestamps. Never the prompt, the model output, headers or keys. Never throws (review finding H2).
// Accepted risk (review M3): input_sha256 is unsalted, so a reader of the audit can confirm a GUESSED short prompt.
import { createHash } from "node:crypto";
const sha = (s) => createHash("sha256").update(String(s)).digest("hex");
const ID = /^[A-Za-z0-9._:\/@+-]{1,64}$/;                                 // bounded, no separators/whitespace (review M7, L10)
const clean = (v) => (typeof v === "string" && ID.test(v) ? v : v === undefined || v === null ? "-" : "invalid");
const ISO = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,9})?(Z|[+-]\d\d:\d\d)$/; // strict (review H1: Date.parse accepts free text)
const ts = (v) => (typeof v === "string" && v.length <= 40 && ISO.test(v) ? v : "-");
const HEX = /^[0-9a-f]{64}$/;
export function newsroomEvidence(result, input, provenance) {
  try {
    const contributions = (Array.isArray(result?.contributions) ? result.contributions : []).slice(0, 5).filter((c) => c && typeof c === "object");
    const participants = (Array.isArray(input?.participants) ? input.participants : []).slice(0, 5);
    const ok = contributions.filter((c) => c.status === "ok").length;
    const obs = [
      `newsroom task_id=${clean(result?.task_id)} prov_task=${clean(provenance?.taskId)} prov_run=${clean(provenance?.runId)} requested_by=${clean(provenance?.requestingIdentity)}`,
      `input_sha256=${typeof input?.prompt === "string" ? sha(input.prompt) : "-"} modality=${clean(input?.modality)} participants=${participants.map(clean).join(",")}`,
      ...contributions.map((c) => `participant=${clean(c.participant)} status=${clean(c.status)} requested_model=${clean(c.requested_model)} actual_model=${clean(c.actual_model)} request_id=${clean(c.request_id)} output_sha256=${HEX.test(c.output_sha256 ?? "") ? c.output_sha256 : "-"} started_at=${ts(c.started_at)} completed_at=${ts(c.completed_at)}${c.error_code ? " error=" + clean(c.error_code) : ""}`)
    ];
    // Only status/trust values the audit already stores (SUPPORTED, UNVERIFIED_SOURCE): "SUPPORTED" means the provenance record
    // itself is complete; the consultation outcome is an observation (re-review M1/M2/L4). Trust stays UNVERIFIED (provider/caller data).
    obs.push(`consult_outcome=${ok === 0 ? "FAILED" : ok < contributions.length ? "PARTIAL" : "OK"} ok=${ok}/${contributions.length}`);
    return { claim: "Newsroom consultation provenance recorded (hashes and identifiers only; no prompt, no output).",
      implementation: "nyxa_newsroom_consult/newsroomProvenanceV1", status: "SUPPORTED", trust: "UNVERIFIED_SOURCE", observations: obs };
  } catch {
    return { claim: "Newsroom consultation provenance unavailable.", implementation: "nyxa_newsroom_consult/newsroomProvenanceV1", status: "SUPPORTED", trust: "UNVERIFIED_SOURCE", observations: ["provenance_error"] };
  }
}
