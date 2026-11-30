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
