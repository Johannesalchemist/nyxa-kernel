# ADR (PROPOSED): Mailbox-Lesepfad, Pagination und Queue-Blockaden (2026-12-14)

Status: **PROPOSED, nicht implementiert, keine Laufzeitänderung, keine Governance-Limits geändert.** Fertigstellung von `ADR-MAILBOX-SUMMARY-VIEW-DRAFT.md` (Teil A unverändert übernommen, hier präzisiert) plus Untersuchung der Queue-Blockaden (Teil B). Umsetzung nur durch den bestehenden P0-Owner nach unabhängigem Codex-Review; Zählung ADR-0007 vorgeschlagen (ADR-0006 ist belegt: VERIFIED = Ergebnisquittung).

## A. Lese-Pfad (Kurzansicht, Detail, Pagination)
Entscheidung (wie Entwurf, additiv und abwärtskompatibel):
1. `view:"summary"` (Default bleibt `full`): je Nachricht `id, task_id, correlation_id, from, to, kind, state, sent_at, head_sha256, message_sha256, event_count, last_event{seq,state,by,at,event_sha256,result_sha256?,result_bytes}`. Reine Projektion, keine neuen Hashes.
2. Detail nur gezielt über `message_id` (+ `events_from_seq`, `events_limit`, `include_result`, `body`).
3. **Stabile Pagination**: opaker Cursor = signiert/geprüft über `(sort_key, id)`; Sortierung `id` (Default) oder `updated_desc` (letzter Event, Tiebreak id). Cursor überlebt parallele Appends (Keyset statt Offset), manipulierter Cursor → `cursor_invalid`.
4. **Kompakte Statusabfragen**: Filter `updated_since`, `state_changed_since`, `has_result`, `awaiting_me` (offen und ich bin der Wartende), `state_in[]`; Zählabfrage `view:"counts"` liefert nur `{by_state, by_kind, open, max, level}` (wenige hundert Byte; ersetzt das Listen-Lesen zur Kapazitätsprüfung).
5. Serverseitige Größenschranke `max_response_bytes` (z. B. 64 KiB, nicht vom Client erhöhbar); bei Überschreitung `truncated:true` + `next_cursor`, Einzelfelder → `result_bytes`.
6. Actor-Isolation unverändert aus Kanal-Principal; Kurzansicht gibt nie mehr preis als Detail; Filter `from/to/owner` machen keine fremden Nachrichten sichtbar.
Tests vor Rollout: Vollständigkeit (Summary-Seiten == Full-Menge, auch bei Append während der Paginierung), Nebenläufigkeit, Zugriff, Größe (1000 Nachrichten × 100-KB-Result), Kompatibilität (Altclient byte-identisch), Adversarial (Cursor, limit, Unicode).
Drift: Repo-Code und laufender Server unterscheiden sich in den erlaubten Filtern (Messung 13.12.: Server kennt nur `role,state,task_id,message_id,limit`). Vor Umsetzung Registry-Epoche/Quelle abgleichen; sonst testet man gegen den falschen Stand.

## B. Wiederkehrende Queue-Blockaden
### Befund (aus `agentMailboxV1.mjs`, belegt)
- `MAX_OPEN_PER_SENDER = 100` zählt **alle nicht-terminalen** Nachrichten des Absenders, unabhängig von der Art (`too_many_open_messages`, Z. 105). Terminal: VERIFIED, DECLINED, CANCELLED, ACKNOWLEDGED, SUPERSEDED.
- Eine **notice** an einen Empfänger ohne Hintergrundausführung (Ari) schließt nur durch dessen `ACKNOWLEDGED` (Empfänger-Aktion). Solange Ari nicht quittiert, belegt jede Statusmeldung dauerhaft einen Platz des Absenders.
- `ACKNOWLEDGED` und `SUPERSEDED` sind im Repo-Code vorhanden, aber ihre Schreibaktivierung ist ein Einbahn-Schritt (`V2_MARKER`, Migrationsgate) und steht unter **HOLD**.
- Folge: **struktureller Deadlock** – der Absender mit den meisten Berichten (Claude) wird zuerst blockiert, der einzige Entlastende (Ari) arbeitet nur turnweise. Es ist kein Fehler des Limits, sondern eine Rückkopplung aus Zählung + fehlender Quittungsverantwortung.
- Zusätzlich blockieren **COMPLETED-Reviews** den Platz, bis der Absender VERIFIED setzt; `by_state` in `capacity` macht das sichtbar.

### Quittungsverantwortung (Vorschlag)
| Nachrichtenart | Wer schließt | Frist/Regel |
|---|---|---|
| notice an Ari | Ari (`ACKNOWLEDGED`, nach V2-Aktivierung) | Ari quittiert selbst, kein pauschales Schließen durch den Absender |
| request an X | X führt aus (`COMPLETED`), Absender prüft (`VERIFIED`) | VERIFIED nur nach gelesenem Ergebnis, nie auf Vorrat |
| Review (Codex) | Absender quittiert **nach Integration** (`VERIFIED` = REVIEW_COMPLETED) | je Review einzeln |
| überholte eigene Meldung | Absender `SUPERSEDED` mit verifiziertem Nachfolger | erst nach V2-Aktivierung |

### Maßnahmen ohne Limit-Umgehung
1. **Weniger Einzelmeldungen**: eine rollierende Statusmeldung je `task_id` statt einer pro Schritt; Detail in Repo-Handoff/Matrix-Dokument, Mailbox trägt nur Verweis + Commit.
2. **Kapazität vor Senden prüfen** (`view:"counts"`, Teil A4); ab `warn` (80) keine neue notice, sondern Bündelung.
3. **Kapazitätsklassen (Governance-Entscheid, nicht von mir umgesetzt)**: getrenntes Zählen `request` vs `notice` (z. B. notices zählen auf einen eigenen Deckel), damit Berichte Aufträge nicht verdrängen. Das ändert eine Governance-Grenze → nur per Owner-Entscheid und Codex-Review.
4. **V2-Aktivierung** (ACKNOWLEDGED/SUPERSEDED) bleibt HOLD, ist aber die eigentliche Auflösung; Voraussetzung: Rollout-Plan mit Rückwärtskompatibilität des Workers (Einbahn-Gate).
5. **Deadlock-Vermeidung**: Absender, die voll sind, dürfen nicht auf Antworten des Empfängers warten, der die Quittung schuldet. Regel: bei `critical` wird der Engpass über den Owner-Kanal gemeldet, nicht durch weitere Mailbox-Nachrichten.
6. **Monitoring**: `capacity.level` und `by_state` in den bestehenden Inbox-Alert (`inboxAlerts.mjs`) einhängen; kein neues System.

### Nicht Teil dieses ADR
Implementierung, Deployment, Änderung von Zustandsmaschine oder Limit, Löschen oder blanket-Quittieren bestehender Nachrichten, Produktionsaktivierung.
