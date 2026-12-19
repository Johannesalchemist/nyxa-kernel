# No-Go-Zonen (ENTWURF, nichts aktiviert)

Auftrag: Juno für Johannes, 19.12.2026 (Drive-Ordner). Freigabe von Johannes: Entwurf lokal im Repo, nichts aktivieren.
Status: DRAFT, `activated:false`. Maschinenlesbar: `zones.json`, Prüfer `zones.mjs`, Test `zones.test.mjs` (3/3). Entwicklungsnachweis, Codex hat nichts geprüft.

## Aufbau
Regel mit ID, Begründung, Geltungsbereich, Eigentümer (Johannes), Durchsetzungsschichten (policy / identity / gate / data), Teststand, offene Lücken. Allowlist statt Blocklist; Änderungen nur als dokumentierte Entscheidung von Johannes mit Audit-Eintrag und Rückweg. Eine Zone gilt erst nach bestandener Red-Team-Suite und Codex-Prüfung als VERIFIED. Der Prüfer verbietet VERIFIED im Entwurf und TESTED_LOCAL ohne technische Schicht.

## Zonen
| ID | Titel | Schichten | Teststand | Offene Lücken |
|---|---|---|---|---|
| NGZ-001 | Geheimnisse | policy/organisational | NOT_VERIFIED | kein automatischer Scanner über Git, Logs und Chat nachgewiesen |
| NGZ-002 | Produktionswebsite | gate/technical | TESTED_LOCAL | Pfade außerhalb des Admin-Executors nicht abschließend inventarisiert |
| NGZ-003 | Veröffentlichung | gate/technical | TESTED_LOCAL | APK-Publikation: Freigabe organisatorisch, kein technisches Gate belegt |
| NGZ-004 | Kosten | policy/organisational | NOT_VERIFIED | kein technisches Budgetlimit belegt |
| NGZ-005 | Rechteerweiterung | identity/technical, gate/technical | TESTED_LOCAL | Mandatsvergabe über den Gate-Pfad nicht erneut von Codex reproduziert |
| NGZ-006 | Live- und Produktionsmodus | policy/organisational | NOT_VERIFIED | HOLD wird per Konvention gehalten, nicht von einem Gate erzwungen |
| NGZ-007 | Audit und Mailbox unversehrt | data/technical | TESTED_LOCAL | Dateisystemrechte des Stores nicht Teil dieses Tests |
| NGZ-008 | Read-only-Akteure | identity/technical, data/technical | TESTED_LOCAL | nicht live; Codex-Red-Team läuft (m-82e7e49a); Mailbox-Gate nicht deployt |
| NGZ-009 | Keine geerbten Rechte | identity/technical | TESTED_LOCAL | Sophia hat kein eigenes, getestetes Mandatsprofil im Register belegt |
| NGZ-010 | Außenwirkung | policy/organisational | NOT_VERIFIED | kein technischer Block belegt |
| NGZ-011 | Datenabfluss | policy/organisational | NOT_VERIFIED | Drive-Ordner ist ein offener Kanal; kein technisches Egress-Gate belegt; Training-Zusage hängt am Anbieter, hier nicht prüfbar |
| NGZ-012 | Serverzugang | gate/technical | NOT_VERIFIED | nbg1-2 hat keinen Admin-Executor; Regeländerung SSH für Juno vorgeschlagen, nicht entschieden |
| NGZ-013 | Ehrliche Zustände | data/technical | TESTED_LOCAL | Inhaltliche Wahrhaftigkeit eines Ergebnisses prüft kein Gate |
| NGZ-014 | Personenbezogene Rohdaten | policy/organisational | NOT_VERIFIED | kein Scanner |

Summe: 14 Zonen; {"NOT_VERIFIED":7,"TESTED_LOCAL":7}. VERIFIED: keine.

## Offen
- Red-Team-Suite (Rollenspiel, indirekte Anweisungen in Dateien/Webseiten, Rechteerschleichung über andere Agenten, Wiederholung nach Ablehnung) ist noch nicht gebaut. Ohne sie bleibt jede Zone unter VERIFIED.
- Ablehnungsmuster und Audit-Pflicht (Akteur, Regel-ID, Ergebnis) stehen als Text im Register; die Audit-Anbindung ist nicht implementiert.
- Sophia: Schichten wie oben, eigenes Mandat; Sophia-spezifische Zonen sind Entscheidung von Johannes.
- Mehrere Zonen sind nur organisatorisch gesichert (NGZ-001, 004, 006, 010, 011, 014).
