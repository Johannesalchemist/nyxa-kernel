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

## Nachtrag Fortsetzung (2026-12-02, ~23:00 UTC)
Commits seit 1d72cf2: 94a749c, 186dc80, R2, 5963899, 10127fb (WP3a), R3-Ergebnis, Mission Control, 81ad9e9 (Theory of Self), 06d2800 (WP6-Auftrag).
Tests: loop 20/20, cooperation 4/4, mission-control 2/2.
Offen / blockiert:
- Codex-Reviews: cip-review-1/2/3 stehen QUEUED (Tagesbudget erschöpft, Reset 00:00 UTC). Ergebnisse einarbeiten und erneut prüfen lassen.
- Owner-Freigabe nötig: Repo-Snapshot (read-only) für den Codex-Runner auf Server B.
- Ari: Runner der zweiten Familie und Red-Team-Zellen (Mailbox m-20b4f9fa…).
- R3-Lücke: 4 Zellen. Für H1 ist ein konfirmatorischer Lauf mit Power-Seedzahl nötig.
Auftrag nicht abgeschlossen: Unabhängige Reviews und eine zweite Familie fehlen noch.

## Nachtrag 2026-12-03 00:10 UTC
- Codex cip-review-3 erledigt. 4 MAJOR-Befunde: 3 behoben (Commit 4ee0710), einer als Grenze dokumentiert (externer Seal-Anker).
  Nachprüfung beauftragt (m-4ed1c5a7…).
- cip-review-1: BLOCKER „kein Quellzugriff“ (Root Cause bestätigt).
- **Owner-Freigabe beantragt (konkret):** Auf Server B ein read-only-Git-Snapshot von `agent/cognitive-integration` als
  Bind-Mount nach `/var/lib/nyxa-codex/work/repo`.
  - Gepinnt auf den im Review genannten Commit; ohne Credentials und ohne `.env`.
  - Erzeugt durch einen Owner-Schritt (`git archive <commit>`), nicht durch den Worker.
  - Rücknahme: Mount entfernen.
  - Produktivänderung, deshalb nur nach Owner-/Human-Gate-Freigabe.
- Ari (m-20b4f9fa…): noch QUEUED, keine Antwort.
