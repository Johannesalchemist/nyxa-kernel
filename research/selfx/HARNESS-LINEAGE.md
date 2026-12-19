# Harness-Lineage (WP9, ADR-0003) — Stand 2026-12-02, Claude Code

Befund R1 aus ADR-0003 korrigiert: `harness.mjs`, `harness2.mjs`, `harness3.mjs` haben gleiche Exporte, aber
**unterschiedlichen Inhalt** (md5 verschieden). Sie sind keine Duplikate, sondern eingefrorene Stände je
Protokollgeneration und werden für die Reproduzierbarkeit der zugehörigen Läufe gebraucht. Entscheidung: **nicht löschen,
nicht ändern**, nur als archiviert kennzeichnen. Neue Arbeit nutzt keinen dieser Stände (ACF/Loop haben eigene Harnesses).

| Datei | Generation | Commit | Status |
|---|---|---|---|
| harness.mjs | XMT-01/SM-01 Präregistrierung | 4a6a185 | archiviert (eingefroren) |
| harness2.mjs | Amendment A1 (Generator v2) | a2b264a | archiviert (eingefroren) |
| harness3.mjs | Amendment A2 (Hidden-Rule-Umgebung) | 837d27c | archiviert (eingefroren) |
| harness4.mjs | XMT-02 | 8a18016 | abgeschlossen, Ergebnisse unverändert |

Abnahme WP9: keine Datei verändert → XMT-02-Ergebnisse unverändert (`git diff 8a18016 -- research/selfx/harness*.mjs` leer).
