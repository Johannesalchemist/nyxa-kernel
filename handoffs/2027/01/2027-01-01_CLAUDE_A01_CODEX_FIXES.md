# Handoff: vier schwere Befunde aus Codex m-ce4d5d8d behoben (a01)

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), 01.01.2027, mittags, Europe/Berlin. Auftrag: Ja von Johannes, 12:13 Uhr.
- Quellen: Codex m-ce4d5d8d (NO-GO zu 493c72c, mit Snapshot), Code im Repo. Quellenstatus: selbst geprüft.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert, von Codex noch nicht nachgeprüft.
- Vorgänger: 6edf516 (enthält 493c72c und MAILBOX-PAGE-01). Branch: agent/a01-codex-fixes-20270101.

| Befund (alle HIGH) | Änderung |
|---|---|
| Statusregister: --verify übersieht Ablageordner und Abhängigkeiten | Prüft jetzt Registerordner und Spool-Ordner auf Identität, Eigentümer und Rechte, den Ordner bindings, das Konto und die Prüfsummen von reviewBinding.mjs und workerCore.mjs. Ein zweites --apply prüft dasselbe |
| Statusregister: Rückbau baut ab, bevor das Konto geprüft ist | Die Kontoprüfung steht vor dem ersten Anhalten und Verschieben |
| H6: Rückbau löscht Dateien, die später ersetzt wurden | Weigert sich vor der ersten Änderung, wenn eine Datei fremd oder verändert ist. Danach wird verschoben und das wirklich verschobene Objekt geprüft, Fremdes kommt zurück. Gelöscht werden nur eigene Zwischendateien. Der Einbau schreibt erst daneben und benennt dann um |
| Prüfauftrag ohne snapshot_files_sha256 braucht keinen Beleg | Das Gate lehnt ihn ab (review_order_not_content_bound). Nur eine vom Runner bestätigte Prüfung zählt. Ältere Prüfungen ohne diese Zeile geben nichts mehr frei |

## Ohne Änderung, mit Begründung
- Vektor und Registereintrag sind zwei Schreibvorgänge. Der Vektor trägt seinen Hash als Namen und gibt allein nichts frei, ein Abbruch dazwischen wird durch Wiederholen vervollständigt.
- Reihenfolge: H6 ohne Register, ohne Recorder oder ohne Snapshot-Bestätigung endet im Gate mit BLOCK. Das Statusregister-Paket selbst verlangt den Snapshot-Nachweis nicht, es hängt an der Freigabe von Johannes.

## Tests (Autor)
143 von 143 in mailbox-worker und status-ledger. Gegenprobe: dieselben Tests gegen den alten Code, 10 schlagen fehl, darunter alle 8 neuen. Testvektoren angepasst: H6 16, ADR-0006 16.
Nicht geprüft: echtes systemd, echte Konten, Stromausfall, Einbau auf dem Server.

## Nächster zulässiger Schritt
Snapshot dieses Commits für Codex (Passkey), dann Nachprüfung zusammen mit MAILBOX-PAGE-01 (6edf516). Danach je eine Freigabe von Johannes.
