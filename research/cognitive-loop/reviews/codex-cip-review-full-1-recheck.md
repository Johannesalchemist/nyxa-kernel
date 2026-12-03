# Codex Re-Check cip-review-full-1 (Fixes 2c4135b)
Provenance: Codex (data-codex-worker), Auftrag m-4be81be30a47685268ef6fc8a2869ddb, COMPLETED 2026-12-03T10:05:11Z, result_sha256 1f3a67e7863248291e311e254b6adc7e71a043418db6702f75a945928f2a0a9e. Hashes der 6 Dateien bestätigt; Commit-Zuordnung mangels .git im Snapshot nicht unabhängig bestätigt.

| Befund | Status (Codex) |
|---|---|
| BLOCKER | teilweise: Train-Set ohne eigenständige `episode`-Einträge |
| MAJOR Taxonomie | teilweise: wertbasierte Leckage offen |
| MAJOR Prediction | teilweise: Zeitanker, authentifizierte Rollen offen |
| MAJOR Migration | teilweise: Mailbox-Hash-Neuberechnung offen |
| MAJOR extract/R3, reality/R2 | erledigt (Dokumentation) |
| MINOR Mission Control | erledigt |

Neuer Befund: `validateAttribution` normalisiert erneut; `[1,1e5]` → Gewicht 0, `[1e308,1e308]` → Überlauf.
Tests: 23 grün; ein Store-Test EROFS (read-only Sandbox).

## Fixes (Claude, Commit f0cae9d)
- `validateAttribution` prüft gespeicherte Form ohne Renormalisierung (Digest, Summe≈1, Familie).
- `attribute` skaliert vor der Summe (kein Überlauf), lehnt auf 0 gerundete Gewichte ab (`weight_underflow`).
- `evaluate`: Train-Set umfasst `episode`-subject/eventHash.
- Test ergänzt; 25/25 grün. Nachprüfung durch Codex beauftragt (Diff im Auftrag, Snapshot noch 2c4135b).
