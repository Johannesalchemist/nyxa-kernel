# Sophia-direkt: Entwurf `POST /api/room/sophia` (nur Entwurf, nichts deployt)

Auslöser (Owner): Die App soll nur mit Sophia sprechen, nicht über den Mehr-Agenten-Room. Der Endpunkt lebt im bestehenden Room-Server (`/opt/thechat/apps/console/api/server.js`), nicht als eigener Dienst.

## Befund (read-only, `server.js` Stand B, Zeilen 2504 ff.)
`/api/room/message` macht pro Nachricht:
1. `orchestratorPick` (eigener LLM-Call), danach `['sophia', ...bis zu 2 Personas]`.
2. Pro Agent sequentiell: Kontext aus globalem `roomHistory.slice(-14)`, `getUserMemories(userName)`, `loadAgentContext`, bei Sophia zwei Bridge-Reads (`/v1/ceo-context`, `/v1/self-inspect`, je 2,8 s Timeout), dann `anthropicCall(..., 'claude-sonnet-4-6', 512)` (Fallback `gpt-4.1-mini`, 20 s).
3. Nebenwirkungen pro Antwort: `roomHistory.push`, `forestWriter.logInteraction/extractObservation`, `onAgentResponse` (Tool-Bridge), `archivist.writeTask`, danach `distillMemories` (schreibt Gedächtnis).
Ursache der Wartezeit ist plausibel die Kette Orchestrator + bis zu drei sequentielle Calls; nicht gemessen.

## Soll
- Genau ein Sophia-Call. Kein Orchestrator, keine Personas.
- Kontext je Geräte-Identität (letzte N Nachrichten in eigener Map, begrenzt, nicht im globalen `roomHistory`, für andere Room-Nutzer unsichtbar).
- Gedächtnis nur lesend. Kein `distillMemories`, keine Schreibzugriffe auf `memoryStore.json` aus dem Mobilpfad, bis der Gedächtnis-Pilot (Nonce, Neustart, Negativtest mit Fremdnutzern) bestanden ist.
- Keine Tool-Bridge: kein `onAgentResponse`. Antwort ist reine Konversation (`effectAuthorized:false`, wie bisher im Control-Event).
- Bridge-Reads wie bisher (read-only), parallel; bei Ausfall HOLD/UNKNOWN-Hinweis im Prompt, keine Behauptungen.
- Gesamt-Timeout serverseitig kürzer als das der App; bei Überschreitung `504 {error:"sophia_timeout"}` statt Verbindungsabbruch.
- Antwortformat kompatibel: `{ok, responses:[{agent:"Sophia", agentKey:"sophia", message, timestamp}], source:"NYXA_SOPHIA_BRAIN"}`.

## Schnittstelle (Skizze, nicht angewendet)
```
POST /api/room/sophia   (requireAuth, Service-Identität des Gateways)
body: { message: string, device_id: string(64 hex) }   // device_id vom Gateway aus dem verifizierten Grant gesetzt, nie vom Client
res : { ok, responses:[...], source, latency_ms }
```
- `device_id` kommt nur vom Gateway (signierte Anfrage bereits geprüft); der Room vertraut ausschließlich der Service-Identität.
- Eingabe: Länge begrenzt (z. B. 4000 Zeichen), leere Nachricht 400.
- Kein Stammtisch-/Jeff-Intercept in diesem Pfad.

## Tests (vor jeder Aktivierung, Dev/Shadow)
1. Genau ein LLM-Call pro Anfrage (Mock zählt Aufrufe), kein Orchestrator-Call.
2. Kein Schreiben in `roomHistory`, `memoryStore.json`, `forestWriter`, `onAgentResponse`.
3. Verlaufstrennung: zwei `device_id` sehen den Kontext des jeweils anderen nicht; Room-Nutzer sehen mobile Nachrichten nicht in `/api/room/history`.
4. Timeout: langsamer Mock führt zu 504 innerhalb der Grenze.
5. Bridge-Ausfall führt zu HOLD-Hinweis ohne erfundene CEO-/SelfModel-Aussagen.
6. Fremde Identität ohne Service-Token: 401/403.

## Aktivierung (nur mit Freigabe)
1. Patch an `server.js` plus Test in governtem Admin-Bundle (`--apply/--verify/--rollback`, Backup der Originaldatei, Hash-Check), Passkey durch Owner (Link https://auth.future24.eu mit Request-ID, Hash-Präfix, Ablauf).
2. Gateway-Umstellung (`/api/room/message` auf `/api/room/sophia`) als separater, ebenfalls governter Schritt; Rollback = alter Pfad.
3. Abnahme = Wirkungsnachweis: echte Sophia-Antwort in der App, gemessene Latenz, Negativtest.

## Offene Punkte
- Verlaufsspeicher: nur im Arbeitsspeicher (geht bei Neustart verloren) oder persistent? Persistenz berührt Datenschutz/Gedächtnis-Governance, daher erst nach Pilot.
- Maximalgröße/Anzahl der Geräteverläufe und Bereinigung.
- Modell/Tokens: unverändert `claude-sonnet-4-6`, 512 Tokens (Owner-Entscheid, falls längere Antworten gewünscht).
- Prüfung durch Codex vor Bundle.
