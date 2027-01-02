# a01 + a27: Codex m-466c1f50 und m-8fd258fd (beide zu d7735d7, NO-GO) abgearbeitet

Nicht installiert. Beide Bundles brauchen erneut Codex und danach je einen Passkey.

## a01 Status-Ledger und H6 (m-466c1f50)
- HIGH `build_status_ledger_bundle.py`: `--verify` und ein wiederholtes `--apply` verlangen fuer `runs`, `bindings`, `vectors` echte Verzeichnisse, keine Datei und keinen Link.
- HIGH `build_claude_worker_h6v3_bundle.py`: `put` setzt nur noch auf einen leeren Platz (eine Umbenennung, die nie ersetzt) und prueft danach, was dort steht. "put back" wird nur gemeldet, wenn es geschehen ist; sonst steht der Ort der fremden Datei in der Meldung. `--apply` nimmt die bisherigen Dateien erst weg, vergleicht sie mit der Sicherung und setzt dann ein (`swap`).
- MEDIUM: Zwischendateien liegen nur noch im eigenen privaten Ordner `$BK/stage` mit zufaelligem Namen, nichts neben den Zielen. Voraussetzung ein Dateisystem, wird geprueft (auf Server B erfuellt).

## a27 MAILBOX-PAGE-01 (m-8fd258fd)
- HIGH: Die Liste der Dateien von vorher hat eine eigene Pruefsumme. Fehlt sie, ist sie leer oder veraendert, oder scheitert ein Schritt des Vergleichs, gibt es kein `MBP_VERIFIED` und keine Abnahmemarke.
- HIGH: Einbau und Rueckbau schreiben in den privaten Sicherungsordner, pruefen die Pruefsumme und benennen dann einmal um. Dienste starten nur auf einem bekannten Modul (alt oder neu), sonst `MBP_NOT_RESUMED`.
- MEDIUM: Die Probe mit einer kaputten Nachricht verlangt jetzt, dass alle uebrigen Nachrichten lesbar und in der richtigen Reihenfolge sind; eine Ausnahme ist ein Fehler. Sie laeuft auch ohne root.
- Das Modul selbst ist unveraendert (f330c19b...).

## Vorpruefung als Text, Codex m-7a8165ff (spart je Runde einen Passkey)
Behoben: gescheitertes `stat` in `one_fs`; kein Dienststart auf unbekanntem Modul und keiner nach einem unfertigen Rueckbau; gescheiterter Dienststart aendert den Endecode; Pruefsumme nur von normalen Dateien.
Bewusst nicht weiter ausgebaut: ein zweiter root-Prozess, der im selben Augenblick dieselbe Datei ersetzt. Dort schreibt nur root, unsere eigenen Laeufe sind gesperrt. Beim H6-Bundle geht dabei nichts verloren, ein Mensch muss aber ggf. abschliessen; beim Mailbox-Bundle wuerde die fremde Datei ersetzt. Steht so im Code. Ebenso: gleiche Bytes mit anderen Rechten gelten als unsere Datei.

## Bekannt, nicht geaendert
- `heartbeat.test.mjs` (P2, getrennte Herzschlaege) faellt selten: `heartbeat.mjs` schreibt die Datei an Ort und Stelle, ein Leser kann sie kurz leer sehen. Der laufende Arbeiter koennte dadurch in einem seltenen Fall eine alte Lease fuer abgelaufen halten. Eigener Punkt, gehoert nicht in diese Bundles.

## Nicht geprueft
Echtes systemd, echte Konten, Stromausfall, der laufende Server.

## Ergebnis zu e9602e4
- a01 Status-Ledger: Codex **GO** (m-743abb14). H6: Nachbesserungen angenommen, Einbau weiter zurueckgestellt.
- a27: **NO-GO** (m-3897eb6e): gescheiterte Pruefsumme konnte als gleich gelten, `stat`-Fehler im Dateisystemvergleich. Beides behoben und mit Tests belegt; die Grenze "zweiter root-Prozess" nimmt Codex an.
- Die mitgelieferte Git-Historie war unvollstaendig (aus einem flachen Klon gebaut), darum konnte Codex Bundle und Test nicht ausfuehren. Der naechste Snapshot muss aus einem vollstaendigen Klon kommen.

## Dritte Runde a27 (Codex m-aea8d704 aus der zweiten Claude-Sitzung, m-3897eb6e, m-c7c57d66)
- Rueckbau stellt zuerst das Original her und stoppt erst dann die Dienste. Ein halb gescheiterter Stopp, der Dienste selbst wieder startet, trifft so nie auf eine beschaedigte Datei.
- `--recover-services` verweigert bei unbekanntem Modul. Dateisystem wird vor jeder Umbenennung geprueft.
- Das Probeskript ist per Pruefsumme festgelegt, die Abnahmemarke wird auch im Verzeichnis gesichert.
- Modul geaendert: `inbox()` prueft das Nachrichtenverzeichnis vor dem Lesen des Datums. Neues Modul 281a835a..., vorher f330c19b....
- Der Snapshot-Erzeuger verweigert einen flachen Klon.

## 02.01.2027
- Status-Ledger aus e9602e4 eingebaut 09:26 UTC (Passkey, Quittung 9e2e89cd): VERIFIED, Recorder lief, 7 Bindungsnachweise eingesammelt. H6 nicht eingebaut.
- MAILBOX-PAGE-01 af2a6a51 (Codex GO m-32a9d397): Einbau 09:28 UTC brach vor dem ersten Stopp ab (`LC_BASELINE_EMPTY nyxa-governed-memory-mcp.service`), nichts veraendert. Ursache: Dieser Dienst spricht nur ueber stdio, `bundle_lib.py` verlangte von ihm einen Netzwerkanschluss.
- Behoben: neue Probe `service-lifecycle/probes/stdio.probe` (gleicher Befehl, gleiches Konto, mindestens 5 s stabil). Grenze: kein Beweis einer beantworteten MCP-Anfrage.
- Zweiter Anlauf 24f1f19b (Codex GO m-6b182822), 09:36 UTC: Modul installiert, vier Proben bestanden, `PROBE_FAILED nyxa-tunnel-client.service`, Original automatisch zurueckgestellt, Dienste wieder aktiv. Offen geblieben: Lifecycle-Transaktion 20270102T093605Z-1545307-7181 und `backup-mailbox-page01`.
- Ursache: Die Probe suchte Fehlerwoerter auch in INFO-Zeilen; der Tunnel schreibt beim Start seine Konfiguration in eine INFO-Zeile. Behoben in `established.probe`. `stdio.probe` rechnet jetzt in Millisekunden.
- `--apply` nimmt genau diesen Zustand wieder auf (nie abgenommen, Original an Ort, Sicherung unversehrt) und hebt die alte Sicherung auf.
- Dritter Anlauf 0e628b84 (Codex GO m-066eafe4), 10:03 UTC: eingebaut, offene Transaktion uebernommen und abgeschlossen, fuenf Proben OK, MBP_VERIFIED (Quittung 7acd5164). Live gelesen: order:newest sortiert, 112 Nachrichten an claude in beiden Reihenfolgen dieselbe Menge, keine Doppelten.
- Offen: `backup-mailbox-page01.unfinished-1798884203` (alte Sicherung, kann spaeter weg); Herzschlagdatei (s. o.); H6-Freigabeweg.

## H6 formelle Pruefung, 02.01.2027
- 3ba1d4b (m-4d87bc2b): open_high 0, Testlauf im Runner 16 von 17, kein Attest. b5644a6 (m-ce74955f): open_high 0, MEDIUM geschlossen, kein Attest: In der Codex-Umgebung wird `shutdown()` verweigert, eine Standardeingabe per Pipe schliesst dort nie.
- Nachgestellt mit einer LD_PRELOAD-Sperre fuer shutdown, listen, bind, connect: alter Stand haengt ebenso, neuer Stand 18 von 18 in beiden Startarten. Nur der Test und die Vektorfassung sind geaendert, kein Produktionscode.
- 680db8a (m-199e640c): open_high 0, Testlauf bei Codex 17 von 18. Ein Node-Kind, das in eine Pipe schreibt, endet dort mit 1 und ohne Ausgabe. Jetzt laufen stdout und stderr aller Kinder ueber Dateien, Vektorfassung 8, kein Produktionscode geaendert.
- Nachgestellt mit einer LD_PRELOAD-Sperre fuer socketpair, shutdown, socket, listen, bind, connect, getsockname, getpeername: alter Stand 0 von 18, neuer Stand 18 von 18. strace: keine socketpair-Aufrufe mehr. Der Test bei Codex steht aus.
