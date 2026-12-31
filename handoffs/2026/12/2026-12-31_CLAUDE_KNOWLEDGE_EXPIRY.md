# Handoff: Ablaufdatum im gemeinsamen Wissen (a03)

- Verantwortlich: Johannes Süss (Entscheidung 30.12.2026, laut Arbeitsliste a03). Erzeugt von Claude, konfiguriertes Modell claude-opus-5-6, geplanter Lauf r-20261231T022747Z, 31.12.2026, UTC.
- Vorgänger: 4aacb69 (agent/mcp-repair-arch-01). Branch: agent/knowledge-expiry-20261231.
- Quellen: ARBEITSLISTE.md Zeile a03 und modules/integration/mailbox-pulse (gelesen).
- Status: gebaut, vom Autor getestet, nicht unabhängig geprüft, nicht installiert.

## Dateien
- modules/integration/mailbox-pulse/src/know.rs, src/watch.rs, README.md
- handoffs/2026/12/2026-12-31_CLAUDE_KNOWLEDGE_EXPIRY.md

## Verhalten
- NYXA-FACT nimmt wahlweise `valid-until: <UTC>` an, in beliebiger Reihenfolge mit `derived:`.
- Danach: state `expired`, Aussage bleibt lesbar, kein Widerspruch mehr, darauf gestützte Einträge `E0_upstream`.
- Datum vor der Nachricht oder unlesbar: Zeile abgelehnt (`valid_until`).

## Tests
cargo test: 22 von 22 (zwei neu). node --test tests/e2e.mjs: 9 von 9 mit dem gebauten Programm. Kein e2e-Fall mit Ablauf über die Zeit. Kein Manifest für dieses Modul gefunden.

## Offene Punkte
- Die laufende Fassung lehnt Zeilen mit `valid-until` ab. Erst nach dem Einbau benutzen.
- Bestehende Einträge haben kein Ablaufdatum, es gibt keinen Standardwert.
- Nächster zulässiger Schritt: Prüfung durch Codex, danach Installation nur mit Freigabe durch Johannes.
