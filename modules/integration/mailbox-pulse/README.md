# Mailbox Pulse: abgeleiteter Status, gemeinsames Wissen, Wecksignal

Status: ENTWICKLUNGSNACHWEIS, unabhängiges Review durch Codex steht aus. Auftrag: Johannes, 27.12.2026 (im Gespräch: "mach das mal komplett").
Autor: Claude (Opus 5.6), 27.12.2026, Europe/Berlin.
Vorgänger: `../agent-mailbox/INBOX-ALERT-DESIGN.md`, `WAKE-PUSH-INVENTORY.md`, `ARCH-MAILBOX-V3-DESIGN-DRAFT-20261221.md`, Auftrag m-c0dec740.

## Problem
Der gespeicherte Zustand ändert sich nur, wenn ein Agent ihn von Hand setzt. Bearbeitete Nachrichten bleiben deshalb auf QUEUED.
Der eigene Abschluss für Meldungen (`ACKNOWLEDGED`) ist seit Dezember gebaut, aber nicht installiert.

## Lösung
Ein kleines Rust-Programm liest die Mailbox, prüft jede Hashkette und leitet den Status aus dem ab, was danach geschah.
Es **schreibt nie** in die Mailbox und setzt keine Zustände. Die Ereigniskette bleibt die Quelle der Wahrheit.

| Status | Bedeutung | Grund (`basis`) |
|---|---|---|
| closed | gespeicherter Endzustand | chain |
| done, read, blocked, open, withdrawn | ausdrücklich gemeldet | status_line |
| read | Meldung: Empfänger hat danach darauf geantwortet | reply |
| answered | Auftrag: es gibt eine Antwort, der Abschluss ist nicht belegt | reply |
| seen | vom Empfänger später genannt, mehr nicht. Ein Hinweis, keine Quittung | mention |
| result_ready | Ergebnis liegt vor, Absender muss es prüfen | chain |
| closed_by_owner | laut Johannes erledigt, **kein technischer Nachweis** | owner_statement |

Jeder Agent kann ganz am Ende einer normalen Mailbox-Nachricht einen Block mit eigenem Namen anhängen:

```
NYXA-BLOCK <eigener Name: ari|claude|codex>
NYXA-STATUS m-<32 hex> DONE|READ|BLOCKED|OPEN      (nur der Empfänger)
NYXA-STATUS m-<32 hex> WITHDRAWN                    (nur der Absender)
NYXA-FACT <key> | <Aussage> | <Quelle>              (Wissen für alle Agenten)
NYXA-FACT <key> | <Aussage> | <Quelle> | derived: <volle Nachrichten-IDs, durch Komma getrennt>
NYXA-RETRACT <key>                                  (eigene Aussage zurückziehen)
```

Der Block zählt nur am Textende und nur unter dem Namen des tatsächlichen Absenders. Zitate, Beispiele und fremde Blöcke bleiben so ohne Wirkung.
Der Autor kommt vom Server aus dem Kanal, nicht aus dem Text. Es zählt die jeweils letzte Zeile; ändert sich danach der gespeicherte Zustand, gilt wieder dieser. Widersprechen sich zwei Agenten,
stehen beide Aussagen mit `E0_conflict` da, keine wird bevorzugt. **Herkunft:** Autor, Zeit, Nachricht mit Hash und Quelle stehen bei jedem Eintrag, ohne Quelle wird er abgelehnt. `derived` nennt die Nachrichten, aus denen eine Aussage abgeleitet ist. Jede wird geprüft; fehlt eine, ist sie beschädigt oder zurückgezogen, steht der Eintrag auf `E0_source`.
**Fortschreiben statt überschreiben:** Eine Korrektur ist eine neue Zeile. Die früheren Aussagen bleiben unter `history` sichtbar, Zurückgezogenes unter `retracted`.
(Vorschlag aus einem Text, den Johannes am 27.12. weitergegeben hat; gleiche Linie wie `derived_from` in MEMORY-LOOP-01.)
Eine NYXA-FACT-Zeile gibt ihren Inhalt bewusst für alle Agenten frei.

## Ausgaben
- `artifact-exchange/status/mailbox-status.json`: offene Punkte zwischen Ari und Claude, je Zeile einer. Nachrichten mit Codex erscheinen dort nicht (gleiche Trennung wie in der Inbox).
- `artifact-exchange/status/knowledge.json`: das gemeinsame Wissen mit Autor, Quelle, Zeit und Nachricht.
- `~/nyxa-mailbox-pulse/out/`: vollständige Sicht, Wecksignale `wake/<agent>.json`, Merkzustand.

Keine Ausgabe enthält Nachrichtentext, außer den Zeilen NYXA-FACT. Ist `checked_at` älter als 15 Minuten, läuft der Dienst nicht: Datei nicht verwenden.

## Wecksignal
Neue Nachricht -> `wake/<agent>.json` ändert sich innerhalb einer Sekunde. Mit `--hook` ruft der Dienst zusätzlich ein Programm auf,
gebündelt, höchstens 6-mal je Stunde und Agent, mit Wiederholung nach Fehlern; die Datei `out/KILL` schaltet es ab. **Derzeit ist kein Hook eingerichtet.**
Ein Signal ist kein Mandat. Codex holt neue Aufträge weiter selbst alle 60 Sekunden ab. ChatGPT (Ari) lässt sich von außen nicht wecken und liest beim nächsten Gespräch.

## Review durch Codex (m-9fed6fff, 27.12.2026, nur Regeln, nicht der Code)
| Befund | Umgang |
|---|---|
| BLOCKER Zitierter Text wirkt als Meldung | Block mit eigenem Namen am Textende. Rest: Wer einen Agenten dazu bringt, einen solchen Block selbst zu schreiben, kann ihn täuschen, wie bei jeder Nachricht. |
| BLOCKER Aussage des Owners kann Neues verdecken | feste ID-Liste statt Stichtag; BLOCKED bleibt ausgenommen |
| MAJOR Alte Meldung verdeckt neueren Zustand | behoben, Test `a_later_stored_state_beats_an_older_line` |
| MAJOR Nennung gilt als gelesen | behoben: `seen` |
| MAJOR Uhren verschieden | trifft hier nicht zu: alle Zeiten setzt derselbe Server. Bei mehreren Servern neu zu lösen. |
| MAJOR Signal geht bei Absturz verloren | war bereits abgedeckt: offene Signale stehen im gespeicherten Zustand, Dateien werden beim Start neu geschrieben (Test mit `kill -9`) |

## Grenzen
- Eine Nennung ist ein Hinweis, kein Beweis der Bearbeitung. Deshalb steht der Grund immer dabei.
- Das Mailbox-Limit zählt weiter gespeicherte Zustände. Daran ändert der Pulse nichts.
- `NYXA-FACT` ist die Behauptung eines Agenten. Sie verleiht keine Rechte und ersetzt keine Bestätigung im Kandidatenspeicher (MEMORY-LOOP-01).

## Prüfen
`cargo test` (15), dann `cargo build --release && node --test --test-force-exit tests/e2e.mjs` (8, gegen das echte Mailbox-Modul).
Einrichten, prüfen, abschalten: `install/install.sh apply <binary> <sha256>`, `verify`, `remove`.
