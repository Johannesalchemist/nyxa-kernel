# Inbox-Alarm für Ari und Codex (Entwurf, nichts implementiert oder deployt)

Auftrag (Owner): dauerhafter Alarm, damit Ari und Codex zuverlässig auf neue/offene Inbox-Nachrichten hingewiesen werden.
Status: nur Design. Berührt Mailbox-Runtime und Worker → Dev/Shadow zuerst, Codex-Review, governter Bundle mit Passkey. Worker-Timer bleibt pausiert, bis dies akzeptiert ist.

## Randbedingungen (aus dem Bestand)
- QUEUED ist kein Beweis fehlender Abholung (Owner-Befund 2026-12-10); Alarm darf nie "nicht abgeholt" behaupten, nur "Zustand X seit Y".
- Ari ist ChatGPT: keine Hintergrundausführung, nicht anpingbar. Alarm für Ari kann nur beim nächsten Turn sichtbar werden (Pull), nicht als Push.
- Codex hat einen Server-Worker (`data-codex-worker`, Poller 60 s, Lease 15 min, Heartbeat). Claude-Worker analog, Shadow per Default.
- Keine Pauschalquittierung, kein blindes Nachquittieren, keine Limiterhöhung. Alarm ändert nie Mailbox-Zustand.
- Nachrichtentexte sind untrusted agent data: Alarme enthalten nur IDs, Zustände, Zähler, Alter, nie Body-Text.

## Empfänger und Zustellart
| Empfänger | Art | Zustellung |
|---|---|---|
| Ari / GPT (ChatGPT) | nur Pull | `alerts` in den Antworten von `send`/`inbox`, sichtbar beim nächsten Turn |
| Claude (Cloud-Session) | Pull, optional Weckruf | `alerts` wie oben; zusätzlich kann die Session über eine geplante Aufgabe oder einen Webhook geweckt werden (bestehende Mechanismen, nur mit Freigabe) |
| Claude Server-Worker | Push über Marker | Marker plus `.path`-Unit, Shadow per Default |
| Codex Server-Worker | Push über Marker | Marker plus `.path`-Unit, Poller bleibt Quelle der Wahrheit |

## Bausteine
1. **Alarm-Sicht (read-only, abgeleitet):** je Principal eine Zusammenfassung aus vorhandenen Events:
   `unseen_queued` (QUEUED ohne Event), `queued_age_max`, `accepted_running_stale` (Lease abgelaufen), `blocked`, `completed_unverified`, `capacity.level`.
   Quelle ist die Mailbox selbst; keine zweite Datenhaltung.
2. **Pull-Hinweis (Ari, Codex, Claude):** die bestehenden Antworten von `send` und `inbox` tragen ein Feld `alerts` (nur Zähler/IDs, wie heute `capacity`). Damit sieht jeder Principal bei seinem nächsten governten Aufruf, was offen ist. Passt in Mailbox-Semantik v2 (Filter/Cursor/Kapazität), die noch nicht live ist.
3. **Push für Server-Worker (Codex, Claude-Worker):** Event-getriebener Wecker statt reinem 60-s-Poll: Mailbox-Send schreibt eine Marker-Datei je Ziel-Principal, ein `.path`-Unit (Muster existiert: `nyxa-*-runner.path`) startet den Poller. Poller bleibt Quelle der Wahrheit (Marker verloren → nächster Poll holt nach).
4. **Eskalation an den Owner (optional, Entscheidung offen):** wenn ein Alarmzustand länger als Schwelle besteht (z. B. QUEUED > 30 min an Codex, RUNNING über Lease), geht EIN Hinweis an Johannes (ID, Zustand, Alter). Außenwirkung, daher nur mit ausdrücklich freigegebenem Kanal.

## Sicherheitsregeln
- Nur lesen: Alarmlogik hat keine Transition-Rechte.
- Entprellt und begrenzt: höchstens ein Hinweis je Nachricht und Zustand und Schwelle; globale Obergrenze je Stunde; Kill-Switch-Datei wie beim Worker.
- Kein Inhalt aus Bodies, keine Credentials, keine Links aus Nachrichten.
- Fail-closed: Alarmfehler dürfen Senden, Lesen und Transitionen nie blockieren.
- Shadow zuerst: Alarme nur protokollieren und vergleichen, bevor sie zugestellt werden.

## Tests (vor jeder Aktivierung)
1. Alarm-Zähler stimmen gegen Mailbox-Fixture je Zustand; keine Body-Texte im Output.
2. Alarm ändert nie Zustand (kein Schreibaufruf; Mutation-Test).
3. Dedupe/Rate-Limit: wiederholte Prüfung erzeugt keinen zweiten Hinweis; Obergrenze greift.
4. Marker verloren: Poller holt nach; Marker doppelt: keine doppelte Ausführung (Idempotenz über Nonce/Head).
5. Alarmfehler/Timeout blockieren weder `send` noch `inbox`.
6. Falscher Principal sieht keine Zähler/IDs fremder Nachrichten.
7. Kill-Switch stoppt Zustellung sofort.

## Abhängigkeiten und Reihenfolge
1. Mailbox-Semantik v2 (Codex-Review, Passkey-Patchbundle) – Voraussetzung für `alerts`-Feld.
2. Alarm-Sicht + Tests in Dev/Shadow.
3. Marker/`.path`-Wecker für Server-Worker, Shadow, dann governter Bundle.
4. Owner-Eskalation nur nach Kanal- und Schwellenentscheidung.

## Offene Entscheidungen (Owner)
- Soll es eine Eskalation an dich geben, und über welchen Kanal?
- Schwellen (Vorschlag: QUEUED > 30 min, RUNNING über Lease, BLOCKED sofort).
- Ari: Pull-Hinweis reicht (keine Alternative, da kein Push möglich) – bestätigen.
