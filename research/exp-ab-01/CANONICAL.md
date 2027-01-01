# exp-ab-01: canonical raw record (exp-ab-01-raw-v1)

One record per model contribution (6 runs x 3 participants = 18). Copy values **verbatim** from the
`nyxa_newsroom_consult` tool result (`result.newsroom.contributions[i]`); never from a summary.

```json
{"schema":"exp-ab-01-raw-v1","run":"A-1","participant":"openai","status":"ok","requested_model":"...","actual_model":"...",
 "request_id":"...","started_at":"...","completed_at":"...","output_sha256":"...","output":"<exact output string>"}
```

Persistence (authorised, no new service): each record via `nyxa_propose_action`
- action `nyxa_memory_store_candidate`, target `memory:/candidate`, scope `memory:/`
- provenance `{taskId: "exp-ab-01", runId: "raw-<run>-<participant>", requestingIdentity: "chatgpt"}`
- payload `{content: <the record as compact JSON string>, candidate_type: "observation", source: "agent", scope: "project",
  purpose: "exp-ab-01 raw newsroom record <run>/<participant>", confidence: 1, importance: 0.5}`
- content limit 4000 characters: if a record is longer, store it with `"output":"<TRUNCATED>"` and say so (it then cannot be verified).

Verification (experimenter): a read-only admin export collects exactly the records with `"schema":"exp-ab-01-raw-v1"` from the
tunnel's candidate store; `ingest_raw.mjs` checks sha256(output) == output_sha256, completeness (18) and metadata, then runs
`evaluate.mjs`. Provenance limit: the records are relayed by ChatGPT; the hash shows text/hash consistency, not independent origin.

## Claim contract (WP1, fixes the HELD / epistemic_insufficiency of 2026-11-30)
E0 derives evidence strength only from the claim tags (FACT 1.0, EXTERNAL_EVIDENCE 0.9, MEMORY 0.6, MODEL_OUTPUT/CLAIM 0.4) and
compares it with 1 - uncertainty. Storing a record asserts an **observation**, not the truth of the model's answer:
```json
"claims": [{"tag": "FACT",
  "statement": "Observed tool result: nyxa_newsroom_consult task <newsroom task_id> participant <p> returned an output with sha256 <output_sha256> (record of the response, not of its correctness)",
  "source": "nyxa_newsroom_consult task_id=<newsroom task_id> request_id=<request_id>"}],
"uncertainty": 0.1
```
The record itself keeps the content classified as model output (`candidate_type: "observation"`); no confidence is inflated: the
claim is exactly what the caller observed. Do not tag the record MODEL_OUTPUT/CLAIM (that claims the answer, evidence 0.4 -> HELD).
Tunnel store (for the export): `/opt/nyxa-governed-memory-mcp-runtime/data-tunnel-v2` (corrected; not `data`).
After the evidence pipeline is deployed, new consultations are captured by the server itself; this relay procedure is only for
the historical exp-ab-01 records and the uncaptured run T1-A-1 of exp-ab-02.
