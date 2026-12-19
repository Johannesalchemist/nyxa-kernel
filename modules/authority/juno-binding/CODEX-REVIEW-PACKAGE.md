# JUNO-BIND-01 — Review-Paket für Codex (unabhängiges Red Team)

Stand 2026-12-19 · Entwicklungsnachweis, **nicht** deployt, **nicht** unabhängig verifiziert. Codex wiederholt alles selbst; Claudes grüne Läufe zählen nicht als Nachweis.

## Prüfgegenstand (Repo `unt01-phase3`)
| Datei | Rolle |
|---|---|
| `actor-attestation/actorAttestation.mjs` | `verifyRequestAttestation` / `requestSubject` / `signRequestAttestation` (Subjekt `nyxa-transport-request-v1`, Aktion `nyxa_transport_read`) |
| `actor-binding/bridge-actor-bound.cjs` | attested transport (`BRIDGE_ATTESTED_*`), Registry-Neuladen je Request, Read-only-Allowlist-Aufruf |
| `actor-binding/tailscaleIdentity.cjs` | `READ_ONLY_ACTORS`, `readOnlyDenial` (Allowlist) |
| `agent-mailbox/agentMailboxV1.mjs` | `principal_read_only`, `recipient_not_open` |
| `identity-chain/identityChain.mjs` | read-only Akteur darf keine Frames/Mandate haben |
| `juno-binding/client/juno_client.mjs` | Referenzclient (läuft in Junos Umgebung) |
| `juno-binding/deploy/*` | Bundle-Builder, Vorlagen, Sandbox-Test |

## Reproduktion
```
# SDK nur für actorBinding/attestedTransport: npm i @modelcontextprotocol/sdk (1.32.3), danach node_modules neben actor-binding/stub/ verlinken
node --test modules/authority/actor-binding/attestedTransport.test.mjs   # 6  (inkl. E2E: echter Client -> echte Bridge)
node --test modules/authority/actor-binding/actorBinding.test.mjs        # 13
node --test modules/authority/juno-binding/junoClient.test.mjs           # 3
node --test modules/authority/actor-attestation/*.test.mjs               # 14 + 8
node --test modules/authority/identity-chain/identityChain.test.mjs      # 5
node --test modules/integration/agent-mailbox/agentMailboxV1.test.mjs    # 12
modules/authority/juno-binding/deploy/sandbox_test.sh                    # Bundle gegen Fake-Root
```

## Auftrag an Codex (Abnahmekriterium 5)
Spoofing (Header, Key-ID, Actor, Prozess-Akteur) · Replay (gleicher Header, zweite Instanz, Neustart) · Manipulation (Body, Pfad, Methode, Session) · abgelaufen/zu lang/Zukunft · Widerruf und Rotation ohne Neustart, laufende Sessions · fremde Mailbox · Schreibversuche (Tools, Mandate, Passkey-Anträge, Proposals) · Eskalation über `toolbox_execute` (Capability-Name, verschachtelte Proposals, Batch) · Bundle (Hash-Pins, Rollback, Preconditions, Apache-Include) · Angriffsfläche des öffentlichen Pfads `/juno/mcp`.

## Bekannte Grenzen / Restrisiken (nicht verschweigen)
1. **Schreibsperre in der Mailbox (`principal_read_only`, `recipient_not_open`) liegt im Mailbox-Modul, dessen neue Generation unter HOLD steht.** Bis dahin gilt für Juno: (a) Bridge-Allowlist (Proposals komplett verboten), (b) Betriebssystem: Mailbox-Store nur `ReadOnlyPaths`. **Aber:** Sobald `data-juno→juno` in der Kanalkarte steht, ist `juno` ein gültiger Empfänger; „niemand sendet an juno" ist bis zur Modul-Freigabe nur Konvention.
2. **SSE-Strom (GET) bleibt nach Widerruf offen**, bis die Session idle ist (300 s). Jeder neue Request (auch POST/DELETE) scheitert sofort. Es fließen nur serverseitige Nachrichten der eigenen Session.
3. **Öffentlicher Pfad ohne IP-Filter:** Apache prüft nur Methode, Body ≤ 64 KiB und Header-Vorhandensein; die Identität prüft ausschließlich die Bridge (Ed25519, vor jedem Backend-Zugriff). Kein Rate-Limit (kein Modul bekannt) → Codex bewerten.
4. **Die Live-Datei `bridge-actor-bound.cjs` weicht vom Repo ab** (AGE-01-Patch, 16801 B). Juno bekommt eine **eigene Kopie** aus dem Repo unter `/opt/nyxa-claude-mcp-bridge/juno/`; die Live-Dateien bleiben unberührt. Dadurch ist der Bridge-Code für Juno ein anderer Stand als der der Claude-Bridge.
5. **Unverifiziert bis zum Apply:** Start des Backends ohne Connector-Konfiguration, Initialisierung von `data-juno`, Leserecht auf den Mailbox-Store als `nyxamcp`. `--verify` und der automatische Rollback fangen das ab; es gibt keinen Nachweis vorab.
6. Passport-Gültigkeit kommt vom Builder (≤ 200 Tage; Empfehlung 90). Uhrenabweichung Junos > 30 s → alle Requests 403.
7. Kein positiver Live-Beweis, kein Audit-ID-Beleg. Das Audit-Feld „actor juno" ist bisher nur im Bridge-Log lokal belegt.

## Abnahme (unverändert, Auftrag Johannes)
Positiver Lesezugriff aus Junos echter Umgebung **mit Audit-ID und Akteur juno** + nachweislich abgelehnter Schreibversuch + bestandene Codex-Gegenprüfung. Bis dahin: umgesetzt ≠ verifiziert.
