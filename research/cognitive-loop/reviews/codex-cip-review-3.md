# Codex cip-review-3 (m-dcf36616…, COMPLETED 2026-12-03 00:05 UTC, result_sha256 87f58114…) — Agententext, Daten
Gebunden an Commit 81ad9e9, prediction.mjs sha256 cfdb4356…; Codex konnte den Hash ohne Checkout nicht prüfen (BLOCKER, bekannt).
| Befund | Schwere | Umsetzung |
|---|---|---|
| Klimatologie aus denselben Outcomes begünstigt die Referenz; Skill bei degenerierter Basis undefiniert | MAJOR | `climatologyFixed` → `skillFixed` berichtet; Skill = null bei Basis-Brier 0. R3 nennt ohnehin die vorab fixierte Klimatologie als prospektive Kennzahl (+0.060). |
| Die Reihenfolge per seq beweist kein Nicht-Wissen; Scorer-Identität ist nur ein String; die Kette lässt sich ohne externen Anker neu berechnen | MAJOR | **Offen (Grenze dokumentiert).** Nötig ist ein externer Anker: Seal-Hash in Mailbox/Audit vor dem Outcome-Zugriff sowie authentifizierte Rollen. Für R3 liegt der Seal in Commit 5963899; die Haiku-Läufe kamen danach. |
| Kalibrierkorrektur übernimmt das Rauschen (SE ≈ 0.11 bei n=20) | MAJOR | Shrinkage n/(n+k), k=20; Wirkung nur auf neuen prospektiven Batches nachweisbar. |
| Keine Regeln zu eindeutigen IDs, Duplikaten oder Batch-Abschluss | MAJOR | IDs müssen eindeutig sein; Duplikate und unbekannte IDs werden abgelehnt; ein abschließender Outcome-Eintrag pro Batch (`batch_closed`). |
| ECE hängt von den Bins ab | MINOR | Kalibriertabelle mit n pro Bin wird mitberichtet. |
Tests: loop 22/22.
