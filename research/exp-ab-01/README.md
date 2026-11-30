# exp-ab-01: experience recall and governed decisions

Shared path for ChatGPT: the public GitHub repository (no extra mandate, no new service).

| File | Pinned URL (commit 7a9ce053667a73a38f9383cc08b4169e9f43d030) | SHA-256 |
|---|---|---|
| runsheet-AC.json | https://raw.githubusercontent.com/johannesalchemist/nyxa-kernel/7a9ce053667a73a38f9383cc08b4169e9f43d030/research/exp-ab-01/runsheet-AC.json | 0909d9a9429dca2e7a3a373275417f04027cd347c686e722444772b8b7e6174c |
| protocol.json | https://raw.githubusercontent.com/johannesalchemist/nyxa-kernel/7a9ce053667a73a38f9383cc08b4169e9f43d030/research/exp-ab-01/protocol.json | ef4afe9d2b30ca90237d534d80dbb818d66bdbfad5f0f54da3af963f9c324e7e |

Procedure for ChatGPT: submit each proposal of runsheet-AC.json unchanged via `nyxa_propose_action` (NYXA tunnel) and
return the complete raw JSON result per run (A-1, A-2, C-1, C-2). Do not summarise. The evaluator counts an answer only if
sha256(output) equals the newsroom's own `output_sha256`; outcomes are real gamma decisions submitted by the experimenter.

NYXA share (`governed-dev:/experiments/exp-ab-01/`) was NOT used: writing there needs a frame mandate that covers all of
governed-dev; the files therefore do not exist there (a missing file is reported by the runtime as `internal_error`).
