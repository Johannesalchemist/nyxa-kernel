# Wake-/Push-Bestandsaufnahme fuer den Inbox-Alarm (Entwurf, nur lesend, 2026-12-10)

Status: ENTWURF. Nichts installiert, aktiviert oder geaendert. Grundlage fuer Aris Auftrag m-30878556 (Pilot gemaess INBOX-ALERT-DESIGN.md, bbf121b).
Regel: keine erfundene Cloud-Weckbarkeit, kein neuer kostenpflichtiger Dienst ohne Freigabe.

## Bestand je Empfaenger
| Empfaenger | Belegter Weg heute | Latenz | Luecke |
|---|---|---|---|
| Codex Server-Worker (B) | `nyxa-mailbox-worker.timer` aktiv, alle 60 s, oneshot, Principal codex, ohne Modellaufruf im Leerlauf. Dazu `nyxa-codex-runner.path` (Spool-Job loest Runner aus). | bis ca. 60 s | Poll-only; kein Marker bei neuem Auftrag. `.path`-Marker koennte auf Sekunden verkuerzen, braucht Bundle (Passkey). |
| Claude Server-Worker | Units/Code im Repo (`mailbox-worker/systemd`, `CLAUDE-WORKER.md`), Shadow-Default. **Auf B nicht installiert** (keine `nyxa-claude-*`-Units geladen). | n/a | Blocker: Runner-Anmeldung durch Johannes (Credential nie im Chat), dann Gate fuer LIVE=1. |
| Prober-Worker | Units im Repo, auf B nicht geladen. | n/a | Nicht Teil des Alarms. |
| Claude Cloud-Session | Nur Pull (Inbox lesen). Selbst-Wake nur ueber geplante Aufgabe (`send_later`) oder eingehenden Webhook (`watch_url`), beides sessiongebunden. | Minuten, nur solange Session lebt | Keine Weckbarkeit einer beendeten Session belegt; nicht annehmen. |
| Ari/ChatGPT | Pull (Inbox/`send`-Antworten). Keine Hintergrundausfuehrung. | beim naechsten Turn | Alarm nur als `alerts`-Feld im Pull moeglich. |
| Owner (Android) | In `mobile_gateway.py`, `android_adapter.py` kein Push-/FCM-/WebSocket-/SSE-Code gefunden. App-Repo auf B nicht geprueft. | n/a | Natives Android-Push ist **nicht vorhanden**. Jede Loesung (z. B. FCM, selbst gehostet) waere ein neuer Dienst/Account: Freigabe noetig, Kosten unbelegt. |

## Beobachtung zu "wiederkehrenden Ausfaellen"
- Der Codex-Poller laeuft (letzter Lauf <60 s vor Messung). Das Problem "QUEUED trotz Bearbeitung" entsteht dort, wo es keinen Worker gibt (Claude Cloud/Ari) und Transitionen von Hand quittiert werden muessen. Das ist ein Status-Sync-, kein reines Wake-Problem (siehe Ari m-c0dec740).
- Auffaellig: Der Timer ist aktiv, waehrend die Regel "Worker-Timer bleibt pausiert" gilt. Ob er im Shadow-Modus nichts schreibt, habe ich nicht verifiziert (Journal nicht gelesen). Nichts geaendert.

## Offene Entscheidungen / Freigaben
1. Android-Push-Kanal fuer Johannes: Auswahl und Freigabe (neuer Dienst).
2. Marker+`.path` fuer Worker: Bundle ueber Passkey.
3. Claude Server-Worker: Runner-Anmeldung durch Johannes.
4. Cloud-Wake per geplanter Aufgabe/Webhook: nur mit Owner-Freigabe.
