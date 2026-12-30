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

## Korrekturen nach Codex m-ee5b5df0 (30.12.2026, nicht installiert, Nachprüfung offen)
- Proxy-Zustand `static` gilt als aus, aber nur für `nyxa-claude-proxy.service` und nur, solange er inaktiv ist (`off()`).
- Der Codex-Läufer `runner.mjs` wird vom Claude-Paket nicht mehr angefasst. Die Prüfung auf Zugangsdaten liegt eigenständig in `leakScan.mjs`; ein Test hält beide Kopien gleich.
- Vorhandene Konten und Gruppen werden vor dem ersten Schreibzugriff geprüft und nur übernommen, wenn sie genau den eigenen entsprechen (`account_ok()`, `proxy_group_ok()`).
- Abgeschnittene Antworten gelten als Fehler. Der Abholer wartet nicht mehr auf die alte Anmeldedatei; seine Unit ist jetzt Teil von Paket, Sicherung und Rücknahme.
- Zusätzlich gefunden: `heartbeat.mjs` fehlte im Codex-Bindungspaket. Es folgt jetzt den Importen des Läufers.
- Nicht getestet: apply, verify und rollback auf einem echten System.
