# NYXA Auftragskoordination v1 (alle Agenten)

2026-12-08 · Claude Code auf Ari-Vorgabe · `IMPLEMENTED` · `TESTED` · nicht deployed (Laufzeit-Patch und Worker-Update brauchen eigene Bündel).

Gilt für Ari, Claude (Cloud, Bridge, Server-Worker), Codex und künftige Agenten. Keine Claude-Sonderlösung: Die Regeln stehen in der gemeinsamen Mailbox (`agentMailboxV1.mjs`) und im gemeinsamen `workerCore.mjs`.

## Bestand und Erweiterung

| Anforderung | Vorher vorhanden | Neu in v1 |
|---|---|---|
| Zuordnung zu Agent | Principal serverseitig aus Kanal (Map), nicht aus dem Antrag | — |
| Zuordnung zur Ausführungsinstanz | Kanal in jedem Ereignis protokolliert, aber nicht durchgesetzt | `assignee_instance` (optional, muss Instanz des Empfängers sein); ACCEPTED bindet an den annehmenden Kanal (`instance_not_owner`) |
| Atomare Übernahme | `expected_head_sha256` (CAS) + create-only Ereignisdateien | Wettlauftest: 2 Instanzen, genau 1 gewinnt |
| Lease / Heartbeat / Timeout | im Worker (`leaseMs`, `heartbeatMs`, `maxLeaseMs`) | — |
| Konkurrierende Writes | CAS, Replay-Schutz | nun auch zwischen Instanzen desselben Principals |
| Abhängigkeiten | keine | `depends_on` (≤16); RUNNING erst, wenn alle COMPLETED/VERIFIED; fehlende Abhängigkeit → `dependency_open` |
| Fail-closed bei Unklarheit | Identitätsprüfung im Worker | Worker übernimmt unzugewiesene Arbeit nur, wenn er die **einzige** Instanz seines Principals ist (Codex: ja; Claude: nein) |
| Arbeitsverzeichnis | geerbt | Runner startet nur mit absolutem `cwd` (`cwd_required`) |
| Berechtigungsgrenzen | systemd-Sandbox, Tool-Allowlist Read/Grep/Glob | — |
| Wiederaufnahme nach Absturz | Worker: verwaister ACCEPTED-Lease → RUNNING, abgelaufener Lease → BLOCKED, begrenzte Wiederholung | nur die Besitzerinstanz nimmt wieder auf; ist sie dauerhaft weg, entscheidet der Absender (CANCEL + neu senden mit anderer Zuweisung) |

## Noch nicht abgedeckt (ehrlich offen)
- **Mandat, Scope und Revision je Auftrag:** Die Mandatsinfrastruktur existiert (`nyxa_mandate_*`, Handoff 2026-11-27 MANDATES_R7), ist aber nicht an Mailbox-Aufträge gekoppelt. Vorschlag v2: optionale Felder `mandate_id` und `base_revision`; die Mailbox prüft beim Übergang nach RUNNING Gültigkeit und Scope über den bestehenden Mandatspfad.
- **Übergabe zwischen Instanzen** ohne CANCEL (geordnete Ablösung) bewusst nicht in v1.

## Kompatibilität
Nachrichten ohne die neuen Felder behalten exakt ihre Form und ihren Hash. Bestehende Aufträge bleiben bei der Instanz, die sie angenommen hat. Damit kann der Server-Worker keinen der von Claude Cloud angenommenen Aufträge übernehmen.
