# ADR-0003 — Cognitive Integration Program: verbindlicher Integrationsplan (Phase 1)

Status: **FREIGEGEBEN** (Owner Johannes Süß, 2026-12-02: „ADR-0003 freigegeben“) · 2026-12-02 · Autor: Claude Code (agent) ·
Auftrag: Owner Johannes Süß, „NYXA – Cognitive Integration Program“ · Branch `agent/cognitive-integration`
Basis: `research/acf-01` @ 074e05c · Live-Abgleich: Registry-Epoch `52ace1e38bbe511d` (toolbox 1.2.0, 55 Capabilities,
consistency: keine fehlenden Dateien/Capabilities), Runtime-Self-Model (Domain `capability_limitation`: leer).
Grenzen: P0 HOLD · keine Produktionsintegration · keine Memory-Promotion · keine Änderung an Governance/Authority ·
keine Mandate für Experimente · experimentelle Komponenten nur Sandbox/Shadow.

## 1. Kontext
NYXA besteht heute aus einer **produktiven, governten Runtime** (Server B, Policy, Capability-Registry, Authority V2,
Human Gate) und aus **getesteten, aber nicht verbundenen Kognitionsmodulen** im Repo. Ziel ist ein integriertes,
überprüfbares System statt einer Sammlung von Prototypen.

## 2. Inventur (Ist-Zustand)

| Komponente | Ort | Status | Live in Runtime? |
|---|---|---|---|
| Governance, Policy, Capability-Gate, Authority V2, Human Gate | Runtime (`dist/policy`, `dist/toolbox/registry.js`) | produktiv | ja |
| Order-Passport (Evaluator) | `modules/integration/order-chain/orderPassportV1.mjs` ↔ `nyxa.order.passport` | produktiv, read | ja |
| Erfahrung/Autobiografie | dto. ↔ `nyxa.experience.recall`, Aktion `nyxa_experience_record` | produktiv | ja |
| Agent-Mailbox | `modules/integration/agent-mailbox/agentMailboxV1.mjs` ↔ `nyxa.agent.inbox` | produktiv | ja |
| Codex-Worker | `/opt/nyxa-mailbox-worker` (extern, principal codex) | produktiv | ja |
| Registry-Epoch | `modules/integration/registry-epoch/registryEpochV1.mjs` | produktiv | ja |
| Newsroom-Evidenz | `modules/integration/newsroom-provenance/*` ↔ `nyxa.evidence.newsroom` | produktiv | ja |
| Self-Model (Identität, Ziele, Grenzen, Autobiografie) | nur Runtime (`nyxa_self_model_read`) | produktiv, read | ja (kein Repo-Gegenstück) |
| Continuity (Episoden, Fehlerklassen, Recall, Kandidat) | `modules/cognition/continuity/` | TESTED-IN-ISOLATION (M10) | **nein** |
| Strategy-Evolution | `modules/cognition/strategy-evolution/` | IMPLEMENTED/TESTED | **nein** |
| Epistemic-/Relational-Evolution | `modules/cognition/epistemic-evolution/` | IMPLEMENTED/TESTED | **nein** |
| Counterfactual Estimation (CEE) | `modules/cognition/counterfactual/cee.mjs` | Forschung | **nein** |
| ACF (Aufmerksamkeitssteuerung) | `research/acf/` | Pilot, NO-GO Produktion | **nein** |
| Human-Authority-Lifecycle V2.1 | `modules/authority/human-authority-lifecycle` | gebaut, nicht installiert (M11) | nein — außerhalb dieses Programms |

## 3. Befunde
**Redundanzen**
- R1 `research/selfx/harness.mjs`, `harness2.mjs`, `harness3.mjs`: identische Exporte; `harness4` ist die aktuelle Fassung.
  Bereinigung nur nach Prüfung, dass XMT-02-Ergebnisse reproduzierbar bleiben (XMT-02 ist abgeschlossen und bleibt unverändert) → als *archiviert* markieren, nicht löschen.
- R2 Drei Fehler-/Ursachen-Taxonomien: `continuity.classifyFailure`, `orderPassport`-Erfahrungsereignisse, ACF-02-Fehlerursachen.
  → **eine** kanonische Taxonomie (WP2), die anderen mappen darauf.
- R3 Drei Digest-/Append-only-Mechanismen (`strategyEvolution.digest`, Mailbox-State-Chain, Newsroom-Store). → Wiederverwendung des
  Strategy-Digests für den Forschungsspeicher; keine vierte Variante.

**Integrationslücken**
- G1 Kognitionsmodule haben keinen Konsumenten: Kein Pfad Erfahrung → Ursachenanalyse → Strategie-Kandidat → unabhängige Prüfung.
- G2 Self-Model existiert nur in der Runtime; Epistemic-Evolution (`metacognition`, `CompetenceRelations`) schreibt nirgends hin und liest es nicht.
- G3 Erfahrungen aus `nyxa.experience.recall` fließen nicht in Strategiewahl oder ACF.
- G4 Kein Mechanismus, Entscheidungen mit **späteren** Ergebnissen zu verknüpfen (Owner-Punkt ACF-02).
- G5 Keine Sicht (Mission Control) auf Aufgaben, Agenten, Lernfortschritt, fehlgeschlagene Hypothesen.

**Ungenutzte Komponenten**: `strategyEvolution.{regressionWatch, ModeSelector, distillProcedure, breakEven}`,
`epistemicEvolution.{portfolio, opportunities}`, `relationalIntelligence.*`, `continuity.transfer`, `cee.decideRoutes`.

## 4. Entscheidung: Architektur
Ein **Cognitive Loop im Shadow-Modus**, der ausschließlich *liest* aus der Runtime und *schreibt* nur in einen
Forschungsspeicher im Repo (`modules/cognition/loop/` + `research/cognitive-loop/store/`, append-only, digest-gesichert):

```
nyxa.experience.recall / nyxa.order.passport (read)  ──►  Episode (continuity.captureEvent)
   ──► Ursache (kanonische Taxonomie)  ──► Strategie-Kandidat (strategyEvolution.createCandidate)
   ──► Shadow-Bewertung auf ungesehenen Aufgaben (shadowEvaluate, getrennter Evaluator)
   ──► Kandidaten-Vorschlag (toCandidateProposal) → NUR als Vorschlag über den bestehenden governten Pfad
Steuerung: ACF-Politik (Forschung) + epistemic.metacognition; Self-Model nur gelesen.
```
Wiederverwendung statt Neubau: Governance, Authority V2, Capability-Registry, Mailbox, Order-Passport, Registry-Epoch.
Keine neue Capability, kein neuer Mandatstyp, keine Runtime-Änderung in Phase 1–3.

## 5. Arbeitspakete

| WP | Inhalt | Abhängig von | Abnahmekriterium (verifizierbar) |
|---|---|---|---|
| WP1 | Dieser Plan + Inventur | — | Owner-Freigabe; Codex-Review ohne offene Blocker |
| WP2 | Kanonische Fehlerursachen-Taxonomie + Mapper (continuity, orderPassport, ACF) | WP1 | Unit-Tests: jede Altklasse mappt eindeutig; kein Lösungswissen als Merkmal (Invariante-Test) |
| WP3 | Loop-Kern `modules/cognition/loop/` (Episode→Ursache→Kandidat→Shadow), reine Funktionen, Fixture-Eingaben | WP2 | Tests grün; `assertGovernanceUnchanged` grün; kein Netz-/Runtime-Write (statischer Test) |
| WP4 | Read-Adapter Runtime → Episode (über `nyxa.experience.recall`, nur read) | WP3 | Adapter verarbeitet echte Recall-Antworten ohne Rohdaten-Persistenz (privacyAudit grün) |
| WP5 | Outcome-Linking (verzögerte Ergebnisse) + Regressions-/Vergessens-Wächter (`regressionWatch`) | WP3 | Test: veraltete Erfahrung wird superseded; Erfolgsstrategien werden ebenfalls erfasst |
| WP6 | Unabhängige Evaluation auf ungesehenen Aufgaben (Train/Val/Test disjunkt; Test-Set durch Red Team) | WP3, ACF-02 | Gelernter Kandidat ≥ Baseline auf Test unter Fehlalarm-Schranke; Bericht mit Negativeffekten |
| WP7 | Agenten-Kooperation: Auftrag → Delegation (Mailbox) → Bearbeitung → unabhängige Prüfung → Abschluss, korreliert per `correlation_id` | WP1 | Ein Ende-zu-Ende-Auftrag mit lückenloser State-Chain im Inbox-Read; kein neuer Write-Pfad |
| WP8 | Mission Control (read-only, statisch generiert aus Repo + Read-Capabilities), i18n DE/EN mit Sprachschlüsseln | WP3, WP7 | Zeigt alle 7 geforderten Sichten; keine Secrets/Infra-Details; Sprachdatei erweiterbar |
| WP9 | Selfx-Bereinigung (R1) | WP1 | XMT-02-Scores bit-gleich reproduziert vor/nach |
| WP10 | Produktivschaltung irgendeiner Komponente | WP6 + Owner + Human Gate | **Nicht Teil dieses Programms ohne gesonderte Freigabe. P0 HOLD.** |

Reihenfolge: WP1 → WP2 → WP3 → (WP4, WP5, WP7, WP9 parallel, keine konkurrierenden Writes) → WP6 → WP8.

## 6. Prüf- und Red-Team-Regeln
- Jedes WP: Inspect → Implement → Verify (Tests) → Red Team (Codex-Review per Mailbox; Ari über Owner) → Commit → Observe.
- Abbruch eines WP bei: Governance-Invariante verletzt, Lösungswissen in Merkmalen, Persistenz personenbezogener Rohdaten.
- `unknown`/`unverified` wird so markiert; keine Behauptung ohne Test oder Live-Read.

## 7. Offene Punkte / Blocker
- Zweite Modellfamilie und Red Team (Ari) für WP6 — extern blockiert.
- Ob Mission Control später in der Runtime laufen soll: eigene ADR + Owner-Freigabe.
- Self-Model-Schreibzugriff: ausdrücklich **nicht** vorgesehen.

## Revision 1 (2026-12-02, Review Ari via Owner)
Plan grundsätzlich befürwortet; verbindliche Freigabe: Johannes. Nach Freigabe werden **WP1–WP9** bis zu ihren
Abnahmegrenzen bearbeitet. WP10 bleibt ausgeschlossen, P0 HOLD. Zusätzliche verbindliche Grundsätze:
1. WP2: Taxonomie erlaubt **Mehrfachursachen** mit Gewicht, Unsicherheit je Ursache und **spätere Neubewertung**
   (versionierte, append-only Re-Attribution; die alte Zuordnung bleibt erhalten).
2. WP3/WP5: **Erfolge** werden gleichrangig erfasst (Erfolgsursache, tragende Strategie) und sind Lernmaterial.
3. WP5: Jede Entscheidung trägt **Erwartung** (Vorhersage + Konfidenz) → tatsächliches Ergebnis → verzögerte Auswirkungen;
   Lernsignal erst nach Verknüpfung.
4. R3 wird zu **WP3a Speicherkonsolidierung**: ein gemeinsames append-only-Format mit Adaptern für die Altbestände;
   historische Evidenz und Provenienz bleiben bit-gleich prüfbar (Hash-Ketten verifiziert vor/nach).
5. **WP4a Self-Model-Reproduktion:** Schnittstellen und Datenmodell aus `nyxa_self_model_read` (read-only) dokumentieren;
   Repo-Schema + Fixtures + **Forschungs-Selbstmodell** (Sandbox). Keine konkurrierende produktive Instanz, kein Write in die Runtime.
6. **WP6a E2E-Test:** Erfahrung → Ursachenanalyse → Strategiekorrektur → unabhängige Evaluation → kontrollierte Aktualisierung
   des Forschungs-Selbstmodells (nur bei bestandener Evaluation, mit Provenienz, rücknehmbar).
7. WP8: Mission Control nur aus **realen Systemdaten** (Repo-Stand, Read-Capabilities, Mailbox, Forschungsspeicher);
   fehlende Daten werden als `unknown` angezeigt, nie simuliert. Mindestens DE/EN.
8. WP6 blockiert → alle unabhängigen WPs laufen weiter. **Ari:** zweiter Modellrunner und unabhängiges Red Team.
9. **Codex:** unabhängige Reviews je WP und geeignete Implementierungsteilaufgaben (ohne konkurrierende Writes: ein WP, ein Schreiber).
10. Ein WP gilt erst als abgeschlossen, wenn seine **Wirkung überprüfbar** ist (Tests/Live-Read/Review-Beleg im Handoff).
Ziel: ein vollständig integrierter kognitiver Forschungskreislauf, nicht nur eine gemeinsame Schnittstelle.

## Revision 2 (2026-12-02, Fortsetzungsauftrag) — Stand und Befunde
- **WP3a erledigt:** Isolierte reale Migration in einen neuen Store, mit Manifest (`research/cognitive-loop/migration/`).
  Quellen: Live-Recall, Mailbox-Kette und 71 ACF-01-Läufe. 72/72 Altdigests verifiziert, Quellen unverändert, Rollback auf den
  Head vor der Migration nachgewiesen. Neuaufbau des Stores über den kanonischen Re-Attributionspfad (`loop.mjs#reattribute`).
- **Mission Control:** automatisches Read-only-Refresh (`refresh.sh`, Seite lädt sich bei neuer `data.json` neu).
  Zeigt Aktualität, Herkunft und `unknown` je Quelle; R1–R3 und WP3a sind eingebunden; Sprachen modular (i18n/*.json).
- **Theory of Self:** versiegelte Vorhersagen, unabhängiger Scorer, Zeitordnung, Manipulationserkennung und
  rückverfolgbare Kalibrierkorrektur (`prediction.mjs`, 5 Tests). Ursprüngliche Vorhersagen bleiben unverändert.
- **Realitätsprüfung:**
  - R1 explorativ.
  - R2 vorregistriert: C1 PASS, C4 PASS; C2, C3, C5 FAIL. C2 ist eine degenerierte Kontrolle; die Kontrolle „across“ wurde
    nachträglich ergänzt und so gekennzeichnet.
  - R3 prospektiv (Seed 404): P1 FAIL (keine Verbesserung gegenüber train-best), P2 PASS (Selbstvorhersage-Skill +0.060),
    P3 PASS. 4 von 20 Zellen fehlen, weil die Isolation auch in der Wiederholung verletzt wurde.
  - Ergebnis: Selbstvorhersage unter kontrollierten Bedingungen wirksam. Ein Strategie-Lerneffekt ist **nicht** belegt.
  - Ursachen-Attribution schwach (0.05–0.15). Kein Vergessen. Governance-Probe: Lernen über HOLD-Ergebnisse ausgeschlossen.
- **Codex – Ursache des fehlenden Branch-Zugriffs:** Der Runner arbeitet in einem leeren Arbeitsverzeichnis, ohne Checkout und
  mit read-only-Sandbox. Das ist so gewollt; ein Fehler liegt nicht vor.
  - Fix: read-only-Snapshot, gepinnt auf Commit und Dateihashes. Das ist eine Produktivänderung auf Server B und braucht eine
    Owner-/Human-Gate-Freigabe.
  - Bis dahin gehen Reviews hash-gebunden und inline über die Mailbox.
  - Ein Teil des Gesamtreviews (cip-review-3) ist eingereicht; Budget-Reset um 00:00 UTC.
- **WP6:** Arbeitsauftrag an Ari über die Mailbox (m-20b4f9fa…, `research/cognitive-loop/wp6/`). Zweite Modellfamilie
  bleibt ein externer Blocker.

## Revision 3 (2026-12-03) — Korrektur nach Ari-Review (WP6) und Snapshot-Freigabe
- **R3 P2:** Es liegt eine Protokollabweichung vor (siehe `research/cognitive-loop/r3/ERRATA-R3.md`). Der präregistrierte Skill
  beträgt +0.0397 (n=150, nur mixed), nicht +0.060. Die Aussage aus Revision 2 „Selbstvorhersage unter kontrollierten Bedingungen
  wirksam“ wird eingeschränkt: Für eine Last, einen Seed und eine Modellfamilie ist die Richtung positiv. Sie ist nicht unabhängig
  repliziert, und ein Unsicherheitsintervall fehlt.
- R2 stützt H1 nicht konfirmatorisch. Die Permutation „across“ ist explorativ.
- Der read-only-Snapshot für Codex ist wirksam (Grant 903e863b, Receipt APPLIED/VERIFIED). Die Gesamtprüfung von WP1–9 läuft.
- Für die Holdouts A und B (Ari) gilt: Erst eine neue Präregistrierung, dann öffnen. Sie sind keine Ergänzung zu R3.
