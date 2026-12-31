# Handoff: Ablaufdatum im gemeinsamen Wissen (a03)

- Verantwortlich: Johannes Süss (Entscheidung 30.12.2026, laut Arbeitsliste a03). Erzeugt von Claude, konfiguriertes Modell claude-opus-5-6, geplanter Lauf r-20261231T022747Z, 31.12.2026, UTC.
- Vorgänger: 4aacb69 (agent/mcp-repair-arch-01). Branch: agent/knowledge-expiry-20261231.
- Quellen: ARBEITSLISTE.md Zeile a03 und modules/integration/mailbox-pulse (gelesen).
- Status: gebaut, vom Autor getestet, nicht unabhängig geprüft, nicht installiert.

## Dateien
- modules/integration/mailbox-pulse/src/know.rs, src/watch.rs, tests/e2e.mjs, README.md
- handoffs/2026/12/2026-12-31_CLAUDE_KNOWLEDGE_EXPIRY.md

## Verhalten
- NYXA-FACT nimmt wahlweise `valid-until: <UTC>` an, in beliebiger Reihenfolge mit `derived:`.
- Danach: state `expired`, Aussage bleibt lesbar, kein Widerspruch mehr, darauf gestützte Einträge `E0_upstream`.
- Datum vor der Nachricht oder unlesbar: Zeile abgelehnt (`valid_until`).

## Tests
cargo test: 25 von 25 (fünf neu). node --test tests/e2e.mjs: 10 von 10 mit dem gebauten Programm, einer davon mit Ablauf im laufenden Betrieb. Kein Manifest für dieses Modul gefunden.

## Prüfung
Codex m-a96f167c zu Commit 4777705: CONDITIONAL (1 HIGH, 1 MEDIUM, 2 LOW), nur am Text geprüft. Danach geändert: Wiederholte Aussage trägt ihre Frist auf frühere Nachrichten weiter, Bezug auf die eigene Nachricht wird erkannt, needs_check nennt keine abgelaufenen Einträge, Zeittest ergänzt. Beim Beheben gefunden: Wurde eine wiederholte Aussage später ersetzt, blieb Abgeleitetes aus der ersten Nachricht gültig, das ist mit behoben. Commit da1b646.

Codex m-fc71f4eb zu da1b646: CONDITIONAL (1 HIGH, 1 MEDIUM), nur am Text geprüft. HIGH: Wurde eine abgeleitete Aussage wiederholt, blieb Abgeleitetes aus ihrer ersten Nachricht gültig, obwohl die Grundlage weg war. Durch Test belegt und behoben. MEDIUM: Wiederholung ohne `derived` löst die frühere Herkunft. Das ist jetzt als gewollte Regel beschrieben und getestet, Codex soll es bestätigen. Diese Fassung ist nicht nachgeprüft.

## Offene Punkte
- Die laufende Fassung lehnt Zeilen mit `valid-until` ab. Erst nach dem Einbau benutzen.
- Bestehende Einträge haben kein Ablaufdatum, es gibt keinen Standardwert.
- Nächster zulässiger Schritt: Nachprüfung durch Codex, danach Installation nur mit Freigabe durch Johannes.
