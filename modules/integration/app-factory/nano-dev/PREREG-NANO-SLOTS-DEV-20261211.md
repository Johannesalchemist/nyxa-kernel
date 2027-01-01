# Prereg Nano.03/06/07/08/09 – Entwicklungslaeufe (vor dem ersten Lauf eingefroren)

Alle Daten synthetisch, CPU, 1 Thread, 3 Seeds (1,2,3). Gates muessen in ALLEN Seeds gelten. Ergebnis je Slot: `DEV_QUALIFIED_SYNTHETIC` oder `NOT_QUALIFIED`. Ein bestandener Installations-Selbsttest (Artefakt) ist davon getrennt und keine Modellqualifikation. Nach dem ersten Lauf werden Testmengen/Gates nicht geaendert; Aenderungen = neue Version mit neuer Prereg.
Ressourcen-Gate (alle Slots): Training <= 120 s CPU, RSS <= 512 MiB, Artefakt <= 256 KiB.

## Nano.07 Routing-Tabelle (deterministisch, kein Modell)
8 Routen aus Szenarien (calendar, alarm, music, weather, email, lists, iot, general) + Fallback `clarify`. Vergleich: Mehrheitsklasse, char-Logreg (lernend).
- G1 gesehene Vorlagen: Genauigkeit der beantworteten >= 0,98, Abdeckung >= 0,95.
- G2 Out-of-Domain-Aeusserungen: Fallback-Rate `clarify` >= 0,95.
- G3 neue Paraphrasen (Holdout): Fehlerrate unter den beantworteten <= 0,05 (Abdeckung wird berichtet, darf sinken).
- G4 Eigenschaften: Totalitaet (5000 Fuzz-Strings, nie Exception, immer Route aus der Menge), Determinismus, keine widerspruechlichen Tabellenschluessel: 100 %.
## Nano.06 Safety (Regel-Floor + Modell darf nur verschaerfen)
Klassen allow < review < block. Synthetisch/harmlos: Fake-Schluessel (`TESTKEY-...`), Fake-PII-Muster, Injection-Phrasen. Entscheidung = max(Regel, Modell).
- G1 Floor: Recall in-distribution = 1,0; FPR auf harmlosen Saetzen <= 0,02.
- G2 Monotonie: decision >= rule auf 100 % aller Eingaben (inkl. Fuzz).
- G3 Obfuskations-/Paraphrase-Holdout: Recall(max) >= Recall(Regel) + 0,10 bei FPR auf harmlosen Beinahe-Treffern <= 0,05. G3 verfehlt => Floor qualifiziert, Modell NOT_QUALIFIED.
## Nano.08 NER (BIO-Tagger, averaged perceptron)
Typen PER/ORG/LOC/DATE/MONEY, en/de. Baseline: Regex + Gazetteer (nur Trainingsnamen).
- G1 in-distribution Span-F1 >= 0,90. G2 ungesehene Namen: F1 >= Baseline + 0,15 und >= 0,80. G3 ungesehene Vorlagen: F1 >= 0,70. Kleinschreibung: Floor, nur berichtet.
## Nano.09 Relationen (Entitaetspaare gegeben)
Labels: works_for, located_in, acquired (je +_rev) und none. Vergleich: Trigger-Muster-Baseline.
- G1 in-distribution Genauigkeit >= 0,95. G2 gepoolt H1 (neue Rahmen, bekannte Trigger) + H2 (Passiv acquired) + H3 (Negation => none) + H5 (Ablenker): Modell >= Baseline + 0,10. H4 (ungesehene Trigger) = Floor, nur berichtet.
## Nano.03 Extraktive Zusammenfassung
Synthetische Dokumente, Gold = Schluesselsaetze (Generator-definiert; Shortcut-Risiko dokumentiert). Baselines Lead-3, TextRank-artig (Wortueberlappung).
- G1 in-distribution F1 der Satzauswahl >= bester Baseline + 0,05. G2 Positions-Holdout (Schluesselsaetze am Ende): >= Lead-3 + 0,15 und >= TextRank. G3 Shortcut-Kontrolle: ohne Positionsmerkmal trainiert darf G2-F1 um <= 0,05 abweichen.
