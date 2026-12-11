# Nano / LS – naechste Iteration (2026-12-11): Punkte 3–7 des Auftrags
Entwicklungs-/Analysestand, keine Produktivfreigabe, keine RFI-Implementierung; HOLD/NO-GO unveraendert.

## 3. Nano.08 – vorgemerkter Kooperationskandidat
Registry `nano.08.cooperation_candidate`: synthetisch qualifiziert (dev2 G1–G3, 3 Seeds; unseen Namen F1 0,85–0,96, Konstruktionen 0,86–0,94; Kleinschreibung nur 0,18–0,32). Vormerkung nur fuer die spaetere kontrollierte Oracle-/LS-Studie (nur Entitaets-Spans als Eingabestruktur fuer Nano.09/02); kein Einbau, kein Produktivpfad, keine Aussage fuer natuerliche Texte (Nano.08 hat keine Realtext-Evidenz).

## 4. Lingua Semantica v0.2 – F1-Konventionskonflikt (gemessen, v6-Holdout, 300 Saetze Seed 21)
Befund: LS liefert auf F1 (Konzession "X war pos, obwohl/although Y neg war", Gold = Hauptsatz) in **300/300 Faellen das Gegenteil des Golds** und antwortet mit unveraenderter Unsicherheit (0,175 wie bei Einfachsaetzen). Mechanik (Parser-Ausgabe): fuer "The session was great, although it was poor." entsteht nur **eine** `prop` mit `predicate: poor` – "although"/"obwohl" ist in `ls_parser.py` kein Konnektiv (nur but/aber/and/und/not only…sondern auch), der erste Teilsatz wird still verworfen ("letztes Polaritaetswort gewinnt").
Unterscheidung:
- **Interpretationskonvention (legitim):** "X aber Y" -> Y (Benchmark und LS stimmen ueberein); "letzter Teilsatz zaehlt" ist fuer `but` vertretbar. Die Gold-Konvention "Konzession -> Hauptsatz" ist eine (linguistisch gaengige, aber nicht zwingende) Setzung; eine gemischte Lesart (neu/ambivalent) waere ebenfalls vertretbar. Dieser Anteil ist nur durch eine explizit dokumentierte Konvention zu klaeren, nicht zu "reparieren".
- **Tatsaechliche semantische Fehlleistung (nicht Konvention):** (a) kein Konzessions-/Subordinationsoperator – die Struktur wird nicht abgebildet, sondern verloren; (b) die Unsicherheit signalisiert den Verlust nicht (keine Abstention, keine Absenkung). Das ist unabhaengig von der Gold-Konvention ein Befund.
Vorschlag (nur Dokumentation, keine Implementierung ohne Freigabe): LS v0.3 braucht ein `concede{main, subordinate}`-Operatorfeld + explizite Sentiment-Sicht-Konvention (Hauptsatz) als getrennt benannte Sicht; bis dahin Abstention bei unbekannter Subordination. Vergleich der beiden Sichten erst im kontrollierten Experiment.

## 5. Nano.06 / 07 / 09 – welche Defizite eine gemeinsame Struktur adressieren koennte (Hypothesen, nicht belegt)
| Slot | Defizit (dev2) | gemeinsame Struktur koennte helfen? | Begruendung / Grenze |
|---|---|---|---|
| 07 Routing | Negation/Idiome (36 % Adversarialfehler) | ja, plausibel | LS hat `not{scope,degree}`, `said`; Negationsreichweite explizit, nicht per Fenster. Grenze: LS-Lexikon klein, Idiome nicht abgedeckt, Scope `clause` nicht erzeugt |
| 09 Relation | Passiv-Transfer 0,0, Negation <=0,32 | ja, plausibel | LS-AST traegt Subjekt/Praedikat/Negation; Passiv-Normalisierung (Agens/Patiens) fehlt in LS v0.2 -> waere Erweiterung, nicht Nutzung |
| 06 Safety | Beinahe-Treffer-FPR 0,14–0,21 | nur teilweise | FPR entsteht durch Oberflaechen-Merkmale; Negation/Zitat (`said`) koennte "erwaehnt" von "verwendet" trennen; Obfuskation (Recall 0,72–0,82) ist nicht semantisch-strukturell, sondern zeichenebene -> kein LS-Beitrag |
Methodische Trennung (Studiendesign `LS-SHARED-STRUCTURE-STUDY-DESIGN-20261211.md`): (i) Einzelmodell, (ii) gemeinsame explizite Repraesentation (LS/Gold-AST als Eingabe), (iii) relationale Kollaboration (Nachrichten). Naechster Schritt ist der **Oracle-Arm mit Gold-AST** (obere Schranke) vor jeder LS-Parser-Variante; keine Synergiebehauptung. Bis dahin: keine isolierte Trainingsiteration fuer 06/07/09 ohne vorherige Defizit-Zuordnung in dieser Tabelle.

## 6. Nano.03 – Korpusbeschaffung
Status: **nicht begonnen, wartet auf ausdrueckliche Downloadfreigabe UND bestandene Lizenzpruefung** (Auftrag Punkt 6). Es wurde nichts geladen. Bei Freigabe: je Korpus Lizenztext + Quelle, SHA-256 der Rohdatei, Teilungs-Hash (Train/Val/Holdout getrennt nach Dokument, nicht nach Satz), Provenienzdatei; Referenzzusammenfassungen auf Qualitaet stichprobenartig pruefen. Kandidatenliste/Risiken: `NANO03-REALTEXT-CORPORA-20261211.md`.

## 7. Schutz externer Holdouts gegen Informationsleckage (verbindlicher Arbeitsmodus ab jetzt)
1. Claude liest Holdout-Inhalte und -Generatoren von Codex/Ari nicht (weder Dateien noch Beispiele noch Fehlerlisten); entgegengenommen werden nur SHA-256, Familiengroessen, Schema ohne Beispiele, Verfahrensergebnisse (U5-Test).
2. Modelle/Hyperparameter werden vor Erhalt der Holdout-Hashes eingefroren; nach Erhalt keine Aenderung ohne neuen Holdout.
3. Auswertung auf dem externen Holdout laeuft ueber Codex/Ari (Modell + Eingabeformat werden uebergeben, Ergebnisse als Aggregatzahlen); Fehlerbeispiele erst nach Abschluss der Modellentwicklung (Freeze-Manifest).
4. Jeder Verstoss (Einsicht) wird protokolliert und macht den betroffenen Holdout fuer die Qualifikation ungueltig.
Mailbox-Auftrag `m-94e3f451d99ba7a59d74123b0bbb31dd` enthaelt diese Bedingungen (Readback verifiziert).
