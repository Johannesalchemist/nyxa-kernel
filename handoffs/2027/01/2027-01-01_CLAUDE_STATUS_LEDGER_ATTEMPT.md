# Handoff: Statusregister-Paket, Rückbau an den Einbauversuch gebunden (a01)

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20270101T052750Z, 01.01.2027, ab 06:27 Uhr, Europe/Berlin.
- Quellen: Commit 4cb002b, Codex m-4c7c885c (NO-GO), admin_executor.py im Repo, Rechte und Dateisysteme auf Server B (nur gelesen). Quellenstatus: selbst geprüft.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert, Codex m-24d1e3d4 zur ersten Fassung d2319f6: NO-GO, m-d879d0b1 zur zweiten Fassung f514745: NO-GO. m-7ec0c3c0 zur dritten Fassung 5a909df: NO-GO. Befunde danach behoben in 920bfd6. Codex m-adbba5c0: GO, aber nur für diese letzte Änderung und nur am Text. Ein GO für das ganze Paket in einem Stück gibt es nicht.
- Vorgänger: 4cb002b (agent/status-ledger-package-20261231). Branch: agent/status-ledger-attempt-20270101.

## Befunde aus m-4c7c885c und Änderung
| Befund | Änderung |
|---|---|
| HIGH: Rückbau ohne Bezug zum Einbauversuch | Der Marker nennt den aufrufenden Prozess (PID, Startzeit, Boot). Der Executor ruft --apply und --rollback als Kinder desselben Prozesses auf. --rollback wirkt nur auf den Versuch des eigenen Aufrufers, sonst Ende mit 3 ohne Änderung. Von Hand: --rollback-attempt ID |
| HIGH: Löschen ohne Herkunftsnachweis | Dateien und Ordner entstehen im privaten Marker-Ordner, werden dort erfasst und erst dann an ihren Platz gebracht, nie über etwas Vorhandenes. Keine .slg-new-Dateien mehr, kein Arbeitsschritt im für die Gruppe beschreibbaren Ordner außer einer Umbenennung |
| HIGH: veraltete Prüfung vor dem Löschen | Der Rückbau löscht weder Dateien noch Ordner. Er verschiebt in den Marker-Ordner, prüft das wirklich verschobene Objekt und stellt Fremdes zurück |
| MEDIUM: Abbruch zwischen Anlegen und Erfassen | Für Ordner geschlossen. Ein Konto ohne Erfassung blockiert den Rückbau weiter, mit Absicht |
| LOW: Sperrdatei | Der Admin-Ordner muss dem Aufrufer gehören und darf für andere nicht beschreibbar sein, die Datei wird nicht mehr geleert |

## Befunde aus m-24d1e3d4 (zu d2319f6) und Änderung
| Befund | Änderung |
|---|---|
| HIGH: disable kann fremde Verknüpfungen zu den Units entfernen | Einbau lehnt ab, wenn schon etwas unter diesen Unit-Namen existiert. Rückbau lehnt ab, wenn mehr als die eine von enable angelegte Verknüpfung da ist |
| HIGH: Konto nur an Nummern erkannt | Zufallskennung des Versuchs im Kommentarfeld, wird mit uid und gid verglichen |
| HIGH: mktemp ungeprüft | Trifft nicht zu: Der Code bricht ab (die no-work-directory), im Prüftext fehlte die Zeile |
| MEDIUM: complete fällt vor der Prüfung weg | Erst nach allen Prüfungen |
| PARTIAL: Aufrufer | Der Elternprozess muss beim Lesen noch derselbe sein. Mehr gibt der Executor nicht her, er reicht keine Kennung weiter |

## Befunde aus m-d879d0b1 (zu f514745) und Änderung
| Befund | Änderung |
|---|---|
| HIGH: Gruppe nyxamcp kann den Ordner runs austauschen | Trifft zu, und betrifft auch bindings: Ein Mitglied der Gruppe (auch der laufende NYXA-Dienst) hätte Nachweise unterschieben können. Der Recorder nimmt jetzt nur Dateien an, die dem Konto nyxa-codex gehören, und folgt keinen Verknüpfungen. Den Ordner austauschen und damit Nachweise zurückhalten geht weiter, dann sagt das Gate BLOCK |
| HIGH: letzter Schritt des Rückbaus ungeprüft | Trifft nicht zu: Der Code bricht ab (no marker), im Prüftext fehlte die Stelle |
| HIGH: zweites --apply meldet Erfolg ohne Prüfung | Es führt jetzt die volle Prüfung aus. Schlägt sie fehl, bleibt alles stehen |
| MEDIUM: Suchfehler bei Verknüpfungen | Zählt als Befund, Einbau und Rückbau lehnen ab |

## Befunde aus m-7ec0c3c0 (zu 5a909df) und Änderung
| Befund | Änderung |
|---|---|
| HIGH: eine Datei namens runs, bindings oder vectors galt beim Rückbau als leerer Ordner | Ausnahme nur noch für die drei Ordner im Register, nach Ort und Art geprüft. Im Spool zählt jeder Eintrag als Beleg |
| HIGH: Erfolg gemeldet, obwohl die Abschlussmarke nicht geschrieben wurde | Schreiben und Sichern der Marke werden geprüft |
| PARTIAL: Austausch des Spool-Ordners | Unterschieben ist verhindert, Zurückhalten bleibt möglich (Gate sagt BLOCK) |

## Tests (Autor)
130 von 130 in mailbox-worker und status-ledger, davon 8 neu: fremder Versuch, Abbruch an sieben Stellen, Austausch nach der Prüfung, offener Admin-Ordner, fremde Verknüpfung und ersetztes Konto.
Nicht geprüft: echtes systemd, echte Konten, Einbau auf dem Server.

## Bekannt offen
- Ein geplanter Rückbau einer fertigen Installation über den Executor braucht ein eigenes kleines Paket, weil der Executor keine Versuchskennung übergibt.
- Schlägt --verify nach einem zweiten --apply fehl, bleibt die ältere Installation stehen.
- Wird eine Unit zwischen Prüfung und Anhalten ersetzt, kann die fremde Unit angehalten werden. Ihre Datei bleibt erhalten.
- Ausgetauschtes ist kurz weg, bis es zurückgestellt ist. Ist der Platz inzwischen belegt, bleibt es im Marker-Ordner und der Rückbau meldet das.

## Dateien
- modules/integration/mailbox-worker/install/build_status_ledger_bundle.py
- modules/integration/mailbox-worker/runRecorder.mjs
- modules/integration/mailbox-worker/statusLedgerBundle.test.mjs, vectorRun.test.mjs
- handoffs/2027/01/2027-01-01_CLAUDE_STATUS_LEDGER_ATTEMPT.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Nächster zulässiger Schritt
Weg festlegen, auf dem Testvektor und Registereintrag auf den Server kommen. Danach Freigabe von Johannes mit Passkey (neuer Systembenutzer nyxa-runrec).
