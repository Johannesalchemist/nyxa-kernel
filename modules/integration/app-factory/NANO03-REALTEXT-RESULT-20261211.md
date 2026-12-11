# Nano.03 Realtext – Ergebnis, Befunde und Einordnung (2026-12-11)
Entwicklungsnachweis, englischer VOA-Newswire (LR-Sum eng, CC BY 4.0), extraktiv, k = 2 Saetze. Prereg `PREREG-NANO03-REALTEXT-20261211.md` (Commit 0ee4a03) vor Dublettenpruefung/Training; Freeze-Manifest (dcc007b) vor der einmaligen Testauswertung; Gates unveraendert. **Von Codex nicht reproduziert.**
## Status: `NOT_QUALIFIED` (Realtext). Keine Qualifikation vergeben.
Test (n = 2555 Dokumente nach Bereinigung), ROUGE-1-F, Mittel [95-%-Bootstrap-KI]:
| Arm | ROUGE-1 | ROUGE-2 | ROUGE-L | Δ ROUGE-1 zu Lead-2 (gepaart) |
|---|---|---|---|---|
| Oracle (Referenzobergrenze) | 0,465 [0,457; 0,472] | 0,266 | 0,370 | +0,232 |
| Lead-2 (= PosOnly) | 0,232 [0,228; 0,237] | 0,075 | 0,165 | – |
| RealSem | 0,229 [0,225; 0,234] | 0,076 | 0,163 | −0,003 [−0,006; −0,0002] |
| PreBase | 0,229 [0,224; 0,233] | 0,075 | 0,163 | −0,004 [−0,006; −0,001] |
| RealBase | 0,228 [0,224; 0,233] | 0,074 | 0,162 | −0,004 [−0,006; −0,002] |
| **PreSem (eingefroren „bestes", Wahl auf validation)** | 0,227 [0,223; 0,232] | 0,074 | 0,162 | **−0,005 [−0,008; −0,003]** |
| TextRank | 0,204 [0,199; 0,208] | 0,052 | 0,146 | −0,028 |
| RealSemNoPos | 0,196 [0,192; 0,200] | 0,054 | 0,137 | −0,036 |
| SynthOld (bestehendes synthetisches Modell) | 0,187 [0,182; 0,191] | 0,046 | 0,141 | −0,046 |
| RealBaseNoPos | 0,178 [0,174; 0,181] | 0,045 | 0,121 | −0,055 |
| Random2 | 0,175 [0,171; 0,179] | 0,039 | 0,125 | −0,058 |
Gates (Test): G1 ✗ (−0,005, untere Grenze < 0), G2 ✗ (Anteil an der Orakel-Luecke −2,2 %, Soll ≥ 10 %), G3 ✗ (ROUGE-L −0,004), G4 ✗ (Stratum Thema „sports_culture", n = 62: −0,013; Punktwert-Regel), G5 ✗ (schlechter als Positions-Only), G6 ✗ formal (Spitzen-RSS des Trainings-/Auswertungsprozesses 688,5 MiB > 512, bedingt durch im Speicher gehaltene Dokumentmerkmale; Modell 753 Byte, Training 0,31 s CPU; reines Inferenzartefakt 15 MiB, 1,6–2,7 ms/Dokument), G7 ✓ (IDs disjunkt, 298 Dokumente entfernt). Dieselben Gates auf validation (Entwicklungsvorschau): gleiches Muster.
## Weitere Metriken (Test, Mittelwerte; Lead-2 / bestes PreSem / Oracle)
Inhaltswort-Recall 0,303 / 0,316 / 0,517; Redundanz (Jaccard) 0,094 / 0,104 / 0,071; erster Satz gewaehlt 1,00 / 0,84 / 0,24; Entitaetserhalt 0,452 / 0,477 / 0,597; Beziehungserhalt 0,223 / 0,253 / 0,360; Negationserhalt (Dokumente mit Negation in der Referenz) 0,313 / 0,313 / 0,615; Zahlenerhalt 0,191 / 0,215 / 0,438. Strata (Δ ROUGE-1 PreSem−Lead-2): kurze Dokumente +0,000, mittlere −0,008, lange −0,008 (KI < 0); Thema „other" −0,006, „politics_government" −0,010 (beide KI < 0), „conflict_security" +0,002, „health_science" +0,010, „economy_business" +0,002 (KI umschliessen 0); Zeit-Terzile early −0,008, late −0,009 (KI < 0), mid +0,002. Vollstaendig: `nano-dev/realtext03/test_report_20261211.json`.
## Datenintegritaet
Prereg-Regeln angewandt (`prep_report_20261211.json`): exakte Dubletten train→val 11, train→test 7, val→test 2, innerhalb train 33; Beinahe-Dubletten train→val 69, train→test 59, val→test 5, test→test 2; entfernt: train 162, validation 69, test 67. **Zusaetzliche Nachpruefung** (`overlap_recheck_20261211.json`, nur Bericht, keine Splitaenderung): nach der Bereinigung haben 69/2555 Testdokumente (2,7 %) und 45/2552 Validierungsdokumente (1,8 %) ein 5-Gramm-Containment ≥ 0,3 mit einem Dokument eines anderen Splits (Stichproben: Folgeberichte zum selben Ereignis, keine Duplikate); 188/2555 Test- bzw. 195/2552 Validierungsdokumente (7,4 / 7,6 %) teilen mindestens einen identischen langen Satz (≥ 8 Woerter) mit Train (Agentur-/Standardformeln). Der Testdatensatz wurde dabei nur automatisiert gehasht, nicht fuer Modellwahl oder Merkmale benutzt.
## Antworten auf die Kernfragen – Fakt / Inferenz / Hypothese getrennt
**1. Hilft synthetisches Vortraining?**
- *Fakt:* Test, gepaart: PreBase−RealBase +0,0004 [−0,0013; +0,0020]; PreSem−RealSem −0,0023 [−0,0039; −0,0007]. Das alte synthetische Modell allein liegt 0,046 unter Lead-2. Kein „messbarer Vorteil" im Sinne der Prereg (untere Grenze > 0 und ≥ 0,005).
- *Inferenz:* Unter diesen Bedingungen (Generator-Gold ist positionsdefiniert, lineares Modell, 4000 Realdokumente) bringt das Vortraining keinen Nutzen; bei Sem sogar leichte Verschlechterung.
- *Hypothese:* Vortraining nuetzt nur, wenn die synthetische Aufgabe dieselbe Struktur wie die Zielaufgabe hat und Positions-Shortcuts nicht belohnt; nicht getestet (kein Arm ohne Positionsgold).
**2. Eigenstaendiger Beitrag semantisch-relationaler Merkmale?**
- *Fakt:* RealSem−RealBase +0,0011 [−0,0012; +0,0033] und PreSem−PreBase −0,0015 [−0,0037; +0,0005] (beide KI umschliessen 0). Ohne Positionsmerkmale: RealSemNoPos 0,196 vs. RealBaseNoPos 0,178 (+0,019; Rand-KI ueberlappungsfrei, gepaartes KI nicht berechnet). Entitaets-/Beziehungserhalt bei RealSem leicht hoeher als bei RealBase (0,485/0,254 vs. 0,467/0,240; Rand-KI nicht separat getestet).
- *Fakt (Zusatzmessung validation, 64 089 Saetze):* Der LS-v0.2-Parser liefert nur fuer **1,7 %** der Realtext-Saetze eine Analyse (`ls_not` 0,1 %); die LS-Merkmale sind damit praktisch inaktiv. Wirksam sind die Entitaets-/Negationshinweis-Merkmale (Negationshinweis in 15,2 % der Saetze).
- *Inferenz:* Der gemessene Beitrag stammt aus einfachen Entitaets-/Negationsheuristiken, nicht aus LS; "semantisch-relational" ist hier nur die Entitaetsgraph-Zentralitaet und Verwandtes. Die Merkmale tragen Information, die Position teilweise ersetzt, aber sobald Position vorhanden ist, bleibt der Zusatz nicht von Null unterscheidbar; ein „eigenstaendiger Beitrag" ist **nicht belegt**.
- *Hypothese:* Ein relationaler Zielwert (Entitaets-/Beziehungsabdeckung statt ROUGE-1) oder ein redundanzbewusstes Auswahlverfahren koennte die Merkmale nutzbar machen.
**3. Was generalisiert?**
- *Fakt:* Ohne Positionsmerkmale liegt das Basismodell auf Zufallsniveau (RealBaseNoPos 0,178 vs. Random2 0,175), das Modell mit semantisch-relationalen Merkmalen knapp darueber (RealSemNoPos 0,196; +0,021) und beide unter TextRank (0,204) und Lead-2 (0,232). Die gelernten Modelle waehlen in 83–87 % der Faelle den ersten Satz (Lead-Verhalten). In Strata mit Schwaeche: lange/mittlere Dokumente, Politik, fruehe/spaete Zeit.
- *Inferenz:* Das Modell uebernimmt vorwiegend den Positions-Prior; Information jenseits davon wird mit 6–16 flachen Merkmalen kaum in bessere Satzwahl uebersetzt; die zusaetzlichen semantisch-relationalen Merkmale tragen ohne Position messbar Signal (+0,021 ueber Zufall), uebertreffen aber die Position nicht.
**4. Welche Fehler sind architekturbedingt?**
- *Fakt:* Lineare Satzbewertung ohne Satzinteraktion: Redundanz 0,10 vs. Orakel 0,07; Negationserhalt = Lead-2-Niveau (0,31 vs. Orakel 0,61); Orakel-Luecke 0,23 ROUGE-1 unbeschlossen.
- *Inferenz:* Pro-Satz-Merkmale ohne gemeinsame Auswahl erkennen komplementaere Satzpaare nicht; abstraktive Referenzen (20,8 % Neuwoerter) begrenzen Extraktiv-Gold.
**5. Uebertragbarkeit auf andere Nano-Modelle:** siehe `NANO-LEARNINGS-CANDIDATES-20261211.md` (Kandidaten, ungeprueft, kein Transfer von Gewichten).
## Grenzen
Englisch, VOA-Newswire; Satz = Regex-Segmentierung; eigene ROUGE-Implementierung (kein offizielles Paket, kein Stemming); Themenstrata per Stichwortregel (Proxy); Orakel-Gold greedy; Restleckage (Folgeberichte, Standardsaetze) nicht in der Bereinigung; Ressourcen-Gate G6 misst den Prozess, nicht das Artefakt; keine unabhaengige Reproduktion.
