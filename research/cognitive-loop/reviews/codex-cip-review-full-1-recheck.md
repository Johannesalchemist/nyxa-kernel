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

## Re-Check 2 (Codex, m-44cacf4e, result_sha256 6a2aeaf4…, 2026-12-03T10:17Z)
- validateAttribution: teilweise (attribute() rundet intern weiter, Ergebnis im ID-Zweig verworfen; dient nur der Regelprüfung).
- attribute Überlauf/Unterlauf: erledigt. evaluate Train-Set: erledigt.
- Neuer Befund: 1002 gleiche Ursachen → Summe ≈1.002 > Toleranz 1e-3. Fix: Toleranz n·5e-5 (max. Rundungsfehler je Gewicht); Test ergänzt, 26/26.
- Hash-Abweichung taxonomy.mjs bei Codex: Rekonstruktion aus Diff-Auszug, nicht aus vollständigem Diff; unabhängige Bestätigung erfordert Snapshot-Refresh (Human Gate). Offen.

## Re-Check 3 (Codex, m-c026b00c, result_sha256 4ba8a02c…, 2026-12-03T10:50Z, Snapshot a002095 via Grant 4a9c42e1)
- Hashes der 4 Loop-Dateien bestätigt (Commit-Zuordnung mangels .git weiter unverifiziert).
- attribute, evaluate, Rundungstoleranz: erledigt. validateAttribution: teilweise.
- Tests: 23 grün, 3 (Store, 2× Migration) scheiterten an Codex' eigener Schreibsperre (TMPDIR=/dev/null); 26/26 damit nicht unabhängig bestätigt.
- Neuer Befund: ID-Zweig prüft keine kanonische Form (Reihenfolge, 4 Dezimalen). Fix (Claude): beides geprüft, Test ergänzt, 27/27 lokal. Noch nicht von Codex nachgeprüft.
