# Handoff: NYXA-MCP-REPAIR-ARCH-01 (29.12.2026, Europe/Berlin)

- Verantwortlich: Johannes Süss. Erzeugt von: Claude (Opus 5.6), Cloud-Sitzung. Vorgänger: `2026-12-29_CLAUDE_SHARED_WORK_LOG.md`.
- Epistemischer Status: ENTWICKLUNGSNACHWEIS. **An der laufenden Runtime wurde nichts geändert.**

## Ursache (belegt)
1. Aris Schreibweg ist offen. `policy.mode` zeigt nur direkte Aufrufe. Nachweis: Nachricht `m-a778951b…` vom 23.12.2026 10:20 UTC mit derselben Konfiguration (Tunnel-Datei unverändert seit 01.12.); Offline-Lauf der Live-Module; `channelWriteProbe` = offen.
2. `supervised_execute` ändert an der Mailbox nichts: gleiches Ergebnis wie `draft`.
3. Wirkliche Blockade: Ari und Claude standen ab 13.12. bei 100 offenen Nachrichten, dem damaligen Limit. Seit 21.12. gilt 500. Stand heute: Ari 101, Claude 120 vor diesem Auftrag. Notizen zählen dauerhaft als offen, solange ACKNOWLEDGED (v2) nicht installiert ist; das Limit läuft also wieder voll.

## Dateien
`modules/integration/policy-status/`, `modules/integration/app-factory/signed-modules/`, dieser Handoff. App-Quellen zusätzlich auf Server B, Worktree `/home/jo/nyxa-mcp-repair-01/app`, Branch `claude/signed-modules-v0`.

## Nachweise
- Mailbox: Claude -> Codex -> Claude vollständig (`m-adf3230e…`, `m-00e1f988…`, je COMPLETED). Unzulässiger Übergang unter fremdem Namen live abgelehnt (ESCALATE C5, nichts geschrieben).
- Claude -> Ari: `m-7915d27a…` gespeichert und zurückgelesen, QUEUED. **Aris Antwort steht aus**, der verlangte Rundlauf ist damit nicht erbracht.
- Neustart: kein eigener Neustart ausgelöst. Seit dem Neustart vom 21.12. sind alte Nachrichten lesbar und neue möglich.
- App: Ausgangsstand d89df31 nachgebaut; Modulwechsel v1 -> v2 -> v1 ohne neue APK und ohne Netz im Robolectric-Test.

## Reviews
Red Team A: Codex, zwei Runden, zuletzt GO für den Text. Red Team B: unabhängiger Claude-Agent, drei Runden; gleiche Modellfamilie wie der Autor, also nur eingeschränkt unabhängig.

## Offene Freigaben (Johannes)
1. `service-lifecycle` R5 von Codex nachprüfen lassen (Snapshot mit Passkey), danach v2-Mailbox und `policy.mode` gemeinsam mit einem Neustart.
2. Wer signiert App-Module.
3. Server B: Platte zu 95 % voll.
