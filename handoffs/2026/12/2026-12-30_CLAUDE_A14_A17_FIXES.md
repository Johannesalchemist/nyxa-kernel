# Handoff: Korrekturen zu a14 und a17 nach Codex, zusammengeführt mit a01

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), Sitzung vom 30.12.2026, ab 23:15 Uhr, Europe/Berlin.
- Quellen: Codex m-3bb3e804 (a14), m-0c74b307bad3e17b630fa280ef4a0d03 (a17), Merge von agent/h6-proxy-lookup-20261230 (a01, m-5c0e6bba). Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: offen.
- Vorgänger: 1bbf008. Branch: agent/mcp-repair-arch-01.

## Befund zu Änderung (a17)
| Codex-Befund | Änderung |
|---|---|
| HIGH: angehängte Einträge im Schrittprotokoll erlauben fremdes Löschen | Besitznachweise gelten nur im Apply-Teil, der genau der festen Reihenfolge entspricht. Danach sind nur Rollback-Einträge zulässig, gone und kept nur nach eigenem drop |
| HIGH: angehängtes gone-unit umgeht das Beenden des Dienstes | Es zählt, ob die Unit-Datei da ist und welchen Zustand der Dienst hat, nicht das Protokoll |
| HIGH: ungültiger Marker gilt als erfolgreicher Apply | Zeilenzahl und Prüfsumme werden einzeln geprüft, der Marker muss das Protokoll bestätigen, bevor er veröffentlicht wird. Verzeichnis wird mitgesichert |

## a14
Zeitbudget je Phase unter der Grenze von 300 Sekunden, Installation und Rücknahme des Zeitschalters atomar und wiederholbar.

## Tests (Autor)
Juno-Sandbox PASS (10 Fehlerfälle, neue Fälle suffix, pair, nounit, seal_sha), lifecycle.test.sh 133 Prüfungen, Installationspakete siehe Commit. Grenze: systemctl, apachectl, ss und curl sind nachgebildet.

## Restrisiken
Rollback-Einträge selbst sind nicht gegen Kürzen geschützt. Ohne Marker (Abbruch mitten im Apply) ist das Protokoll nur durch Reihenfolge und Dateirechte geschützt. Zwischen Prüfung und Löschen bleibt ein kurzes Zeitfenster.

## Nächster zulässiger Schritt
Gemeinsamer Codex-Snapshot (Passkey durch Johannes), danach Nachprüfung von a01, a14 und a17. Keine Installation davor.
