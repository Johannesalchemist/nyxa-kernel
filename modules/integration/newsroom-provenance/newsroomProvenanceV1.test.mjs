import test from "node:test"; import assert from "node:assert/strict"; import { createHash } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
import { newsroomEvidence } from "./newsroomProvenanceV1.mjs";
const sha = (s) => createHash("sha256").update(s).digest("hex");
const prompt = "SECRET-PROMPT-CONTENT do not log"; const out = "MODEL OUTPUT TEXT";
const ok = { participant: "openai", status: "ok", requested_model: "openai/x", actual_model: "openai/x", request_id: "gen-123", output: out, output_sha256: sha(out), started_at: "2026-11-30T10:00:00Z", completed_at: "2026-11-30T10:00:02.123Z" };
const failed = { participant: "kimi", status: "failed", requested_model: "moonshotai/k", request_id: "r2", error_code: "openrouter_empty_response", started_at: "2026-11-30T10:00:00Z", completed_at: "2026-11-30T10:00:01Z" };
const input = { prompt, modality: "text", participants: ["openai", "kimi"] }, prov = { taskId: "exp-ab-01", runId: "A-1", requestingIdentity: "chatgpt" };
const tmps = []; test.after(() => { for (const d of tmps) fs.rmSync(d, { recursive: true, force: true }); });
const ev = newsroomEvidence({ task_id: "f7a22302-d2b0-4048-b5e3-1a0d7a6b81e0", contributions: [ok, failed] }, input, prov);
test("accepted by the audit's evidence shape", () => { for (const k of ["claim", "implementation", "status", "trust"]) assert.equal(typeof ev[k], "string"); assert.ok(Array.isArray(ev.observations)); });
test("records ids, models, hashes, timestamps, task and input hash", () => {
  const all = ev.observations.join("\n");
  for (const s of ["task_id=f7a22302-d2b0-4048-b5e3-1a0d7a6b81e0", "prov_task=exp-ab-01", "prov_run=A-1", `input_sha256=${sha(prompt)}`, "actual_model=openai/x", "request_id=gen-123", `output_sha256=${sha(out)}`, "error=openrouter_empty_response", "completed_at=2026-11-30T10:00:02.123Z"]) assert.ok(all.includes(s), s);
});
test("never contains prompt or output text", () => { const all = JSON.stringify(ev); assert.ok(!all.includes("SECRET-PROMPT")); assert.ok(!all.includes(out)); });
test("H1 regression: Date.parse-acceptable free text in timestamps is rejected, size bounded", () => {
  const e = newsroomEvidence({ contributions: [{ ...ok, started_at: "(SECRET PROMPT\nAuthorization: Bearer sk-or-xyz) 2020-01-01", completed_at: "x".repeat(100000) + " 2020" }] }, input, prov);
  const all = e.observations.join("\n"); assert.ok(!all.includes("Bearer")); assert.ok(!all.includes("SECRET")); assert.ok(all.includes("started_at=-")); assert.ok(all.length < 2000);
});
test("hostile values are neutralised; long provider/caller values capped (M7)", () => {
  const e = newsroomEvidence({ task_id: "x\nAuthorization: Bearer sk-abc", contributions: [{ participant: "openai", status: "ok", request_id: "a b c", actual_model: "m".repeat(65), output_sha256: "zz" }] }, { prompt: "p", participants: ["openai"] }, { requestingIdentity: "sk-or-" + "a".repeat(80) });
  const all = e.observations.join("\n"); assert.ok(!all.includes("Bearer")); assert.ok(!all.includes("sk-or-aaaa")); assert.ok(all.includes("request_id=invalid")); assert.ok(all.includes("actual_model=invalid")); assert.ok(all.includes("output_sha256=-")); assert.equal(e.observations.length, 4);
});
test("H2 regression: never throws on malformed input (string participants, null contributions, null result)", () => {
  for (const [r, i] of [[{ contributions: [null, 5, ok] }, { prompt: "p", participants: "openai" }], [null, null], [{ contributions: "x" }, { prompt: 7 }]]) {
    const e = newsroomEvidence(r, i, undefined); assert.equal(typeof e.status, "string"); assert.ok(Array.isArray(e.observations));
  }
  assert.ok(newsroomEvidence({ contributions: [null, ok] }, { participants: "openai" }, {}).observations.some((o) => o.includes("request_id=gen-123")));
});
test("M5/M6: participants bounded, status derived from contributions, trust not overstated", () => {
  assert.equal(newsroomEvidence({ contributions: Array(9).fill(ok) }, { participants: Array(9).fill("openai") }, {}).observations[1].split(",").length, 5);
  const outc = (e) => e.observations.find((o) => o.startsWith("consult_outcome=")); assert.equal(outc(ev), "consult_outcome=PARTIAL ok=1/2");
  assert.equal(outc(newsroomEvidence({ contributions: [failed] }, input, prov)), "consult_outcome=FAILED ok=0/1");
  assert.equal(outc(newsroomEvidence({ contributions: [ok] }, input, prov)), "consult_outcome=OK ok=1/1");
  for (const e of [ev, newsroomEvidence(null, null, null)]) { assert.equal(e.status, "SUPPORTED"); assert.equal(e.trust, "UNVERIFIED_SOURCE"); assert.equal(e.gamma, undefined); }
});
test("patcher: pin, anchor exactly once, exact diff, envelope fallback compiles", () => {
  const here = path.dirname(new URL(import.meta.url).pathname), py = path.join(here, "install/newsroom_audit_patch.py");
  const OLD = "                const newsroomResult = await consultNewsroom(parseNewsroomInput(proposal.payload));\n                return buildControlRoomEnvelope(newsroomResult);\n";
  const wrap = (body) => `class S { async x(proposal) {\n        switch (1) {\n            case 1:\n${body}        }\n    }\n}\n`;
  const run = (src, pin) => { const d = fs.mkdtempSync(path.join(os.tmpdir(), "np-")); tmps.push(d); fs.writeFileSync(path.join(d, "server.js"), src);
    return { r: spawnSync("python3", ["-I", py, d, path.join(d, "o"), pin ?? sha(src)], { encoding: "utf8" }), d }; };
  const good = run(wrap(OLD)); assert.equal(good.r.status, 0, good.r.stderr); execFileSync("node", ["--check", path.join(good.d, "o/server.js")]);
  const outSrc = fs.readFileSync(path.join(good.d, "o/server.js"), "utf8"); assert.ok(outSrc.includes("catch {")); assert.ok(!outSrc.includes("return buildControlRoomEnvelope(newsroomResult);"));
  assert.notEqual(run(wrap(OLD), "0".repeat(64)).r.status, 0);                // wrong pin
  assert.notEqual(run(wrap("")).r.status, 0);                                    // anchor missing
  assert.notEqual(run(wrap(OLD + OLD)).r.status, 0);                             // anchor twice
  // name clash: another case in the same switch already declares newsroomInput/newsroomEnvelope -> block scope keeps it loadable
  const clash = run(wrap("                const newsroomInput = 1, newsroomEnvelope = 2;\n" + OLD)); assert.equal(clash.r.status, 0); execFileSync("node", ["--check", path.join(clash.d, "o/server.js")]);
  const same = fs.mkdtempSync(path.join(os.tmpdir(), "np-")); tmps.push(same); fs.writeFileSync(path.join(same, "server.js"), wrap(OLD));
  assert.notEqual(spawnSync("python3", ["-I", py, same, same, sha(wrap(OLD))]).status, 0);   // out == dist refused
});
