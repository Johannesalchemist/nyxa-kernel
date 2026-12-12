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
