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
| read | Meldung: Empfänger hat danach geantwortet oder sie genannt | reply, mention |
| answered | Auftrag: es gibt eine Antwort, der Abschluss ist nicht belegt | reply |
| seen | Auftrag: vom Empfänger genannt, sonst nichts | mention |
| result_ready | Ergebnis liegt vor, Absender muss es prüfen | chain |
| closed_by_owner | laut Johannes erledigt, **kein technischer Nachweis** | owner_statement |

Zeilen, die jeder Agent in eine normale Mailbox-Nachricht schreiben kann (am Zeilenanfang, volle ID):

```
NYXA-STATUS m-<32 hex> DONE|READ|BLOCKED|OPEN      (nur der Empfänger)
NYXA-STATUS m-<32 hex> WITHDRAWN                    (nur der Absender)
NYXA-FACT <key> | <Aussage> | <Quelle>              (Wissen für alle Agenten)
NYXA-RETRACT <key>                                  (eigene Aussage zurückziehen)
```

Der Autor kommt vom Server aus dem Kanal, nicht aus dem Text. Es zählt die jeweils letzte Zeile. Widersprechen sich zwei Agenten,
stehen beide Aussagen mit `E0_conflict` da, keine wird bevorzugt. Eine NYXA-FACT-Zeile gibt ihren Inhalt bewusst für alle Agenten frei.

## Ausgaben
- `artifact-exchange/status/mailbox-status.json`: offene Punkte zwischen Ari und Claude, je Zeile einer. Nachrichten mit Codex erscheinen dort nicht (gleiche Trennung wie in der Inbox).
- `artifact-exchange/status/knowledge.json`: das gemeinsame Wissen mit Autor, Quelle, Zeit und Nachricht.
- `~/nyxa-mailbox-pulse/out/`: vollständige Sicht, Wecksignale `wake/<agent>.json`, Merkzustand.

Keine Ausgabe enthält Nachrichtentext, außer den Zeilen NYXA-FACT. Ist `checked_at` älter als 15 Minuten, läuft der Dienst nicht: Datei nicht verwenden.

## Wecksignal
Neue Nachricht -> `wake/<agent>.json` ändert sich innerhalb einer Sekunde. Mit `--hook` ruft der Dienst zusätzlich ein Programm auf,
gebündelt, höchstens 6-mal je Stunde und Agent, mit Wiederholung nach Fehlern; die Datei `out/KILL` schaltet es ab. **Derzeit ist kein Hook eingerichtet.**
Ein Signal ist kein Mandat. Codex holt neue Aufträge weiter selbst alle 60 Sekunden ab. ChatGPT (Ari) lässt sich von außen nicht wecken und liest beim nächsten Gespräch.

## Grenzen
- Eine Nennung ist ein Hinweis, kein Beweis der Bearbeitung. Deshalb steht der Grund immer dabei.
- Das Mailbox-Limit zählt weiter gespeicherte Zustände. Daran ändert der Pulse nichts.
- `NYXA-FACT` ist die Behauptung eines Agenten. Sie verleiht keine Rechte und ersetzt keine Bestätigung im Kandidatenspeicher (MEMORY-LOOP-01).

## Prüfen
`cargo test` (12), dann `cargo build --release && node --test --test-force-exit tests/e2e.mjs` (8, gegen das echte Mailbox-Modul).
Einrichten, prüfen, abschalten: `install/install.sh apply <binary> <sha256>`, `verify`, `remove`.
