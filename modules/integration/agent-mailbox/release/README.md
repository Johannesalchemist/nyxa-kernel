# INV-MAILBOX-01 – Mailbox-Release, Drift-Preflight, Deployment-Bundle (vorbereitet, NICHT installiert)

Invariante: Eine Agentensitzung muss den gültigen Mailbox-Vertrag selbstständig entdecken, seine Kompatibilität prüfen und autorisierte Übergaben mit verifiziertem Readback durchführen können – unabhängig davon, woran sich Ari oder Claude aus früheren Unterhaltungen erinnern. Ergänzt INV-HANDOFF-01.

Status: Deployment HOLD. Live-SUPERSEDED HOLD. Keine Rechteerweiterung nötig.

## 1. Was gebaut wird (und was nicht)

| Komponente | Live (Server B) | Quelle im Repo | Reproduzierbar? |
| --- | --- | --- | --- |
| `dist/toolbox/agentMailboxV1.js` | 98be5810… = Commit `8621327` (2026-11-30) | `agentMailboxV1.mjs` (1:1-Kopie, keine Abhängigkeit außer `node:`) | **ja** – `buildRelease.mjs`, zwei Builds identisch (Test) |
| `/opt/nyxa-mailbox-worker/workerCore.mjs` | 0240fd17… = Commit `fbf6316` (2026-12-08) | `mailbox-worker/workerCore.mjs` (HEAD `1016a8d`) | Datei ja; eigenes späteres Bundle |
| `…/worker.mjs` | b7fd78b7… = `13fc489` | unverändert, identisch mit HEAD | identisch |
| `…/runner.mjs` | 617d0498… = Commit `6295076` (2026-12-09) | HEAD `37b99b3` braucht zusätzlich `vectorRun.mjs` | eigenes späteres Bundle |
| `dist/server.js` 5ad52617…, `registry.js` 6e27fe86…, `toolPolicy.js` 27b43794… | Ergebnis der Patch-Kette (letzter bekannter Schritt: `admin-status/install/nyxa-admin-receipt-status.sh`, `NEW_SERVER`/`NEW_REG` = diese Hashes) | **keine tsc-Ausgabe aus diesem Repo**: Basis-`dist` + hash-gepinnte Patches (`install/*patch*.py`) | **nein, derzeit nicht aus eigenen Eingaben** |

Befund zum Trio: Der Basis-Build liegt in `/opt/nyxa-governed-memory-mcp-dev` (Quelle `src/server.ts` u. a., Stand Okt 2026, für `jo` nicht lesbar) und wurde danach nur noch per Patch verändert; `/opt/nyxa-governed-memory-mcp/dist` ist eine andere, ältere Basis (`server.js` 4be46e9d…, kein `toolbox/registry.js`). Ein vollständiger Neubau von `server.js`/`registry.js`/`toolPolicy.js` ist damit ohne Zugriff auf die Dev-Basis nicht möglich, und ein Quellvergleich wäre nicht aussagekräftig. Gesichert ist: (a) die Live-Hashes sind die dokumentierten Ausgaben des letzten Patch-Schritts, (b) dieses Bundle ändert das Trio nicht und bricht ab (Exit 4), falls es sich verändert hat. Eine Mailbox-v2-Änderung am Trio ist nicht nötig: `server.js` ruft `sendMessage/planTransition/transition/inbox/radius` mit unveränderter Signatur und denselben ctx-Feldern auf; `query` wird unverändert durchgereicht (siehe `release.test.mjs`).

## 2. Reproduzierbarer Build

```
node release/buildRelease.mjs <repo> <commit> <outDir>     # nur Git-Objekte, kein Arbeitsverzeichnis, keine Zeitstempel
python3 -I install/build_mailbox_v2_bundle.py <outDir> <bundle.sh>
```
- Festgehalten im `release-manifest.json`: Quell-Commit, Pfad, Bytes, SHA256, Node-Major (22; live läuft v22.23.3), Abhängigkeiten (keine, geprüft), Zustandsliste, `contract_sha256` (wie die Runtime ihn über `{query:{contract:true}}` liefert), Lineage aller Mailbox-Generationen mit Hash, `manifest_sha256`.
- Zwei unabhängige Builds (andere Verzeichnisse, anderes cwd) ergeben identische Artefakte und Manifeste. Das Bundle selbst ist ebenfalls reproduzierbar (zweimal erzeugt: gleiche SHA256).
- Release `1ba037b`: Artefakt 504538e2…, 27638 Bytes, `contract_sha256` a7948ed6…, Manifest 0f5f2212…, Bundle d28082ad….

## 3. Bundle `build_mailbox_v2_bundle.py` (nicht installiert)

Nur `dist/toolbox/agentMailboxV1.js`. Vorbedingungen mit Abbruch bei Abweichung (Exit 4): Modul 98be5810…, `server.js` 5ad52617…, `registry.js` 6e27fe86…, `toolPolicy.js` 27b43794…. Ablauf: Payload-Hash, `node --check`, Verhaltens-Smoke (SUPERSEDED/ACKNOWLEDGED vorhanden, Vertrag mit Hash, alle von `server.js` genutzten Exporte), Backup (Hash geprüft), Install mit Besitzer/Modus, Hash-Nachweis, Neustart aller Runtime-Consumer (gemeinsame Lib), bei Fehler automatischer Rollback.
`--verify`: Hash des Moduls, Trio unverändert, Units aktiv. `--rollback`: stellt Backup wieder her, **verweigert (Exit 9)**, wenn v2-Zustandsereignisse (ACKNOWLEDGED/SUPERSEDED) existieren, weil die alte Generation sie nicht lesen kann (Test belegt: alt → BROKEN); Override nur explizit.
Worker-Komponenten: separates, späteres Bundle (strikt sequenziell).

## 4. Kompatibilität (lokal belegt, `release.test.mjs`)

- Store der alten Generation wird unverändert gelesen (gleicher Head), die Kette läuft mit der neuen weiter; v1-Zustände, die die neue Generation schreibt, bleiben für die alte lesbar.
- Nachrichten-IDs und `message_sha256` sind generationsübergreifend identisch (Outbox-IDs bleiben gültig).
- Reproduktion der sechs ESCALATEs: Die Live-Generation lehnt die SUPERSEDED-Payload (mit `superseded_by`) als `payload_invalid` ab (Schlüssel unbekannt, wird vor dem Zustand geprüft), ohne den Schlüssel als `state_invalid`. In beiden Fällen ist der Radius unbekannt (`undefined`) und das Gate eskaliert C5. Die Ziel-Generation liefert für dieselbe Payload Radius 1. Das bleibt eine lokale Reproduktion; die einzelnen Live-Fehlercodes sind im Audit nicht gespeichert.
- Nicht lokal prüfbar: Mandate, Actor-Binding-Datei (`/etc/nyxa-agent-channels.json`, unverändert, wird nicht angefasst), Audit-Kette und das Ratenlimit `actor_action_rate_exceeded` – sie liegen im Gate in `server.js`/`governed-dev`, nicht im Mailbox-Modul. Das Bundle ändert diese Teile nicht (Trio-Hashes werden vorab geprüft). Nachweis nach Deployment nur live.
- Getestet: Versand, Readback, ACKNOWLEDGED (nur Notice, nur Empfänger), SUPERSEDED (Nachfolger Pflicht, danach terminal), ungültige/abgeschnittene/fehlende Heads, unberechtigte Transitionen, Kappe von 100 offenen Nachrichten (nicht angehoben).

## 5. Drift-Preflight (`mailboxPreflight.mjs`)

Nutzt nur die bereits autorisierten Lesepfade (`nyxa.agent.inbox {query:{contract:true}}`, `toolbox_list.registry`). Ergebnis `OK | DRIFT | DRIFT_BLOCKING` mit benannten Befunden: `runtime_older_generation` (nennt Live- und Ziel-Commit), `runtime_artifact_unknown` (blockiert), `contract_not_served`, `contract_sha_mismatch` (blockiert), `state_unknown_to_runtime` (je Zustand), dazu Feature-Flags. `allow(verdict, "superseded")` verweigert lokal, bevor ein Gate-Aufruf entsteht. `diagnoseRefusal` trennt `state_unknown_to_runtime`, `head_missing`, `head_stale_or_truncated`, `not_permitted_for_role`, `transition_not_allowed_from_state` und `other_or_effect_radius_unknown`, ohne die Gate-Entscheidung zu verändern.
Einbindung: `handoffOutbox.attempt(…, {send, readback, preflight})` – ein blockierender Befund hält den Eintrag PENDING (nichts geht verloren, nichts wird gesendet); ohne `preflight` unverändertes Verhalten.

### Sitzungsstart (Vorschlag, braucht die Zustimmung des Owners, da `AGENTS.md` verbindlich ist)
Startsequenz-Schritt für jeden Agenten vor der ersten Mailbox-Aktion: (1) Vertrag lesen: `nyxa.agent.inbox {query:{contract:true}}`; (2) `toolbox_list` → `registry.components[mailbox]` und `epoch` lesen; (3) `runPreflight` mit dem Release-Manifest des Repo-Stands ausführen; (4) bei `DRIFT*` die Befunde melden statt zu raten; (5) v2-Funktionen nur nutzen, wenn `features[...]` wahr ist.
Serverseitiger Ausbau (nach Deployment, braucht Änderung am Trio): `runtime_release` (Commit, Modul-Hash, Vertrags-Hash) in jeder `nyxa.agent.inbox`-Antwort und der Grund der Ablehnung im Audit-Detail.

## 6. Offen
- Unabhängiger Codex-Review (Paket: `CODEX-REVIEW-PACKAGE-MAILBOX-V2.md`): Codex hat einen veralteten Snapshot (af81a640…); ein neuer Snapshot braucht ein Admin-Bundle mit Passkey (Owner-Entscheid).
- Basis-`dist` des Trios (Dev-Baum) ist für `jo` nicht lesbar; ein Neubau braucht eine freigegebene Leseform oder einen governten Hash-/Manifest-Export der Dev-Basis.
- Worker-Bundle (`workerCore`, `runner` + `vectorRun.mjs`), Server-Patch für `runtime_release` und Audit-Diagnose.
- Abnahme erst nach Deployment durch verifizierten Effekt: `{contract:true}` liefert den Vertrag; ACKNOWLEDGED auf Probe-Notice und SUPERSEDED auf Probe-Paar mit Readback.
