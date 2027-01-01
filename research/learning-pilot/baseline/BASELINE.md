# P1-Baseline – Human-Gate-Einreichungen (Neuerhebung 2026-12-03)

Provenienz: Claude, 2026-12-03 ~14:45Z, Auftrag Johannes („Baseline erneut prüfen …“). Nur read-only auf Server B (User jo, Gruppen nyxa-admin/systemd-journal).
Belegdateien (hier im Repo, Hash identisch mit Server-Kopie in /home/jo):
- `lp_baseline.py` sha256 4d03723c… — Extraktion: Stage-Journal (`journalctl -u nyxa-admin-stage -o json`) + `/var/lib/nyxa-admin/receipts/*.json`; nur Felder Zeit, Bundle-SHA-Präfix, Request/Grant-Präfix, ok, Schritt-rc, Status, Submission-Name. Keine stdout/stderr-Inhalte.
- `lp_baseline.out` sha256 d086b80d… — Rohauszug (unverändert).
- `baseline_count.py` sha256 86e7dc27… / `baseline_count.out` sha256 35e28e12… (rev. 2: Zeitregel Doppel-Einreichung, Einheit C) — deterministische Zählung. (Ein erstes Zählskript hatte einen Parse-Fehler in der Statusspalte; verworfen, nicht verwendet.)

## Befunde (Fakt, aus root-Daten)
- B1 Datenfenster: Stage-Journal beginnt 2026-11-29T12:18:13Z (Journal-Aufbewahrung). Die frühere Angabe „ab 2026-11-01“ war FALSCH.
- B2 Receipts: 58 Dateien = 47 Abschluss-Receipts + 11 STARTED-Marker (jeder Marker hat ein Abschluss-Receipt). Abschluss: 46 APPLIED, 1 ROLLED_BACK (d00bfe0c, verify rc=1, rollback rc=0). Keine DENIED-Receipts vorhanden.
- B3 Klärung 47 vs. 39: Die 47 „ausgeführten“ sind ALLE Abschluss-Receipts; 8 davon liegen vor Journalbeginn (zugehöriges Staging nicht mehr belegbar). Im Journalfenster: 39 (38 APPLIED, 1 ROLLED_BACK). Die frühere Gegenüberstellung „57 Stagings / 47 ausgeführt“ mischte zwei Zeitfenster.
- B4 Stage: 57 Requests mit Bundle → 56 eindeutige Bundle-SHAs (09799cd8 zweimal gestaged; zweites Staging NACH dessen Receipt, Zweck unbelegt). Zusätzlich 21 Stage-Ablehnungen ohne Bundle (Fehler/Quarantäne/claim_error, keine SHA).
- B5 Zuordnung: Receipts tragen keine request_id → Zuordnung nur über Bundle-SHA. Keine Receipts im Fenster ohne Staging (0 Waisen).
- B6 17 eindeutige Bundles ohne Abschluss-Receipt (Liste in `baseline_count`-Eingabe, Zeilen „S“ ohne passendes „R“). Ursache aus root-Daten NICHT bestimmbar: Gate-Ablauf und Nicht-Freigabe hinterlassen kein Receipt.

## Ungeklärte Fälle (Interpretation/Vermutung — NICHT Fakt)
- 6 Bundles 2026-11-30 ohne Submission-Namen (8a364e56, 900ae563, e2d438df, 0bcafd23, 0ba28a66, 73606e28): Ursache unbekannt.
- ari-q32-valid / ari-q32-post (0b261d1d, 0cb26d22): Namen deuten auf Tests — Vermutung.
- 4e60d548, de27833b, 8473ce32 („renew1“), a71a947f, c6e3ecfc, 0287a7bf, 42cd015d: jeweils späteres Bundle mit ähnlichem Namen wurde ausgeführt → Vermutung „abgelaufen und ersetzt“; Ablauf ist aus root-Daten nicht belegt.
- 0e3bbd97 (726efbf2): laut Owner-Anweisung bewusst nicht freigegeben (menschliche Aussage, 2026-12-03).
- 39131d0e (28ee574e): laut Owner-Nachricht abgelaufen (menschliche Aussage); Claude-Prüfung bestätigt nur „kein Receipt, kein Backup-Verzeichnis“.

## Zählregeln und Kennzahlen (Fenster ab 2026-11-29T12:18Z, Stand 2026-12-03 13:37Z)
Einheit = eindeutige Bundle-SHA, Ergebnis = Abschluss-Receipt zum ersten Staging. 95%-Wilson-Intervall.
- A (primär) „Anteil mit APPLIED-Receipt“ je eindeutiger Bundle-SHA: 38/56 = 0,679 [0,548; 0,786] — siehe s0/RESULT.md
- B Ausführungserfolg je Bundle mit Receipt: 38/39 = 0,974 [0,868; 0,995]
- C je Einreichungsversuch (57+21): 38/78 = 0,487 [0,379; 0,596] (korrigiert; 38/77 zurückgezogen)
Keine dieser Zahlen ist eine Untergrenze für „Erfolg je Änderungsvorhaben“: Bundles lassen sich aus root-Daten nicht zu Vorhaben gruppieren (Ersetzungen, Tests, bewusste Nicht-Freigaben unbekannt), und Stage-Ablehnungen haben keine SHA. Welche Definition gilt, ist eine Entscheidung (siehe Protokoll D2).
