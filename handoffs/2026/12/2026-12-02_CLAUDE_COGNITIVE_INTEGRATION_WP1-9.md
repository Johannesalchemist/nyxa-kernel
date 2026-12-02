# Handoff — Cognitive Integration Program (ADR-0003), WP1–WP9 — 2026-12-02, Claude Code
Branch `agent/cognitive-integration`. P0 HOLD. WP10 ausgeschlossen. Kein Runtime-Write, keine Memory-Promotion, kein Mandat.

## Status je Arbeitspaket (Beleg)
| WP | Status | Beleg |
|---|---|---|
| WP1 Plan | FREIGEGEBEN (Owner) | decisions/ADR-0003 (+Revision 1) |
| WP2 Taxonomie (Mehrfachursachen, Unsicherheit, Re-Attribution, Erfolge) | umgesetzt, Review offen | loop/taxonomy.mjs, 6 Tests; Codex m-ccbbdc5f… QUEUED |
| WP3 Loop-Kern | umgesetzt | loop/loop.mjs; E2E-Test |
| WP3a Speicherkonsolidierung | umgesetzt (Format + Legacy-Import mit Original-Digests); Migration der Altbestände nicht durchgeführt | loop/store.mjs, Tests |
| WP4 Runtime-Read-Adapter | umgesetzt, an Live-Daten geprüft | runtimeAdapter.mjs, fixtures/recall-live-2026-12-02.json; Live-Fund: ältere Erfahrungen ohne `classification` |
| WP4a Self-Model-Reproduktion | Schema reproduziert, Forschungs-Selbstmodell (nicht produktiv) | loop/selfModel.mjs; Live-Read: nur autobiographical befüllt |
| WP5 Erwartung→Ergebnis→verzögerte Wirkung | umgesetzt | loop.mjs recordDecision/recordOutcome/linked |
| WP6 Unabhängige Evaluation | **BLOCKIERT** (zweite Modellfamilie, Red Team: Ari) | — |
| WP6a E2E-Test | grün (synthetische Sandbox) | loop.test.mjs |
| WP7 Kooperation | Prüfer umgesetzt, an Live-Mailbox geprüft | modules/cognition/cooperation/; Live-Fund: Worker sieht Branch nicht → Material inline |
| WP8 Mission Control | umgesetzt, reale Daten, DE/EN | mission-control/ (build.mjs, index.html, data.json) |
| WP9 selfx | Befund korrigiert: keine Duplikate; unverändert | research/selfx/HARNESS-LINEAGE.md |

## Tests
loop 13/13, cooperation 4/4, mission-control 2/2 (`node --test` je Verzeichnis).

## Blocker / offen
- WP6: Runner zweite Modellfamilie + Red Team (Ari).
- Codex-Reviews cip-review-1 (ohne Material, wird obsolet) und cip-review-2 (inline) QUEUED.
- Bekannte Schwäche: Taxonomie-Log (`record/reattribute`) und Store-Attributionen sind zwei Wege → in WP3a auf Store vereinheitlichen.
- Snapshots in mission-control/snapshots müssen nach jedem Live-Read neu erfasst werden (kein automatischer Pull).
