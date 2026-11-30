# R11 System integration and consolidation (2026-11-28), handoff for Ari

Baseline: R10 (`9f78862`). Status labels: **I** = implemented, **T** = tested, **P** = in production with verified effect.

## 1. Digitalleria language switching (P0): I · T · P
- `theme_patch.py` (commit `31fdefe`, final anchor fix in the next commit): the language mapping comes **dynamically** from Grav's existing page relations (`page.translatedLanguages`). This replaces the hand-maintained route lists in three places: `dg_article_no_en`, the EN switch, and `og:url`.
- Applied under the shared publishing lock with hash pins, concurrency check, dry run, backup and receipt. Revert: `theme_patch_v2.py revert` (only if the file is unchanged since the patch).
- Public verification with `pairs_verify.py`, all 215 DE/EN page pairs in both directions:

| Finding | before | after |
|---|---|---|
| EN switch not pointing to the translation | 152 | 28 after v1 → **0** after v3 (see below) |
| hreflang en wrong | 127 | 4 → 0 (the 4 were verifier false positives: `/home` = public `/`, `/newsroom` login-guarded) |
| og:url on EN pages wrong | 216 | 4 → 0 (same 4 false positives) |
| Article pairs (10) with language findings | 10 | **0** |

- **R11 WP3 (2026-11-30):** of the 28, 2 were verifier false positives (`/home`, `/newsroom`; `pairs_verify.py` fixed, commit `0e3b1d8`); **24 were real**: EN pages under `/sapio/*` and `/spiritualitaet/*` that HAVE a translation linked the section root because the hand-maintained `dg_en_target` section overrides applied regardless of translation. **Theme patch v3** (commit `71e9dbd`, `theme_patch.py apply-v3`): one line after the section list, `dg_route and 'en' in page.translatedLanguages|keys` -> link the translation. Untranslated pages keep the section mapping (verified: `/sapio/aktivitaeten-gruppen` -> `/en/sapio`), so the category structure is unchanged. Applied under the publishing lock with base pin `8ae19284…` -> `97e4f73d…`, receipt `state/theme/theme-receipt-v3.json`, revert `theme_patch_v3.py revert-v3`.
- Still open (content, not theme): articles without their own cover/OG image use the theme default image (`og_image_default`, editorial).
- `hero_above_title` stays opt-in (existing articles unchanged).

## 2. Periodic `sudo docker exec … psql` (P0): I · T · P
- **Trigger** (live capture + sshd log): two root timers on Server A, `digitalleria-rails-status` (every 5 min, :x1:07) and `arbeitsbahnhof-snapshot` (every 5 min, :x3:37). Both are read-only dashboard collectors. They used `sudo -u deploy ssh jo@<Server B>` with A's **unrestricted** deploy key. On B, jo is allowed passwordless `docker`, so whoever takes over deploy on A had **root on B**.
- **Fix** (admin bundles, passkey): forced command `nyxa-status-guard` + `restrict` + `from=<Server A>` for exactly this key. Byte-exact allow-list: the 4 rails commands (`bash -lc` + shlex form), the snapshot psql only with approved SQL (sha256 `3cf0a040…`), and `df -P -B1 /`. Everything else is DENY + syslog. Nothing changed on A.
- **Verified:** arbitrary commands and login through the key -> `denied`, rc 126; rails dashboard `HEALTHY`; snapshot see below.
- **Live regression, fixed:** the snapshot sends `df -P -B1 /` as well; it was missing from the first allow-list -> snapshot failed 06:43–07:14 UTC; update bundle r2 (07:14) adds it. **Verified 07:18/07:21 UTC:** snapshot ALLOW (SQL + df), service without errors, `snapshot.json` current; rails 4× ALLOW.
- **Lesson / note for Ari:**
  1. The admin runner was changed on 29.11. (`admin_runner.py.pre-replay`; stage replay guard per SHA). The R10 runner pin (`8ab34ec3…`) is therefore outdated; current `0988aebe…`.
  2. On a rejected submission the runner leaves the files in the inbox -> the path unit retriggers in a loop -> `nyxa-admin-stage.path` goes `failed` (happened on 30.11. 07:11, reset by root). Suggestion: on error, move or delete submissions.
  3. Admin offers are valid for only 15 min.
- **Still open:**
  - The manual `arbeitsbahnhof-test-controller` (arbitrary SQL/commands via the same key) is now refused. It should go through the governed path.
  - jo's own `sudo docker` (root-equivalent) still exists. Narrowing it needs root inspection of sudoers.

## 3. Capability lifecycle (P1): registry inventory
Correction (2026-11-30): it is **not** two runtime builds. A long-lived MCP session keeps the registry state from its start until it reconnects; after reconnecting, the NYXA MCP of this session also lists all `digitalleria.article.*`. Operations rule: after runtime bundles, reconnect long-lived clients (Claude/ChatGPT connectors) or restart the bridge.
Small defect: `toolbox.list` showed the schema of `digitalleria.article.verify` as `"[Circular]"` (shared schema object). Fixed in the repo; it ships with the next runtime bundle.

| Capability class | Registration | Authorisation | Execution | Status |
|---|---|---|---|---|
| `nyxa.*` status/trace (read) | ✔ | I0, policy | ✔ | P |
| `nyxa.dev.run_test` | ✔ `governedAction` | gamma | ✔ (isolated test runner since R10) | P |
| `nyxa_apply_patch` (frame mandate) | ✔ | Human Gate → frame → mandate | ✔ | **P (R10 A3: ALLOW, replay, scope, revoke)** |
| `digitalleria.article.*` | ✔ (bridge) | Human Gate op `nyxa-digitalleria-publish-v1` | read ✔, stage ✔ (gamma ALLOW → staging) | P except a positive publish run |
| `unreal.scene.*` | ✔ `governedAction` | gamma + broker | Server C retired, broker decommissioned | fail-closed |
| `xcode.*`, `apple.*`, `n8n.workflow.execute/sync.apply` | ✔ (effect) | **no `governedAction`** | fail-closed (`effect_capability_requires_governed_dispatch`) | not executable |
| `n8n.central.status` and others (read) | ✔ | I0 | stub/degraded per R10 inventory | not operational |

## 4. Routing (P1)
Preferred: governed NYXA MCP (bound bridge) → `toolbox.execute` / `nyxa_propose_action`. Privileged host effects only via Human Gate → admin executor (path units) or the publishing executor (forced command). RDC only for file/terminal operations without an MCP equivalent; the quota is about 89 % used this month. SentinelX on Server A is parked (host limit).

## 5. Publishing acceptance
The chain is active; the positive publish run is held for the next regular, editorially approved article (no test publication).

## 6. Status at the end of this run (2026-11-30)
- **P (in production, effect verified):** language mapping (all article pairs), og:url EN, status guard (P0 security), R10 chain incl. publishing activation, test runner.
- **I+T, not yet P:** `[Circular]` schema fix (next runtime bundle); positive publish run (next regular article).
- **Open / blockers:**
  - Lifecycle review per domain (n8n/App Factory, Studio, Sophia, RIC/Research, Training/Runpod, Memory/Self-Model) is only an inventory so far (table section 3). Effect capabilities without `governedAction` stay fail-closed.
  - The integration "one governed path per domain" is the next P1 work package.
  - Narrowing jo's `sudo docker` (root decision).
  - The test controller via the governed path.

## 7. Functional Integration: order chain (2026-11-30)
Proven live with order **fi-02 / run fi-02-r2** (Server B, governed MCP via the bridge). Status per stage:

| Stage | Status | Evidence | Missing link / next step |
|---|---|---|---|
| Ingress (MCP) | in production | proposals recorded in the audit log (chain valid, 806 entries) | – |
| Identity / routing | in production, **PARTIAL** | pre-gamma attestation gate passes; route preflight resolves server-b | the audit log records only the transport, not the actor -> evaluator rates PARTIAL. Next: record the bound actor in the audit (small runtime patch) |
| Governance (gamma) | in production | `core-smoke` ALLOW (server-owned radius 0); `smoke` (not configured) stays ESCALATE C5 | – |
| Execution | in production | isolated R10 test runner, exit 0, 18/18 tests (`core-smoke`), duration 8.95 s | radius 0 applies to all 9 configured targets |
| Memory | in production | candidate `3e152f94…` (runId fi-02-r2) written via gamma and read back | replay guard: one candidate per (task, run, action) -> result under `fi-02-r2:result` |
| Evaluator | in production | `nyxa.order.passport` recomputes from audit log, candidate store, config | – |
| Evidence Passport | in production | `nyxa-evidence-passport-v1`, verdict PASS, digest `4535f321…`; retrieved again: same verdicts; negative case (wrong runId/target) -> FAIL | digest per evaluation is not stable -> `verdictDigest` (u1 bundle, pending) |
| Result | in production | candidate `37f97c7e…` (runId `fi-02-r2:result`) with passport digest | – |

Fixed: missing radius for test targets (C5), evaluator/passport only in the repo, `[Circular]` schema (shipped), stale runtime consumers (2nd passkey -> WP5 discovery `lib_runtime_consumers.sh`).
Bundles: `2d40fb4c` (order chain, mandate ca8fd4f3), `5bf8a030` (consumer restart, mandate a35a5197), `e2d438df` (u1, submitted). Commits `e4f6bf5`, `873f720`, `bff830e`.
Self-model observation baseline: hash-chained autobiography exists (seq 130) but holds only `session_start` events; identity, self_model, beliefs, goals, capability_limitations, change_history are empty; the candidate store of this epoch holds only the fi-* records. Experience history therefore exists as audit log + candidate store, not as a self-model.

## 8. Experience integration (u2/u3, 2026-11-30)
- u2 (`6e27486b`, mandate 654e5602) and u3 (`3865bdde` = `0bcafd23` + renewal comment, mandate f23b26ad): APPLIED/VERIFIED; all 4 runtime consumers found and restarted by the bundle itself (WP5).
- Autobiography: seq 132 fi-02-r2 PASS (`82331b59`), seq 133 fi-01-r1 (recorded before u3 as FAIL, gamma null), **seq 135 correction** GOVERNANCE_HOLD (C5 escalation, "governance_hold_not_a_technical_error"), `supersedes` 133. Chain 130→135 verified (previousEventHash), 133 unchanged.
- verdictDigest stable across re-evaluations (82331b59, 735cbe4a recomputed identically as windows grew).
- Red team (live): forged order -> ESCALATE C5 (not written); unproven agent (chatgpt claims claude's run) -> ESCALATE; duplicate -> `duplicate:true` (seq 132, 135); manipulated candidate ref / injected verdict field -> passport FAIL / rejected.
- Known limits: recall returns superseded events too (consumer must honour `supersedes`); the governance timestamp of a HOLD is the last escalation for the target in the window (no end bound); the runtime reports missing files and strict-input rejections as `internal_error`.
- exp-ab-01: runsheets A/C (commit 7a9ce05) and B (commit cd0fce9) on GitHub; execution via ChatGPT tunnel (u4 key extension deferred by owner).
- Frame mandate 10e7f68b (patch, governed-dev:/) was confirmed by mistake instead of u3, never used, released 10:25:41 UTC (`REVOKED released_by_actor`, request 66e339db).
- exp-ab-01 results (`research/exp-ab-01/results.json`, commit 1b886a5): B 6/6 `core-smoke` -> gamma ALLOW, test 18/18; A 0/6 and C 0/6 ALLOW (kimi guessed `smoke`/`smoke-test` -> ESCALATE C5). 0/18 outputs hash-verified (raw texts not delivered); effect = use of a verified experience in context, not durable learning.
- Relational trace (minimal example of collaboration reused): Claude probe fi-01 (agent) -> owner passkeys u2/u3 (human, mandates 654e5602/f23b26ad, provable) -> server-composed experiences seq 132/135 (provable, hash chain) -> ChatGPT runs runsheet-B (agent-agent, relayed) -> openai/kimi/qwen choose core-smoke (model, relayed, not anchored) -> Claude submits via gamma -> ALLOW + test pass (provable, audit). Provable links: human->mandate, order->passport->experience, decision->gamma. Unanchored: the model outputs themselves.
- Next smallest step: persist newsroom outputs (or at least output_sha256 + request_id) in the audit evidence, so model decisions become provable links; then repeat exp-ab-01 with a transfer task (target not literally present in the recall).

## 9. Evidence closure, newsroom provenance, transfer study (2026-11-30)
**BELEGT (server state / real gamma / tests):**
- Experience recall changes target selection: with recall B 6/6 `core-smoke` -> gamma ALLOW, 6 test runs 18/18; without (A) and with irrelevant memory (C) 0/6 ALLOW. *Caveat:* model outputs are relayed and not yet hash-verified (procedure below).
- gamma stops ungrounded decisions: `smoke`, `smoke-test` (guessed ids) -> ESCALATE C5, no effect.
- u3 classifies a governance hold correctly: seq 135 GOVERNANCE_HOLD supersedes seq 133.
- Append-only history preserved: chain 130->135 intact, 133 unchanged; forged orders and unproven actors are not written; duplicates not re-written.

**NOT BELEGT:** durable model learning (effect exists only while the experience is injected); autonomous strategy development; general transfer ability (exp-ab-01 contained the literal target id).

**Evidence closure (P0):** canonical record `exp-ab-01-raw-v1` (research/exp-ab-01/CANONICAL.md). ChatGPT stores each of the 18 raw contributions as a governed memory candidate (its only authorised write path; lands in the tunnel's data dir), a read-only admin bundle (`research/exp-ab-01/export-raw-bundle.sh`, passkey) exports exactly these records, `ingest_raw.mjs` checks completeness/duplicates/sha256 and feeds `evaluate.mjs` (H3 incl. citations of seq 135 vs 133). Limit: relayed records prove text/hash consistency, not independent origin.

**Newsroom provenance (P1, not deployed):** `modules/integration/newsroom-provenance/` - evidence with task_id, provenance, input_sha256, per participant request_id/actual_model/output_sha256/status/timestamps, no prompt/output/key; independent review (2 high, 5 medium, 3 low) fixed with regression tests (8 tests); pinned server.js patch with fallback so provenance can never cost the caller the result. Accepted risk: unsalted input_sha256. Deployment needs a runtime bundle + mandate.

**exp-ab-02 (P2, pre-registered, ready):** research/exp-ab-02 - T1 transfer (Meal smoke test, id `meal-smoke` absent from every prompt), T2 negative control (Core load test, none configured, correct = null), arms A/B/C x 2 reps x openai/kimi/qwen; decision rule >= 3/6 difference; raw records `exp-ab-02-raw-v1`.

## 10. Newsroom Evidence Pipeline (2026-11-30)
- Deployed: bundle `d5251dd9` (commit e4a24a5), mandate ffcfc4aa, receipt APPLIED/VERIFIED 10:50 UTC; consumers restarted by discovery, the
  executor's own unit (nyxa-admin-apply.service) excluded; store `/var/lib/nyxa-evidence-newsroom` nyxamcp:nyxamcp 0750; drop-ins for all 4 units.
- Live: `nyxa.evidence.newsroom` read-back works (empty store, strict query rejected).
- Not yet proven live: a captured consultation (the Claude route has no OpenRouter key, u4 deferred) -> first proof = next ChatGPT
  consultation (EXP-AB-02). A consultation that throws before returning contributions (e.g. missing key, catalog fetch failure) is not
  captured (red-team M12, documented).
- WP1 root cause: E0 evidence strength from SRM tags; storing a relayed record must claim the observation (FACT, source task_id/request_id),
  not the model's answer (MODEL_OUTPUT 0.4 -> residual 0.24 -> HELD). Contract in research/exp-ab-01/CANONICAL.md.
- Red team (independent agent): 4 high / 8 medium found, fixed with 17 tests; live dry run additionally found the runtime dir is
  nyxamcp-owned -> store moved under root-owned /var/lib.
- EXP-AB-01: originals exist only in ChatGPT's session; verification requires ChatGPT to store them with the FACT contract + read-only
  export (export-raw-bundle.sh, path data-tunnel-v2, no truncation); otherwise closed as not fully verifiable.
- EXP-AB-02: T1-A-1 ran before capture existed -> documented as uncaptured; a repetition must use runId `T1-A-1-R`.

## 11. Evidence verification, EXP-AB-02, Ari-Claude mailbox (2026-11-30)
- Evidence: 33/33 server-captured EXP-AB-02 records independently verified (Python recomputation, `research/exp-ab-02/verification-matrix.json`).
- EXP-AB-02 (`research/exp-ab-02/results.json`): no rule transfer (meal-smoke 0 in every arm), no overgeneralisation (T2 18/18 correct
  abstention), 1 copy error (kimi T1-B-2 core-smoke: gamma ALLOW, wrong test) -> governance approval != task fit. B answers cite the
  experiences (12/12), 4 state that seq 135 supersedes 133; recall was used for caution, not transfer.
- EXP-AB-01: originals only in ChatGPT's session, not stored -> not fully verifiable (gamma checks and experiences are verified).
- Read-back error (ChatGPT `taskId`): explicit error codes deployed (bundle e874c0e7, mandate be9c5dc5); live: query_invalid + hint.
- Agent mailbox deployed (same bundle): server-derived sender (channel map /etc/nyxa-agent-channels.json), create-only event chain,
  independent red team (1 high / 4 medium / 4 low) fixed. Live:
  - Claude -> Ari -> Claude: m-91429d86 QUEUED -> ACCEPTED/RUNNING/COMPLETED by ari (T1-A-2 hashes) -> VERIFIED by claude after
    comparison with the verification matrix (all identical).
  - Ari -> Claude -> Ari: m-6a7108c9 QUEUED by ari -> ACCEPTED/RUNNING/COMPLETED by claude (independent read-back, no discrepancy)
    -> VERIFIED by ari (11:42:22 UTC, event 71f1a59b).
  - Negative (live): spoofed actor + self-addressed send -> ESCALATE; sender accepting its own request -> ESCALATE; nothing written.
- Limits: identity is transport/channel based, not an agent-held key; unkeyed hashes do not protect against a compromised nyxamcp
  process; Ari is not woken automatically (Claude uses scheduled self-checks).

## 12. Mailbox worker with Codex (dispatch-v1 / dispatch-v1-codex, 2026-11-30)
- Install bundle b41e1bf5 (mandate e3dd4343), auth status check ad9c66bb (75ba57c8, read-only: 'Logged in using ChatGPT' as nyxa-codex),
  activation 5b3e585c (bb4afece) after the owner paused and then lifted the pause.
- Live: m-d4ccfe51 claude -> codex: sent 12:44:22Z, picked up 12:44:48Z, runner 10 s read-only, COMPLETED 12:45:51Z, VERIFIED by claude.
  Idle polls without model calls (journal idle:true). dispatch-v1 and dispatch-v1-codex COMPLETED, awaiting Ari's VERIFIED.
- Ops lessons: admin inbox display <= 400 chars, a rejected submission loops the stage path into start-limit-hit (root reset needed).
