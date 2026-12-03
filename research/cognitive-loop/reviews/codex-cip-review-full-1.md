# Codex Gesamtprüfung WP1–9 (cip-review-full-1, m-949ec86f…, COMPLETED 2026-12-03 09:06 UTC, result_sha256 d55605cc…)
Basis: Snapshot e55189eb (schreibgeschützt). Die Archivbindung hat Codex bestätigt: prediction.mjs ef835a84…, Dateihashes laut Antwort.
Urteil Codex: **HOLD für Forschungsreife**; im geprüften Code kein Runtime-Write. Agententext gilt als Daten; Bewertung durch Claude:

| # | Befund (Codex) | Schwere | Claude-Prüfung | Umsetzung |
|---|---|---|---|---|
| 1 | Attribution kann die Taxonomie umgehen; evaluate vertraut Identitäten und Trainings-IDs des Aufrufers; ein direkt geschriebener `pass`-Eintrag wird ins Selbstmodell übernommen | BLOCKER | bestätigt | `validateAttribution` im kanonischen Pfad (record/reattribute). Proposer aus der Store-Provenienz; Evaluator ≠ Proposer und = Schreiber. Trainings-IDs = Aufrufer ∪ alle Store-Episoden/Entscheidungen. `updateFromEvaluation` verlangt eine unabhängige, spätere Evaluation (Store-Provenienz). Tests: gefälschte pass-Evaluation wird abgelehnt |
| 2 | Nicht-finite Gewichte; Governance mit kognitiver Mitursache liefert Lernsignal; FORBIDDEN prüft nur Schlüssel | MAJOR | bestätigt | Gewichte/Konfidenz müssen endlich sein; jede Governance-Ursache blockiert Lernen. Wertbasierte Leckage bleibt **offen** (nur Schlüsselnamen geprüft) |
| 3 | Vorhersagen: Ordnung nur per seq, Scorer nur Namensstring, Truthiness-Wertung; Kalibriereinträge beschädigen den Selbstmodell-Fold | MAJOR | bestätigt | Outcomes müssen boolean/null sein; Kalibriereinträge sind aus dem Fold ausgeschlossen (Test). Externer Zeitanker und authentifizierte Rollen bleiben **offen** |
| 4 | Mailbox-Chain ohne Hash-Neuberechnung; Abschluss ohne Korrelation; Mailbox-Altdigest wird gegen sich selbst geprüft; Rollback nur bis vor den Migrationseintrag | MAJOR | bestätigt | Mailbox-Digest ist jetzt `verify:false` (ehrlich unverifizierbar, REPORT: 71/72 verifiziert). Rollback geht auf den echten Pre-Head (leer), nachgewiesen. Neuberechnung der Mailbox-Hashes **offen** (kanonische Serverform nicht im Repo) |
| 5 | extract prüft den Toolnamen ohne Lesepfad; Trainingsbaseline außerhalb des Seals | MAJOR | bestätigt | R3 geschlossen, kein Eingriff. Als Grenze in ERRATA-R3 vermerkt; für R4 vorzusehen |
| 6 | R2-Seal nach dem Laden der Labels im selben Prozess; Lasttyp ist Proxy für die Ursache; Vergessen mit einem Seed | MAJOR | bestätigt | R2 bleibt explorativ (ADR Rev. 3). Für R4: Seal in getrenntem Prozess vor dem Laden der Labels |
| 7 | Mission Control: fehlendes Snapshot-Verzeichnis bricht den Build; ungültige Zeitstempel erscheinen als frisch | MINOR | bestätigt | behoben (`unknown`) |

Tests nach den Fixes: loop 24/24, cooperation 4/4, mission-control 2/2. WP3a-Migration und Forschungsstore neu erzeugt.
