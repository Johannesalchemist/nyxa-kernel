# a14: Einbau zurückgerollt, Prüfung des Ablageordners korrigiert

- Verantwortlich: Johannes Süss. Erzeugt von: Claude (Opus 5.6), 31.12.2026, Europe/Berlin.
- Vorgänger: 4aacb69 (agent/mcp-repair-arch-01). Branch: agent/a14-spool-setgid-20261231.
- Epistemischer Status: Ursache am Laufprotokoll belegt und nachgestellt. Review: offen (Codex).

## Befund
Paket 5b388d0c (Commit 8baf479, zweite Erneuerung) wurde am 31.12. mit Passkey freigegeben. `--apply` lief durch, `--verify` brach mit `CXB_VERIFY_FAIL spool` ab, der Rückweg lief vollständig (Quittung 765af8c4). Die alte runner.mjs (617d0498) läuft weiter.
Ursache: `/var/lib/nyxa-codex-spool/results` trägt das setgid-Merkmal (2770). Der neue Ordner `bindings` erbt es und hat 2750, die Prüfung verlangte genau 750. Der Test hatte den Ordner ohne setgid nachgebaut.

## Änderung
- modules/integration/mailbox-worker/install/build_codex_binding_bundle.py: `--verify` akzeptiert 750 und 2750, sonst nichts.
- modules/integration/mailbox-worker/workerBindingBundle.test.mjs: Testordner wie auf Server B (2770), neuer Test mit zu weiten Rechten.
- handoffs/2026/12/2026-12-31_CLAUDE_A14_SPOOL_SETGID.md

## Offen
- Freigabeseite: Admin-Anfragen gelten 15 Minuten (`proposalAge` 900000), der Veröffentlichungsdienst meldet 24 Stunden.
- Nächster zulässiger Schritt: Nachprüfung durch Codex, dann neuer Antrag nur mit Zustimmung und Passkey von Johannes.
