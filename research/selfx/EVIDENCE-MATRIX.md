# Deliverable 1 — Architecture Evidence Matrix (2026-12-02, repo branch ccr-05bf3d01-8z9z1d + live Server B read-backs)

| Component | Implementation | State | Data flow (producer → store → consumer) | Tests | Measured effect | Gap |
|---|---|---|---|---|---|---|
| Autobiography / experience events | `modules/integration/order-chain/orderPassportV1.mjs`, runtime `nyxa_experience_record`, `nyxa.experience.recall` | LIVE | Evidence Passport (server) → hash-chained autobiography → recall (agents) | 13 unit tests; live seq 132/135 incl. supersedes | none on task performance | only order-derived events; no learning loop consumes them |
| Cross-agent continuity adapter | `modules/cognition/continuity` (capture, consolidate, recallBundle, transferBundle) | EXPERIMENTAL (tested in isolation, not activated, M10) | hooks → candidate proposals → `memory:/candidate` → recallBundle | 7/7 incl. hook E2E | MCC-01 mechanism bench only | not activated; candidate store empty in production epoch |
| CandidateStore + promotion | runtime `nyxa_memory_store_candidate` / `nyxa_memory_promote_candidate` (human approval) | LIVE (empty) | proposal → gamma → candidate → owner promotion | runtime suite | none | no consolidated content |
| Strategy evolution | `modules/cognition/strategy-evolution` | EXPERIMENTAL | SRM experiences → strategy candidates via gamma | unit tests | synthetic only | not wired to runtime |
| Relational intelligence | `modules/cognition/epistemic-evolution/relationalIntelligence.mjs` | DRAFT | contributions → joint hypotheses → candidate | 4/4 | none | not wired |
| Self-model | runtime `nyxa_self_model_read` + write tools (I1/I2 via gamma) | LIVE (read) | gamma-governed writes → self-model store → read | runtime suite | none on prediction quality | no measured self-statistics, no prediction loop |
| Sophia evolution assistant | `modules/sophia/evolution-assistant` | EXPERIMENTAL | heartbeat → evolution cycle → proposals | e2e test | demo run 2026-11-27 | shadow test retired (consumed 2026-11-20) |
| Experience transfer studies | `research/exp-ab-01`, `exp-ab-02` | REPORTED | newsroom consult → server raw capture → evaluator | 33/33 evidence records verified | no transfer, no overgeneralisation (EXP-AB-02) | prior memory was irrelevant-by-design; no failure-history transfer tested |
| Calibration (metacognition) | `research/ce-01`, `ce-01b` | REPORTED | isolated sessions → signed scorecard | pre-registered | CE-01b: accuracy I 0.125 vs K 0.81; 1 over-claim | self-knowledge not persisted between runs |
| Evaluation harnesses | `research/scoring` (frozen scorer v2.1, provenance verifier), `research/adversarial-harness` | LIVE (research) | runs → scorer → signed results | answerScorer tests | validated v2.1 | task families differ from XMT/SM |
| Agent identities | mailbox channel map (ari/claude/codex), Authority frame-v2 actors | LIVE | server-derived principal per channel | mailbox 9 tests, live coop | live | two Claude instances share principal `claude` |
| Audit / evidence | runtime audit chain, admin receipts (STARTED/APPLIED), newsroom evidence store | LIVE | every effect → audit/receipt | integrity guard timer | live | — |

Conclusion for Q3: persistence, provenance and governance of experience are implemented and live; that stored experience
or a self-model improves later task performance is NOT yet demonstrated by any existing study (EXP-AB-02 found no transfer;
CE-01b measured calibration but did not persist it). XMT-01 and SM-01 test exactly this gap.
