# Handoff: Korrektur zu a17 nach Codex m-d42a4910

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20261230T232740Z, 31.12.2026, ab 00:27 Uhr, Europe/Berlin.
- Quelle: Codex m-d42a4910ce94ec29e7edd5f55ca20af8 (a17, NO). Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert.
- Reviewstatus: unabhängige Prüfung offen.
- Vorgänger: c013c89. Branch: agent/juno-bind-kept-20261231.

## Befund zu Änderung
| Codex-Befund | Änderung |
|---|---|
| HIGH: ein angehängtes kept-br gibt ein begonnenes Löschen wieder frei | Den Eintrag kept gibt es nicht mehr. Ein begonnenes Löschen ohne Abschluss bleibt gesperrt und braucht eine manuelle Prüfung |
| Gleiche Inode nach Neuvergabe gilt als eigenes Objekt | Der Besitznachweis enthält zusätzlich die Anlagezeit (stat %W) |
| Folge der ersten Änderung | Ein nicht leeres Verzeichnis wird vor dem Protokolleintrag abgelehnt, der Rollback bleibt danach wiederholbar |

## Dateien
- modules/authority/juno-binding/deploy/juno_access_bundle.sh.tmpl
- modules/authority/juno-binding/deploy/sandbox_test.sh
- handoffs/2026/12/2026-12-31_CLAUDE_A17_KEPT_FIX.md

## Tests (Autor)
Juno-Sandbox PASS, neue Fälle forgedkept und birth. Gegenprobe: Die neuen Tests scheitern an der alten Vorlage bei forgedkept. Grenze: systemctl, apachectl, ss und curl sind nachgebildet.

## Restrisiken
- Auf Dateisystemen ohne Anlagezeit (Wert 0) zählen nur Gerät und Inode. Auflösung der Anlagezeit: eine Sekunde.
- Rollback-Einträge sind nicht gegen Kürzen geschützt: Wer ein drop am Ende entfernt, hebt die Sperre auf, die Besitzprüfung bleibt.
- Zwischen Prüfung und Löschen bleibt ein kurzes Zeitfenster.

## Nächster zulässiger Schritt
a14 ebenfalls korrigieren (m-01db2a59, A, B und D NO-GO), dann ein gemeinsamer Codex-Snapshot und Nachprüfung. Keine Installation davor.
