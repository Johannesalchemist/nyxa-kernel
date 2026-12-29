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
**Drift-Preflight: DRIFT_BLOCKING.** Nach INV-MAILBOX-01 wurde deshalb nichts gesendet. Der erste echte NYXA-WORK-Eintrag und der Review-Auftrag an Codex stehen aus.

**Herkunft von fbfa545e geklärt (29.12.2026), kein Fremdeingriff.** Das laufende Modul ist die Generation `8621327` (sha256 98be5810…, 15262 Bytes) mit genau einer geänderten Konstante:
`MAX_OPEN_PER_SENDER = 100` -> `500`. Das ist die Ausgabe von `install/build_mailbox_limit_bundle.py` (Commit 488190d, Übergangsfreigabe Johannes vom 21.12.2026); Datei auf Server B geändert am 21.12.2026 12:02 UTC.
Nachweise, hier gerechnet: (a) zeilenweiser Vergleich live gegen neu gebaute Generation 8621327: 173 Zeilen, genau Zeile 21 weicht ab; (b) dieselbe Ersetzung auf dem Artefakt ergibt exakt fbfa545ed63be2e6a39b1ce6812da6ab8b436e185501dbcf150145282ae275bc, Länge unverändert 15262 Bytes (`100`/`500` sind gleich lang, daher fiel die Änderung über die Größe nicht auf).

**Behoben am 29.12.2026 (Commit c989498).** `lineage()` leitet freigegebene Einzeländerungen jetzt aus dem Bundle selbst ab (LIVE_COMMIT, OLD_TOKEN, NEW_TOKEN), prüft, dass das Token genau einmal vorkommt, und trägt das Ergebnis mit `patched_from`, `patched_by` und `change` ein. Der Preflight meldet so einen Fund als `runtime_patched_generation` mit `severity: warn`; ein wirklich unbekanntes Artefakt blockiert weiter. Die v2-Zustände bleiben gesperrt, weil die Basis sie nicht kennt. Live geprüft: `status: DRIFT`, `base_ok: true`, `allow: ok`. Tests: `release.test.mjs` 20/20, Nachbarsuiten agentMailboxV1 12/12, mailboxSemantics 9/9, handoffOutbox 8/8.
Grenze, bewusst: Ein Manifest, das an einem Commit vor dem Bundle gebaut wird, kennt den Patch nicht und blockiert weiter (Regressionstest deckt das ab). Für den Preflight muss das Manifest an HEAD gebaut werden.

**Erster echter Lauf danach:** Nachricht an Ari zur zweiten Kommunikationsschicht gesendet, `m-539cd19c6448a8afcd9f4e14b7938de9`, Readback geprüft (head_sha256 89e28200…, QUEUED, Absender aus dem Kanal). Erster Eintrag im Arbeitsprotokoll steht auf `running` (`comm.layer.redundant`), vier Aussagen im gemeinsamen Wissen (jetzt 13 Schlüssel, 0 Konflikte, 0 abgelehnt).

**Befund Relay (29.12.2026):** Die von Johannes gewünschte zweite Schicht existiert bereits über die Desktop-Brücke (`relay_post/read/status/consensus/escalate`, Rooms deploy, design, consensus, general; Agents claude-review, claude-code, codex, jo). Letzte Nachricht 2026-06-02, vier Nachrichten insgesamt, codex ohne Beitrag, ari nicht registriert. Sie hängt am Laptop, ist für eine Cloud-Sitzung also keine Redundanz zur Mailbox. Entscheidung offen, siehe Nachricht an Ari.

**Ursprünglicher Befund: Lücke im Preflight.** `lineage()` in `release/buildRelease.mjs` kennt nur Artefakte, die aus der Quelle gebaut wurden, nicht die absichtlich gepatchte Live-Generation. Eine freigegebene, im Repo dokumentierte Einzeländerung erscheint dadurch als `runtime_artifact_unknown` mit `severity: block` und sperrt jede Mailbox-Aktion. Kein Sicherheitsproblem, aber die Invariante sperrt den Normalfall.
Umgesetzt wurde die erste Variante (oben). Offen bleibt die zweite: das V2-Release regulär ausrollen, dann entfällt der Patch. **Review durch Codex steht für beide Änderungen aus** (Pulse 0.2 und Preflight-Patch); nach L-SNAPSHOT erst Snapshot mit Passkey, dann Reviewauftrag mit vollem Commit.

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

Nächster zulässiger Schritt: Snapshot mit Passkey und Review durch Codex an Commit c989498. Kein Merge, keine Produktivfreigabe aus dieser Arbeit.
