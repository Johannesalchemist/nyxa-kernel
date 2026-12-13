# UNT-01 Architektur und Implementierungsstand (2026-12-12) – Entwicklungsstand, Produktion NO-GO
Pfad: `modules/integration/unt/` (stdlib; numpy nur in Adaptern). Tests: `python3 test_unt.py` (25 Tests, inkl. Red-Team-Fälle). Pilot: `python3 pilot.py <dir>`.

## Schichten (L0–L4)
L0 Inferenz (bestehende Artefakte, nicht Teil von UNT) · L1 Erfahrungserfassung (continuity, noch nicht angebunden) · L2 Datensatz-/Trainingsdatenerzeugung (`datasets.py`; Teacher-Student offen) · L3 Training (`controller.py` + Adapter) · L4 Evaluation/Qualifikation/Registry (`evaluation.py`, `registry.py`).

## Komponenten – technischer Stand
| ID | Stand | Beleg |
|---|---|---|
| UNT-01A Controller | **implementiert (Kern)**: typisierter Auftrag, 12 Slotverträge, Backends validiert, Limits/Budget, deterministische Jobzustände (hash-verkettetes Eventlog, Manipulation erkannt), Lease (O_EXCL, Heartbeat, kein Takeover ohne Release), Checkpoints (SHA-256), Pause/Resume/Abort als Zustände, Timeout (SIGALRM), Speicherlimit (Peak-RSS-Delta, post-hoc) | `contracts.py`, `controller.py`, Tests |
| UNT-01B Dataset Manager | **implementiert (Kern)**: Passport (Lizenz, Provenienz, Split-Prüfsummen), exakte/Beinahe-Dedup, Leakage zwischen Splits, PII-Scan (E-Mail/IBAN/Telefon), Lizenzstatus fail-closed. **Offen**: echte Anonymisierung, Mehrsprachigkeitsprüfung (nur Feld), Gegenbeispielgeneratoren | `datasets.py` |
| UNT-01C Teacher-Student | **nicht implementiert** | – |
| UNT-01D Backends | **teilweise**: `cpu_local` validiert und lauffähig (Nano.02-Adapter). `gpu_local` nur Vertragsprüfung (Ausnahme nötig), `runpod` nur Vertrags-/Kostenfreigabeprüfung (kein Aufruf, Runpod bleibt aus), `mobile` nur Vertragsfeld | `contracts.validate_job` |
| UNT-01E Experience Learning | **nicht implementiert** (Brücke JS↔Python offen) | Reuse-Matrix |
| UNT-01F Adaptive Training | **nicht implementiert** | – |
| UNT-01G Evaluation | **implementiert (Kern)**: Gates mit Freeze-Digest, Änderung nach Freeze → Abbruch; nicht gemessene Kriterien = NICHT bestanden; acht Pflicht-Gateklassen (Baseline, Holdout-Generalisierung, Kalibrierung, Robustheit, Regression, Ressourcen, Datenschutz, Reproduzierbarkeit). Messung je Klasse ist Aufgabe des Adapters (Nano.02: Kalibrierung nicht gemessen) | `evaluation.py` |
| UNT-01H Registry/Ratchet | **implementiert (Kern)**: unveränderliche Versionen (Dateimodus 0444, Re-Registrierung abgelehnt), hash-verkettetes Ledger, Shadow nur für QUALIFIED_CANDIDATE mit Berechtigungsreferenz und ohne Metrikrückschritt, Rollback auf Vorgänger; `promote` → immer `production_not_enabled` | `registry.py` |
| UNT-01I RFI-Pfad | **nicht implementiert (HOLD)** | – |
| UNT-01J Mobile | **nicht implementiert**; nur Vertragsfeld | – |

## Slots
Slotverträge für alle 12 vorhanden (Nano.10 = governter Abruf, Nano.11/12 = außerhalb Nano-Scope: `trainable=false` mit Begründung). **Adapter nur für Nano.02.** Nano.01, 03–09 fehlen.

## Pilot (Nano.02, `python3 pilot.py`)
Auftrag → Datenprüfung (Generatordaten, SYNTHETIC) → Baseline (Regelarm D3) → Training (R, deterministisch) → Kandidat → Evaluation (Gates vorab eingefroren) → Evidence Passport → Registry. Ergebnis: Pipeline technisch erfolgreich (Zustand REGISTERED, Eventlog und Ledger intakt), **Verdikt NOT_QUALIFIED** (Gate `calibration_ece` nicht gemessen → fail closed). Zwei Läufe liefern identisches Modell (SHA-256). Ressourcen: ca. 5 s Wall/CPU, +5,9 MiB Peak-RSS (Limit 256 MiB, 900 s, 1 Thread, kein GPU, keine Kosten). Keine produktiven Gewichte.

## Einschränkungen
- Speichermessung ist Peak-RSS-Delta des Prozesses ab Jobstart (Imports vorher geladen), kein hartes cgroup-Limit.
- Evidence Passport ist lokal, **nicht** in Gamma/Order Passport eingereicht; Registry ist lokal, nicht der Runtime-Registry.
- Keine unabhängige Reproduktion durch Codex bisher; alle Befunde Entwicklungsnachweise.
- Teacher-Student, Experience Learning, Adaptive Training, RFI, Mobile und Adapter für 8 Slots stehen aus. **Technische Fertigstellung des Trainers ist nicht erreicht; wissenschaftliche Qualifikation der zwölf Modelle ist davon getrennt und unverändert (kein Slot qualifiziert).**

---
## Phase 2 (2026-12-12): Architekturentscheid und Erweiterungen — ENTWICKLUNGSNACHWEIS, keine Abnahme, keine Produktionsfreigabe

**Entscheid:** Python = Trainingsschicht; zu `continuity` und `strategy-evolution` (JS) ueber eine **versionierte, typisierte JSON-Bruecke** `unt-bridge-v1` (`bridge/unt_bridge.mjs`, `unt/bridge.py`). Die Bruecke ruft nur vorhandene, getestete Funktionen (`captureEvent`, `validate`, `toCandidateProposal`, `consolidate`, `promotionDecision`, `regretProfile`, `GOVERNANCE_DIGEST`); keine zweite Governance. Provenienz, Identitaet, Trust und Evidenz bleiben erhalten (Contract-Tests in `test_unt_p2.py::Bridge`, `::Experience`). Unbekanntes Kommando, falsches Schema, fehlende Provenienz, nicht erlaubter Validator → Fehler (fail closed).

| Paket | Stand | Beleg |
|---|---|---|
| A Nano.03-Adapter | `unt/adapters/nano03_rt.py` bindet `realtext03` (rt03) ein; nur train_sample+validation (Test verbraucht, `fresh_holdout_available=0`). Verdikt NOT_QUALIFIED erhalten. LS-Abhaengigkeit gemessen (Parse-Abdeckung 1,8 %, sem−posonly −0,019 [−0,028; −0,011] im verkleinerten Lauf 499/300 Dok.) | `evidence/p2/pilot_nano03_passport.json` |
| B Nano.02-Kalibrierung | Brier/LogLoss/ECE, Selective Prediction, OOD-Abstention, Kalibrierdaten (Seed 31) getrennt von frischem Holdout (Seed 41, vom selben Autor → **nicht unabhaengig**). Ergebnis NOT_QUALIFIED: ECE 0,183, Brier 0,196 (trivial 0,170), LogLoss 0,686, sel. Genauigkeit 0,78, OOD-Abstention 0,0. Der Kalibrator ist **schlechter als die triviale Baseline**; Gates unveraendert (kein nachtraegliches Anpassen). | `evidence/p2/pilot_nano02_gateset_v2_passport.json` |
| C Experience Learning | `unt/experience.py`: OBSERVATION→EVIDENCE→LEARNING_CANDIDATE→VALIDATED→TRAINING_DATASET→MODEL_CANDIDATE→INDEPENDENT_EVALUATION, hash-verkettet; Wiederholung addiert Gewicht 0; starker Beleg Pflicht; Validator ≠ Vorschlagender; Manipulation erkannt; Modellantworten/Nutzerfeedback bleiben Behauptungen | Tests |
| D Teacher-Student | `unt/teacher.py`: Identitaet/Version/Provenienz/Unsicherheit, Wilson-Zuverlaessigkeit, Konsens/Widerspruch (`contested` nie trainierbar), PII-/Vertraulichkeits-Sperre, Budget+Freigabe; Ausgabe immer `teacher_pseudo`. Nur lokale Test-Adapter, keine bezahlten Aufrufe | Tests |
| E Haertung | atomare Checkpoints mit Eigen-Hash, Wiederanlauf vom letzten gueltigen Stand, Lease-Takeover nur bei abgelaufenem Heartbeat (protokolliert), Registry-Dateisperre (24 parallele Writer, Einzelsieger bei gleicher Version), Artefakt-Pruefung (`artifact_tampered/missing`), semantische Leakage (`leakage_semantic`), harte Limits (`limits.py`: RLIMIT_AS/CPU; Test mit Speicherfresser und CPU-Schleife) | Tests |
| F Governance | `unt/governance.py`: nur Vorschlagshuellen (`PREPARED_NOT_SUBMITTED`) ueber den vorhandenen Kandidatenpfad; **nichts eingereicht, Integration NICHT verifiziert**; `promote` bleibt dauerhaft verweigert | Tests |

**Grenzen (ehrlich):** (1) Semantische Leakage-Erkennung = Stamm-Mengen-Jaccard, keine echte Paraphrasenerkennung; bei synthetischen Daten nur Warnung. (2) RLIMIT_AS misst virtuellen Speicher; Adapter mit pyarrow reservieren virtuell viel — mit +256 MiB fuehrt das fuer Nano.03 zu `MemoryError` schon beim Datenpruefen (Beobachtung); ohne harte Grenze bleibt der Peak-RSS bei +171 MiB (< 256). Fuer pyarrow-Adapter ist daher RLIMIT_AS nicht geeignet; eine cgroup-/Containergrenze waere noetig (nicht implementiert). (3) Nano.03-Lauf ist verkleinert (499 Train-/300 Val-Dokumente), kein Ersatz fuer den vollen Lauf. (4) Die Laufnachweise sind vom Autor erzeugt und nicht von Codex reproduziert. (5) Jeff/JEV, Learning Lab, Weight Evolution, Learning Ratchet: weiterhin nicht gefunden → keine gleichnamigen Ersatzkomponenten; Ari-Quellensuche ausstehend.

**Modellvertraege (12 Slots):** `contracts.slot_lifecycle(slot)` liefert Entwicklung/Evaluation/Version je Slot; Klassen: parametric (Nano.02/03/…), adaptive_configurable (Nano.01/06/…), deterministic, external (Nano.10–12, **nicht trainierbar**).
**RFI:** HOLD; keine Aktivierung. **Produktion:** NO-GO.

## Phase 3 (Branch `unt01-phase3`, nur Entwicklungsnachweise, Codex hat nichts reproduziert)

- **UNT-01F Adaptive Training** (`unt/adaptive.py`): ausschliesslich SHADOW. `diagnose` (Schwaechen aus gescheiterten Pflicht-Gates des Passports) → `plan` (nur Methoden des Slot-Vertrags; nicht trainierbare Bedarfe wie `independent_data_missing`/`representation_gap`/`measurement_missing` werden nie zu Training) → `estimate` (Erfolgswahrscheinlichkeit nur aus Historie, sonst `UNDETERMINED`) → `should_abort`. `StrategyBook` = hash-verkettetes, versioniertes Strategie-Log; jeder Eintrag `executed=false`; `decide(mode!="SHADOW")` wirft. Keine Gewichtsaenderung.
- **Adapter:** Nano.04/05 neue Referenzprogramme (synthetisch, hand-geschriebene Daten); Nano.06–09 umhuellen `app-factory/nano-dev/slots_dev2.py` (`adapters/slotprog.py`). Alle 6 Piloten: **NOT_QUALIFIED** (`evidence/p3/`), u.a. weil kein unabhaengiger Holdout und keine Kalibrierung gemessen sind (fail-closed). Nano.01: nur Spezifikation (`NANO01-SPEC.md`).
- **JEV-Wiederverwendung:** `learningRatchet`, `jevWeightEvolution`, `jevTrainingBenchmark` aus `nyxa-governed-memory-mcp@jev-weight-evolution-v0` (4fdfd04) ueber die Bridge, SHA-256-gepinnt, fail-closed bei fehlender/abweichender Quelle (`UNT_JEV_SRC`). **Offen:** Abbildung UNT-Metriken → `JevEval`/`RatchetState` ist nicht spezifiziert (keine erfundene Semantik).
- **Governance:** `governance.CAPABILITY_MAP` (experience.recall, order.passport, memory.status, gamma.decisions, dev.run_test). `event_from_recall` macht Recall-FACTs zu schwacher, untrusted Evidenz. Kein UNT-Ziel fuer `nyxa.dev.run_test` registriert (privilegierte Admin-Aenderung, nicht durchgefuehrt).
- **Ressourcenlimit:** `unt/cgroup_runner.py` (`systemd-run --user`, MemoryMax/MemorySwapMax=0/TasksMax/CPUQuota/RuntimeMaxSec, NoNewPrivileges). Auf Server A unprivilegiert gemessen (64M → oom-kill, 300M/50MiB → ok). Ohne User-Manager `IsolationUnavailable`, kein ungebremster Fallback. MemoryMax zaehlt Gesamtspeicher (Basis + Zusatz).
- **UNT-01J Mobile** (`unt/mobile.py`): nur Vertraege (Inferenz, Update-Manifest, Erfahrungserfassung, Trainingspolicy, Rollback). Kein APK, kein Update.

Produktion bleibt NO-GO; Nano.02–09 NOT_QUALIFIED; RFI HOLD.
