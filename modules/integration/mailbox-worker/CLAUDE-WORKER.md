# Claude-Worker (P0 Kommunikationsreparatur, 2026-12-08)

Zwilling des Codex-Workers, gleicher Kern (`workerCore.mjs`), eigene Identität:

| Instanz | Kanal (by_channel im Event) | Principal | Actor |
|---|---|---|---|
| Claude Cloud-Session | data-claude-epoch-20261106 | claude | claude |
| Claude Bridge | data-claude-bridge-bound | claude | claude |
| **Claude Server-Worker** | **data-claude-worker** | claude | claude-worker |
| Codex Server-Worker | data-codex-worker | codex | codex-worker |

## Eigenschaften (Tests: `claudeWorker.test.mjs`)
- Atomare Annahme: jede Transition mit `expected_head_sha256`; verlorene Rennen werden gezählt, nie überschrieben.
- Lease 15 min, verlängert nur durch frischen Heartbeat (`results/<id>.hb`, Runner alle 30 s), harte Obergrenze 60 min → BLOCKED.
- Idempotenz: Nonce pro Job an RUNNING-Head gebunden; kein Doppel-Dispatch, Budget nur einmal.
- Budget: höchstens 10 Läufe/Tag, unlesbares Budget = erschöpft.
- Kill-Switch: Datei `/var/lib/nyxa-claude-spool/STOP` stoppt vor jedem Lesen/Schreiben.
- **Shadow per Default**: schreibt nichts, bis die Unit `NYXA_CLAUDE_WORKER_LIVE=1` setzt.
- Runner: `claude -p`, nur Read/Grep/Glob; Bash, Edit, Write, Web, Task explizit verboten; Credential-Scan fail-closed; Timeout 10 min.

## Installation (nur über Human Gate, nicht ausgeführt)
1. Benutzer `nyxa-claude` (Home /var/lib/nyxa-claude), Spool `/var/lib/nyxa-claude-spool/{jobs,results}` wie Codex-Spool.
2. Kanal-Map: `"data-claude-worker": "claude"` in `/etc/nyxa-agent-channels.json`; Datenverzeichnis anlegen.
3. Claude Code nach `/opt/nyxa-claude-runner` (npm, gepinnte Version).
4. **Blocker Johannes:** Anmeldung des Runners (`claude setup-token` als nyxa-claude) – Credential nie im Chat.
5. Units `nyxa-claude-worker.{service,timer}`, `nyxa-claude-runner.{service,path}` aktivieren; Shadow-Journal prüfen; danach LIVE=1 per eigenem Gate.
