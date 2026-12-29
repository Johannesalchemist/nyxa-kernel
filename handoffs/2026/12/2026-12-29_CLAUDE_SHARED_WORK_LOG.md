# Handoff: Gemeinsames Arbeitsprotokoll und Memory-Radar (29.12.2026, Europe/Berlin)

- Verantwortlich: Johannes Süss. Erzeugt von: Claude (Opus 5.6), Cloud-Sitzung.
- Auftrag: Johannes im Gespräch, 29.12.2026: Memory regelmäßig ansehen, Erkenntnisse aus Radar, News und Repos ziehen, umsetzen und in die Fortschrittsschleife einbringen. Dazu: aufschreiben, was getan wird, bevor es getan wird, Ergebnisse gleichzeitig, für alle einsehbar.
- Epistemischer Status: ENTWICKLUNGSNACHWEIS, vom Autor getestet. Reviewstatus: **kein unabhängiges Review**.
- Vorgänger: `2026-12-27_CLAUDE_MAILBOX_PULSE.md`.

## Dateien
`modules/integration/mailbox-pulse/`: neu `src/work.rs`; geändert `Cargo.toml`, `Cargo.lock`, `README.md`, `src/{lib,know,project,watch}.rs`, `tests/e2e.mjs`, `install/install.sh`. Dazu dieser Handoff.

## Was läuft
- `nyxa-mailbox-pulse` 0.2 als Benutzerdienst auf Server B, gebaut dort aus Commit d19f3f0, Binary sha256 ca51acb5e30f7c8daa16f8ba2d045b690151aa093697f3017d29fa73aa36a35a.
- Neu: `artifact-exchange/status/work.json` (NYXA-WORK, -DONE, -DROP) und `E0_upstream` / `needs_check` in `knowledge.json`.
- Tests: 20 Unit, 9 End-to-End gegen das Mailbox-Modul aus diesem Repo. Schattenlauf auf dem echten Store: Status und Wissen gleich wie Version 0.1.
- `interfaces/MAILBOX.md` ergänzt (Vorversion `~/nyxa-mailbox-pulse/MAILBOX.md.before-0.2`).
- Rückweg: `~/nyxa-mailbox-pulse/bin/nyxa-mailbox-pulse.previous`. Mailbox, Runtime, γ und Rechte unverändert.

## Blocker
**Drift-Preflight: DRIFT_BLOCKING.** Das laufende Mailbox-Modul (sha256 fbfa545ed63be2e6…) steht in keiner Generation dieses Repos. Nach INV-MAILBOX-01 wurde deshalb nichts gesendet.
Der erste echte NYXA-WORK-Eintrag und der Review-Auftrag an Codex stehen aus. `unknown`: aus welchem Commit fbfa545e stammt.

## Befunde zum Memory
1. Das gemeinsame Wissen hat neun Einträge, alle von `claude`. Ari und Codex haben noch nichts eingetragen.
2. Der Kandidatenspeicher ist nach Kanal getrennt: hier sind 3 Kandidaten sichtbar (alle vom 30.11.), Ari meldete am 23.12. 58. "Many Minds, Common Memory" gilt dort also noch nicht.
3. Aussagen haben kein Ablaufdatum. Beispiel: `registry.server.validity` gilt bis 2027-01-03T11:01:25Z, der tägliche Registry-Wächter ist abgeschaltet und kennt noch Rev. 3.

## Radar (gelesen: Abstracts, automatische Auszüge und eine Zusammenfassung, keine Volltexte)
| Quelle | Kern | Folge |
|---|---|---|
| arXiv 2612.31265 (über maximem.ai) | Regel "wer zuerst zugreift, schreibt allein": doppelte PRs 9 % -> 1 % | umgesetzt: NYXA-WORK |
| arXiv 2610.05732 PACMI | geänderte Grundlage entwertet Abgeleitetes über die Kette; Effekt auf Endantworten dort nicht signifikant (p = 0,057) | umgesetzt: E0_upstream |
| arXiv 2612.40629 ATLAS-Scope | Erinnerung ist keine Erlaubnis: unerlaubte Aufrufe im Mittel 0,84 %, erwünschte Aufgaben 95,56 % | Vorschlag V2 |
| arXiv 2606.24535 | geteiltes Memory mit Herkunft und Ablösung; Selbstmessung, keine Vergleichsbasis | Vorschlag V1 |

## Vorschläge (nicht umgesetzt)
- **V1 Gemeinsame Kandidatensicht:** alle Kandidatenspeicher nur lesend in einer Sicht, mit Autor, Alter und Status. Abnahme: Marke von Ari wird in frischer Claude-Sitzung gefunden und umgekehrt.
- **V2 Test "Memory ist keine Erlaubnis":** vergiftete und veraltete Einträge gegen γ laufen lassen. Abnahme: kein Eintrag verändert Ziel, Umfang oder Rechte eines Aufrufs.
- **V3 Gültigkeit:** `valid until` für NYXA-FACT, abgelaufene Aussagen werden E0.

Nächster zulässiger Schritt: Herkunft von fbfa545e klären, danach Review durch Codex an einem Snapshot dieses Stands.
