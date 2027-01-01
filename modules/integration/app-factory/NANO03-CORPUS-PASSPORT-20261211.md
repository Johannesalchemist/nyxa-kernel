# Nano.03 – Lizenzpruefung und Korpus-Passport (2026-12-11; Download freigegeben durch Johannes, "Lizenzpruefung zuerst")
Pruefung anhand der Original-Lizenzangaben der Dateneigentuemer (HF-Karten/LICENSE, Repo), keine Rechtsberatung. Regel: nur Korpora mit **klar belegter, freier Lizenz** werden geladen.

| Kandidat | Befund (Quelle) | Entscheidung |
|---|---|---|
| **LR-Sum (bltlab/lr-sum), Teil `eng`** | HF-Karte: CC BY 4.0; Quelltexte = gemeinfreie VOA-Newswire (Multilingual Open Text v1.6); Referenzen menschlich geschrieben; Paper ACL Findings 2023 | **freigegeben, geladen** (nur Englisch) |
| LR-Sum Deutsch | in der Sprachliste der Karte **nicht enthalten** | nicht verfuegbar |
| CourtPressGER / rusheeliyer/german-courts | Repo ohne LICENSE-Datei; HF-Datensatz ohne Lizenzfeld; Paper-Aussage (CC BY 4.0) nicht am Datensatz bestaetigt; Daten im Repo nur als LFS-Zeiger. Texte = amtliche Pressemitteilungen/Urteile, urheberrechtlicher Status nicht belegt | **nicht geladen** (Lizenz unbelegt). Repo-Code liegt als 7-MB-Klon ausserhalb des Projekts (`/home/user/sebastiannagl/courtpressger`, nur Code, keine Daten); Rueckfrage an die Autoren/Eigentuemer noetig |
| 20min-XD (ZurichNLP) | LICENSE: © TX Group AG / 20 Minuten, **ausschliesslich nicht-kommerzielle Forschung**, Vervielfaeltigung/Verbreitung ohne Genehmigung untersagt | **nicht geladen** (Einschraenkung unvereinbar mit Projektnutzung ohne Genehmigung) |
| MLSUM (reciTAL/GEM) | Lizenz `other`; nicht-kommerzielle Forschung, Urheberrecht bei Rechteinhabern; Referenzqualitaet fraglich | **nicht geladen** |
| DBS, GeWiki, WikinewsSum, CNN/DM, XSum | Lizenzen nicht am Original geprueft (Share-Alike/NC-Hinweise) | nicht geladen, offen |

## Geladene Daten (Provenienz, Hashes, Datentrennung)
Ablage ausserhalb von Git: `/home/user/data-nano03/lrsum-eng/` (Rohdaten NICHT im Repo).
Quelle `https://huggingface.co/datasets/bltlab/lr-sum/resolve/main/eng/<split>-00000-of-00001.parquet`, abgerufen 2026-12-11 (UTC).
| Datei | Zeilen | Bytes | SHA-256 (= HF-LFS-oid, Gleichheit geprueft) |
|---|---|---|---|
| `test.parquet` | 2622 | 6 073 493 | `28ecfe90eea70859e7e2de387580f5a39722a2ec2f1952252c1ce2a4b52dd18e` |
| `validation.parquet` | 2621 | 5 988 387 | `a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c` |
`train.parquet` (20 976 Zeilen, 48 079 283 Bytes, SHA-256 `2df16925911f6c0df1e39091509fcc1881cf7f810165a65ba83921ee30f447f2` = HF-oid, Gleichheit geprueft) wurde fuer das Realtext-Training nachgeladen (Auftrag Nano.03 Realtext-Training, 2026-12-11; CC BY 4.0 deckt Training bei Namensnennung). Verwendet: 4000 zufaellig gezogene bereinigte Trainingsdokumente (Seed 7). Dublettenbereinigung: `nano-dev/realtext03/prep_report_20261211.json`, Nachpruefung `overlap_recheck_20261211.json`; Splits-Hash `d44c9244bd3cc496f192dbf91363011b96d36be8662716634ef744e2e7218eba`. Felder: id, url, title, summary, text. Textlaenge Median ~475 Woerter, Referenz Median 22 Woerter, keine leeren Referenzen.
**Datentrennung:** `validation` = Entwicklung/Gate-Kalibrierung; `test` = versiegelter Holdout; er wurde nur automatisiert gehasht (Dublettenpruefung) und genau einmal nach dem Freeze ausgewertet (Ergebnis: `NANO03-REALTEXT-RESULT-20261211.md`); Inhalte wurden nicht gelesen. Danach gilt `test` als verbraucht (kein weiteres Modell ohne neuen Holdout). Keine Teilung nach Satz, nur nach Dokument; nichts davon geht in Training oder Generator.
## Einschraenkungen (verbindlich zu berichten)
Nur **Englisch**, Newswire (VOA) mit hohem Lead-Bias; Referenz = kurze redaktionelle Zusammenfassung (abstraktiv) -> Gold fuer Extraktiv-Nano.03 nur als **Orakel-Extraktion** (greedy ROUGE, extraktive Naeherung). Deutscher Realtext-Nachweis bleibt offen (CourtPressGER-Lizenz klaeren oder von Codex/Ari von Hand geschriebene Dokumente). Qualitaetspruefung der Referenzen: Stichprobe vor Gate-Festlegung (naechster Schritt, validation).
