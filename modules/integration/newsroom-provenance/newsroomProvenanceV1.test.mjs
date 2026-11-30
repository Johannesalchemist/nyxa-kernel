import test from "node:test"; import assert from "node:assert/strict"; import { createHash } from "node:crypto";
import { newsroomEvidence } from "./newsroomProvenanceV1.mjs";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const prompt = "SECRET-PROMPT-CONTENT do not log"; const out = "MODEL OUTPUT TEXT";
const result = { task_id: "f7a22302-d2b0-4048-b5e3-1a0d7a6b81e0", contributions: [
  { participant: "openai", status: "ok", requested_model: "openai/x", actual_model: "openai/x", request_id: "gen-123", output: out, output_sha256: sha(out), started_at: "2026-11-30T10:00:00Z", completed_at: "2026-11-30T10:00:02Z" },
  { participant: "kimi", status: "failed", requested_model: "moonshotai/k", request_id: "r2", error_code: "openrouter_empty_response", started_at: "2026-11-30T10:00:00Z", completed_at: "2026-11-30T10:00:01Z" }] };
const ev = newsroomEvidence(result, { prompt, modality: "text", participants: ["openai", "kimi"] }, { taskId: "exp-ab-01", runId: "A-1", requestingIdentity: "chatgpt" });
test("accepted by the audit's evidence shape", () => { for (const k of ["claim", "implementation", "status", "trust"]) assert.equal(typeof ev[k], "string"); assert.ok(Array.isArray(ev.observations)); });
test("records ids, models, hashes, timestamps, task and input hash", () => {
  const all = ev.observations.join("\n");
  for (const s of ["task_id=f7a22302-d2b0-4048-b5e3-1a0d7a6b81e0", "run=exp-ab-01/A-1", `input_sha256=${sha(prompt)}`, "actual_model=openai/x", "request_id=gen-123", `output_sha256=${sha(out)}`, "error=openrouter_empty_response", "completed_at=2026-11-30T10:00:02Z"]) assert.ok(all.includes(s), s);
});
test("never contains prompt or output text", () => { const all = JSON.stringify(ev); assert.ok(!all.includes("SECRET-PROMPT")); assert.ok(!all.includes(out)); });
test("hostile values are neutralised (no injection of extra fields/lines)", () => {
  const e = newsroomEvidence({ task_id: "x\nAuthorization: Bearer sk-abc", contributions: [{ participant: "openai", status: "ok", request_id: "a b c", output_sha256: "zz", started_at: "nope" }] }, { prompt: "p", participants: ["openai"] }, {});
  const all = e.observations.join("\n"); assert.ok(!all.includes("Bearer")); assert.ok(all.includes("request_id=invalid")); assert.ok(all.includes("output_sha256=-")); assert.ok(all.includes("started_at=-"));
  assert.equal(e.observations.length, 3);
});
test("bounded: at most 5 contributions", () => { assert.equal(newsroomEvidence({ contributions: Array(9).fill({ participant: "qwen" }) }, {}, {}).observations.length, 7); });
