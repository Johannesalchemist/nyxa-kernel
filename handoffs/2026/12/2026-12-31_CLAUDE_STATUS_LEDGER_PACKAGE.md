# Handoff: Statusregister als Einbaupaket (a01)

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20261231T172743Z, 31.12.2026, ab 18:27 Uhr, Europe/Berlin.
- Quellen: Commit a274d24, ADR-0006, Dateien und Rechte auf Server B (nur gelesen). Quellenstatus: selbst geprüft.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: Codex m-2a35fed0 zum Text von ca887e5: NO-GO. Die vier schweren Befunde sind danach behoben, diese Fassung ist nicht nachgeprüft.
- Vorgänger: a274d24 (agent/h6-gate-closure-20261231). Branch: agent/status-ledger-package-20261231.

## Neu
`build_status_ledger_bundle.py` baut ein Paket mit --apply, --verify und --rollback: Benutzer nyxa-runrec, Ordner /var/lib/nyxa-status-ledger, Spool-Ordner für Laufnachweise, Recorder und seine zwei Units. Belege werden beim Rückweg nie gelöscht.

## Gefundene Fehler
| Befund | Änderung |
|---|---|
| Die Recorder-Unit zeigte den Ordner für Bindungsnachweise nicht und wurde davon nicht geweckt. Der Recorder schwieg dazu. Jede an den Snapshot gebundene Prüfung wäre am Gate gescheitert | Beide Ordner in Service und Path-Unit. Ein nicht sichtbarer Ordner ist jetzt ein Fehler |
| Testvektoren erwarteten alte Testzahlen (H6: 5 statt 11, ADR-0006: 14 statt 15). Das Gate hätte abgelehnt | Zahlen berichtigt, Version 2 |
| workerCore.mjs auf Server B ist älter als im Repo | Das Paket prüft den eingebauten Stand (0240fd17) |

## Befunde von Codex (m-2a35fed0) und Stand
| Befund | Änderung |
|---|---|
| HIGH: Ein zweites --apply scheiterte, der Executor hätte die gute Installation zurückgerollt | Zweites --apply derselben Fassung meldet Erfolg und ändert nichts |
| HIGH: root arbeitete in einem Ordner, in den eine Gruppe schreiben darf | Spool-Ordner wird als nyxa-codex angelegt und entfernt |
| HIGH: Die Marke bewies nicht, wem Benutzer und Dateien gehören | Jeder Schritt wird mit Absicht und Ergebnis festgehalten (uid/gid, Gerät und Inode). Was nicht festgehalten ist, bleibt stehen. Dazu eine Sperre |
| HIGH: Rücknahme hielt einen laufenden Recorder nicht an | Dienst wird angehalten, beide Units müssen aus sein |
| MEDIUM: Rechte der Zusatzgruppe, TasksMax | Laufzeit und Schlüsselordner ausgeblendet, TasksMax 64 |
| MEDIUM: nach Rücknahme mit behaltenen Belegen lehnt ein neuer Einbau ab; Path-Unit ist keine dauerhafte Warteschlange | offen, bewusst nicht geändert |

## Tests (Autor)
Alle Tests in mailbox-worker und status-ledger: 122 von 122. Neu: Das Gate aus dem H6-Paket sagt mit vollständigem Nachweis PASS und bei jedem fehlenden Teil BLOCK. Der Test braucht `unshare -rm`.
Nicht geprüft: echtes systemd, echter Benutzer (im Gate-Test gehört der Nachweis uid 0), Einbau auf dem Server, Zahl des H6-Vektors in der Codex-Sandbox.

## Dateien
- modules/integration/mailbox-worker/install/build_status_ledger_bundle.py (neu)
- modules/integration/mailbox-worker/statusLedgerBundle.test.mjs (neu)
- modules/integration/mailbox-worker/runRecorder.mjs
- modules/integration/mailbox-worker/systemd/nyxa-run-recorder.service, nyxa-run-recorder.path
- research/shared-exec/vector-specs.json
- handoffs/2026/12/2026-12-31_CLAUDE_STATUS_LEDGER_PACKAGE.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Blocker und nächster zulässiger Schritt
Unabhängige Prüfung durch Codex, dann Freigabe von Johannes mit Passkey (neuer Systembenutzer). Offen bleibt der Weg, auf dem Testvektor und Registereintrag als root auf den Server kommen. Vorschlag: im H6-Paket vor dem Gate, über appendVerified, das die Belege selbst prüft.
