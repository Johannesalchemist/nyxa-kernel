# Chat-Export lesen, ohne ihn zu entpacken

Status: ENTWICKLUNGSNACHWEIS, an erzeugten Daten getestet, noch nicht an einem echten Export. Auftrag: Johannes, 30.12.2026. Autor: Claude (Opus 5.6).

`python3 extract.py export.zip ausgabe/ [--from-date 2026-01-01]` liest nur `conversations*.json` direkt aus dem ZIP. Bilder und Ton bleiben unangetastet.
Nur Standardbibliothek, bei einer lokalen Datei kein Netzwerk. Ergebnis: `chats.jsonl.gz` (Text je Gespräch), `index.csv`, `report.json`.

- Jedes Gespräch steht im Ergebnis oder im Bericht. `complete:false` und Rückgabewert 1, wenn etwas fehlt oder die Datei abgeschnitten ist.
- Nur der sichtbare Zweig wird übernommen, Nachrichten auf anderen Zweigen werden gezählt.
- Messung: 527 MB JSON in 2,6 s mit 25 MB Speicher (Claude-Arbeitsumgebung).
- **Ohne Herunterladen:** `python3 extract.py - ausgabe/ --url-file adresse.txt` liest über HTTP-Bereichsabrufe nur die nötigen Teile. Die Adresse ist ein Geheimnis: Datei mit Rechten 600, danach löschen. Sie erscheint in keiner Ausgabe. Mit dem echten Server von OpenAI noch nicht getestet.
- Prüfen: `python3 test_extract.py` (6).
- Die Ausgabe ist privat. Sie gehört nicht ins Repo und nicht in den Artifact Exchange.

Zweiter Schritt, das Destillieren (Entscheidungen, Aufträge, Zusagen, jeweils mit Fundstelle), beginnt erst mit den echten Daten.
