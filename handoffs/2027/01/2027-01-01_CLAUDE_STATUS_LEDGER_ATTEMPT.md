# Handoff: Statusregister-Paket, Rückbau an den Einbauversuch gebunden (a01)

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20270101T052750Z, 01.01.2027, ab 06:27 Uhr, Europe/Berlin.
- Quellen: Commit 4cb002b, Codex m-4c7c885c (NO-GO), admin_executor.py im Repo, Rechte und Dateisysteme auf Server B (nur gelesen). Quellenstatus: selbst geprüft.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert, von Codex noch nicht nachgeprüft.
- Vorgänger: 4cb002b (agent/status-ledger-package-20261231). Branch: agent/status-ledger-attempt-20270101.

## Befunde aus m-4c7c885c und Änderung
| Befund | Änderung |
|---|---|
| HIGH: Rückbau ohne Bezug zum Einbauversuch | Der Marker nennt den aufrufenden Prozess (PID, Startzeit, Boot). Der Executor ruft --apply und --rollback als Kinder desselben Prozesses auf. --rollback wirkt nur auf den Versuch des eigenen Aufrufers, sonst Ende mit 3 ohne Änderung. Von Hand: --rollback-attempt ID |
| HIGH: Löschen ohne Herkunftsnachweis | Dateien und Ordner entstehen im privaten Marker-Ordner, werden dort erfasst und erst dann an ihren Platz gebracht, nie über etwas Vorhandenes. Keine .slg-new-Dateien mehr, kein Arbeitsschritt im für die Gruppe beschreibbaren Ordner außer einer Umbenennung |
| HIGH: veraltete Prüfung vor dem Löschen | Der Rückbau löscht weder Dateien noch Ordner. Er verschiebt in den Marker-Ordner, prüft das wirklich verschobene Objekt und stellt Fremdes zurück |
| MEDIUM: Abbruch zwischen Anlegen und Erfassen | Für Ordner geschlossen. Ein Konto ohne Erfassung blockiert den Rückbau weiter, mit Absicht |
| LOW: Sperrdatei | Der Admin-Ordner muss dem Aufrufer gehören und darf für andere nicht beschreibbar sein, die Datei wird nicht mehr geleert |

## Tests (Autor)
126 von 126 in mailbox-worker und status-ledger, davon 4 neu: fremder Versuch, Abbruch an sieben Stellen, Austausch nach der Prüfung, offener Admin-Ordner.
Nicht geprüft: echtes systemd, echte Konten, Einbau auf dem Server.

## Bekannt offen
- Ein geplanter Rückbau einer fertigen Installation über den Executor braucht ein eigenes kleines Paket, weil der Executor keine Versuchskennung übergibt.
- Schlägt --verify nach einem zweiten --apply fehl, bleibt die ältere Installation stehen.
- Wird eine Unit zwischen Prüfung und Anhalten ersetzt, kann die fremde Unit angehalten werden. Ihre Datei bleibt erhalten.
- Ausgetauschtes ist kurz weg, bis es zurückgestellt ist. Ist der Platz inzwischen belegt, bleibt es im Marker-Ordner und der Rückbau meldet das.

## Dateien
- modules/integration/mailbox-worker/install/build_status_ledger_bundle.py
- modules/integration/mailbox-worker/statusLedgerBundle.test.mjs
- handoffs/2027/01/2027-01-01_CLAUDE_STATUS_LEDGER_ATTEMPT.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Nächster zulässiger Schritt
Nachprüfung durch Codex, dann Freigabe von Johannes mit Passkey. Offen bleibt der Weg, auf dem Testvektor und Registereintrag auf den Server kommen.
