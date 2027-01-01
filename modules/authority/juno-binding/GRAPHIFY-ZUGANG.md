# JUNO-BIND-01: fester Lesezugriff und Graphify (Entwurf, 01.01.2027)

Status: ENTWICKLUNGSNACHWEIS. Nicht installiert, nicht von Codex geprüft. Auftrag: Juno (Übergabeordner, 01.01.2027), Jo hat sie angewiesen.

## Was diese Änderung tut
`actor-binding/tailscaleIdentity.cjs`: Der schreibgeschützte Akteur `juno` darf `nyxa_read_file` aufrufen, aber nur mit genau einem Argument `path` und nur mit einem von drei **exakten** Pfaden (Zeichenvergleich, keine Normalisierung, kein Präfix, kein Platzhalter):
- `governed-dev:/experiments/artifact-exchange/ARBEITSLISTE.md`
- `governed-dev:/experiments/artifact-exchange/status/ORCHESTRATOR.md`
- `governed-dev:/experiments/artifact-exchange/interfaces/TEAMREGELN.md`

Alles andere: `read_only_actor_path_denied`, vor dem Backend. Kein Senderecht, keine neuen Tools, kein neuer Dienst. Einen Pfad hinzuzufügen ist eine geprüfte Codeänderung, keine Einstellung zur Laufzeit.

## Was das NICHT löst: Graphify
Die Karte liegt unter `/home/jo/nyxa-graph` auf Server B, außerhalb von `governed-dev`. `nyxa_read_file` kommt dort nicht hin, und ich erweitere dessen Wurzel nicht still. Optionen:
1. **Empfohlen:** Der Handlauf `run.sh` legt nach jedem Refresh einen Bericht der Karte (Umfang, Stand, Bausteine) als Textdatei nach `governed-dev:/experiments/artifact-exchange/graph/`. Dann genügt ein weiterer exakter Pfad in der Liste. Änderung eines Skripts auf Server B: braucht Jos Ja, Dateiname noch nicht festgelegt (ich kenne die Ausgabe von Graphify nicht aus eigener Prüfung).
2. Eigene lesende Capability für Graphify-Abfragen im Toolbox: größerer Eingriff in die Laufzeit (Passkey-Bundle, Codex-Prüfung), erst wenn 1 nicht reicht.

## Tests (lokal, Entwicklungsnachweis)
`actorBinding.test.mjs` 16/16 (neu: drei erlaubte Pfade werden mit Akteur `juno` weitergeleitet; sechs Verweigerungen: fremder Pfad, `..`, Schrägstrich am Ende, Pfad außerhalb von governed-dev, zusätzliches Argument, leeres Argument). `attestedTransport.test.mjs` 9/9, `depthFailClosed.test.mjs` 3/3. Gegenprobe: Mit der alten Logik schlägt der Test fehl. Abhängigkeit `@modelcontextprotocol/sdk` 1.32.3 lag nur im Scratch-Verzeichnis, nicht im Repo.
Nicht getestet: echter Lesezugriff von Junos Umgebung aus (Akteur `juno` im Audit). Das geht erst nach dem Einbau.

## Einbau (noch nicht ausgelöst)
Snapshot mit Commit, Codex-Nachprüfung, dann Jos Passkey im Einreichmoment (15-Minuten-Fenster). Der Bridge-Code wird von der vorhandenen Juno-Bridge geladen; ob ein Neustart nötig ist, steht im Einbaupaket und ist hier nicht geklärt.
