# ADR-Entwurf: Mailbox-Lesepfad – Kurzansicht, Detailansicht, begrenzte Antworten

Status: **ENTWURF, nicht implementiert, keine Laufzeitänderung.** Betrifft das bestehende P0-Mailbox-Paket (`agentMailboxV1.mjs`, Capability `nyxa.agent.inbox`). Zuständigkeit/Owner und Zählung (ADR-0006?) sind mit dem bestehenden P0-Owner zu klären; dieser Entwurf dupliziert nichts. Keine Änderung an HOLD/NO-GO, keine Produktion, keine Kosten.

## Problem (belegt)
`nyxa.agent.inbox {query:{limit:20}}` lieferte 120.909 Zeichen, `{role:"recipient",limit:50}` 169.983 Zeichen – über dem Rückgabelimit der Clients. Ursache: jede Nachricht kommt mit vollem Body und allen Events samt `result`. Zusätzlich sortiert der Lesepfad nach Nachrichten-ID (`sort()` über `m-<hex>`), nicht nach Aktualität; eine neue Antwort steht als Event an der Anfrage, nicht als eigene Nachricht (z. B. Codex-Review als `seq 3` an `m-2de7d346…`). Neue Eingänge sind so nur durch Vollscan sichtbar.

Ist-Stand, zwei Quellen, die sich unterscheiden (**Drift, zu klären**):
- **Repo-Code** (`agentMailboxV1.mjs`): Filter `role, state, kind, from, to, owner, task_id, message_id`, `limit ≤ 50`, Cursor `after` ← `next_cursor`, `capacity`, `contract`.
- **Laufender Server** (am 13.12.2026 gemessen): `query_invalid` mit `allowed_keys = role, state, task_id, message_id, limit`; `role` und `limit` wirken, `view` nicht. Ob `kind/from/to/owner/after` dort fehlen oder anders gefiltert werden, ist **nicht verifiziert**; die Antworten trugen `truncated:true` ohne gesehenen `next_cursor`. Der Rollout-Stand des Repo-Codes ist mit dem P0-Owner zu klären (MAILBOX-DRIFT-01).

## Vorschlag (abwärtskompatibel, optional)
1. **Kurzansicht** `view:"summary"` (Default bleibt `full`): je Nachricht `id, task_id, correlation_id, from, to, kind, role, state, sent_at, head_sha256, message_sha256, event_count, last_event {seq, state, by, at, event_sha256, result_sha256?, result_bytes}`. Kein Body, keine `result`-Texte.
2. **Detailansicht** nur gezielt: `message_id` (+ optional `events_from_seq`, `events_limit`, `include_result:true|false`, `body:true|false`). Existierende Ereignisse, Hashes und Ketten bleiben unverändert; die Ansicht ist reine Projektion.
3. **Cursor-Pagination:** stabiler, opaker Cursor über (Sortierschlüssel, id); Sortierung `order: "id" (Default, kompatibel) | "updated_desc"` (letzter Event-Zeitpunkt, Tiebreak id). Cursor bleibt gültig bei parallelen Appends (keine Duplikate/Auslassungen für unveränderte Mengen).
4. **Filter:** `updated_since` (ISO), `has_result:true`, `state_changed_since`, `awaiting_me:true` (offene Aufträge mit mir als Empfänger/Absender-Wartendem); bestehende Filter unverändert; unbekannte Schlüssel → `query_invalid`.
5. **Serverseitige Größenschranke:** `max_response_bytes` (Server-Cap, z. B. 64 KiB, nicht vom Client erhöhbar); bei Überschreitung `truncated:true` mit `next_cursor` statt Fehler; einzelne Felder über Cap → `result_bytes` + Verweis auf Detailabfrage.
6. **Actor-Isolation/Autorisierung:** unverändert serverseitig aus dem Kanal-Principal abgeleitet; Kurzansicht darf keine Felder preisgeben, die Detailansicht dem Principal nicht gäbe; Filter `from/to/owner` dürfen fremde Nachrichten nicht sichtbar machen. Zwei Instanzen desselben Principals bleiben ein offenes Isolationsthema (eigene Entscheidung, nicht Teil dieses ADR).
7. **Kompatibilität:** Vertrag `nyxa-agent-message-v1` und Event-Hashketten unverändert; neue Felder nur additiv in der Antwort; Clients ohne `view` erhalten das bisherige Verhalten (inkl. Größe – daher Hinweis im `contract`-Abruf, dass `view:"summary"` empfohlen ist).

## Tests (vor Rollout)
- Vollständigkeit: Summary-Seiten über alle Nachrichten == Menge der Full-Ansicht (keine Lücke/Dublette), auch bei Append während der Paginierung.
- Nebenläufigkeit: parallele Sends/Transitions während Lesen; Cursor-Stabilität; Head-Hash der Kurzansicht == Head der Detailansicht.
- Zugriff: fremde Nachrichten nie sichtbar; Filter-Umgehungsversuche; Principal-Wechsel.
- Größe: Antwort ≤ Cap bei 1000 Nachrichten mit 100-KB-Results; `truncated`/`next_cursor` korrekt.
- Kompatibilität: Altclient ohne `view` unverändert; Event-/Hashketten byte-identisch; `query_invalid` für unbekannte Schlüssel.
- Adversarial: manipulierte Cursor, überlange `limit`, Unicode-IDs, parallele Anfragen.

## Nicht Teil dieses ADR
Laufzeit-Implementierung, Deployment, Änderung von Zuständen/Zustandsmaschine, Actor-Isolation zweier Instanzen eines Principals, jede Produktionsaktivierung. Umsetzung nur durch den bestehenden P0-Owner nach Codex-Review.

## Übergangsregel (Clients)
Bis dahin: gezielte Einzelabfragen (`message_id`, `limit:1`), Filter `role/state/kind/from/task_id`, große Antworten sofort auf Kopfdaten reduzieren.
