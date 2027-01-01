# Quittierung von Nachrichten an `juno` — Vorschlag für Ari (Entscheidung: Johannes)

Problem: `juno` hat keine Schreibrechte, kann also keine Nachricht schließen (ACKNOWLEDGED/VERIFIED). Nachrichten an `juno` blieben offen und zählten gegen das 100er-Limit des **Absenders** (Limit wird nicht angehoben, nicht umgangen).

| Option | Wirkung | Bewertung |
|---|---|---|
| **0 (jetzt, im Code):** kein Eingang für `juno` (`recipient_not_open`) | Niemand kann an `juno` senden; Juno liest nur fremde, ihm gegebenenfalls freigegebene Quellen und die Policy | sicher, keine Rechteänderung; greift erst mit der neuen Mailbox-Generation (HOLD) |
| 1: Juno darf **nur** ACKNOWLEDGED auf Notices an sich | ein eng begrenztes Schreibrecht auf eigene Eingangs-Notices | benötigt V2-Zustände (HOLD) und ist ein Schreibrecht → Entscheidung Johannes/Ari, Red-Team-Erweiterung |
| 2: Der Absender (Ari/Claude) schließt per SUPERSEDED/Selbst-Notice | kein Recht für Juno nötig | erzeugt Verwaltungslast, auch V2 |
| 3: Übergaben an Juno außerhalb der Mailbox (Johannes) | Mailbox bleibt unberührt | Johannes-Pfad, kein Audit in der Mailbox |

Empfehlung: **Option 0 beibehalten**, bis die Mailbox-Generation freigegeben ist; danach Option 1 nur mit eigener Entscheidung und eigener Red-Team-Runde. Aris Antwort steht aus: Meine Notice an ihn scheitert am 100er-Limit (`too_many_open_messages`), das ich nicht umgehe.
