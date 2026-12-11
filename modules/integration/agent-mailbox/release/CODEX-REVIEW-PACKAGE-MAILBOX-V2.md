# Codex-Review-Paket MAILBOX-DRIFT-01 (Entwurf, nicht übergeben)

Auftrag: unabhängiger Review von Build, Sicherheitsgrenzen, Migrationsfähigkeit und Rollback des vorbereiteten Mailbox-Bundles. Kein Deployment, keine Live-Aktion.

Prüfgegenstand (im Repo, Commit des Review-Snapshots eintragen):
- `modules/integration/agent-mailbox/release/{buildRelease.mjs, mailboxPreflight.mjs, release.test.mjs, bundle.test.mjs, README.md}`
- `modules/integration/agent-mailbox/install/build_mailbox_v2_bundle.py`
- `modules/integration/agent-mailbox/handoffOutbox.mjs` (optionaler `preflight`-Haken)
- Zielgeneration: `modules/integration/agent-mailbox/agentMailboxV1.mjs` @ `1ba037b` (SHA256 504538e2…)

Prüffragen:
1. Build: Ist `buildRelease.mjs` wirklich unabhängig von Arbeitsverzeichnis, Zeit und Pfad? Ist die Behauptung "keine externe Abhängigkeit" belastbar (Import-Prüfung)? Stimmt `contract_sha256` mit dem überein, was die Runtime liefert?
2. Sicherheitsgrenzen: Erweitert Bundle oder Preflight irgendeine Berechtigung? Kann das Bundle das Trio (`server.js`, `registry.js`, `toolPolicy.js`), die Channel-Map, Mandate oder Audit-Daten verändern? Kann `preflight` Governance-Entscheidungen umgehen (soll nur lesen und lokal blockieren)?
3. Migrationsfähigkeit: Stimmt die Kompatibilitätsaussage (alte Stores lesbar, IDs/Hashes gleich, Kette läuft weiter)? Was passiert mit Nachrichten in-flight beim Neustart?
4. Rollback: Ist die Verweigerung bei v2-Zustandsereignissen vollständig (Event-Format `e-NNNN.json`, `"state":"ACKNOWLEDGED|SUPERSEDED"`)? Gibt es Pfade, auf denen Backup/Install/Restore den Besitzer, Modus oder die Atomarität verletzen? Ist die Reihenfolge Backup → Install → Hash → Restart → Auto-Rollback korrekt?
5. Lücken: Welche Teile sind lokal nicht prüfbar (Gate/Rate-Limit/Mandate/Audit-Kette) und was fehlt für einen Live-Nachweis?

Ausdrücklich nicht Gegenstand: SUPERSEDED live, Worker-Bundle, Server-Patch. Review-Ergebnis ist eine fachliche Bewertung, kein Deployment-GO.

Voraussetzung: Codex-Snapshot muss den Review-Commit enthalten (derzeit af81a640…, veraltet). Ein neuer Snapshot braucht eine Owner-Entscheidung (Admin-Bundle mit Passkey).
