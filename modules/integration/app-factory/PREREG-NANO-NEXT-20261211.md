# Prereg Nano-NEXT (v5 und naechste Generationen) – VORBEREITUNG, vor jedem Lauf (2026-12-11)

Status: **Vorbereitung. Keine Auswertung. Gates werden nicht abgesenkt** (Gates 02: PREREG-NANO02-V4 G0–G3 unveraendert; 03/06/07/08/09: PREREG-NANO-SLOTS-DEV G1–G4 unveraendert). Neue Generationen heissen v5 (02) bzw. dev2 (andere). Alle Generatoren und Holdouts sind **neu** (neue Seeds 11–13, neue Vorlagen/Familien), keine Wiederverwendung der v4-/dev1-Testmengen. Optimierung auf frueheren Testdaten verboten; die frueheren Testmengen gelten als verbrannt fuer Modellwahl.

## A. Gemeinsame Regeln
1. **Shortcut-Gate (neu, vor Training):** `nano-dev/shortcut_audit.py` ist Pflicht; je Holdout darf jedes triviale Merkmal-Modell (Typpaar, Ziffer, Position, Laenge, Einzelwort) hoechstens Mehrheitsklasse + 0,10 erreichen. Generator, der das verfehlt, ist nicht zulaessig.
2. **Freeze-Manifest** vor Auswertung: Commit, SHA-256 von Generator, Featurizer, Konfiguration, Hyperparametern; Auswertungsmengen erst danach erzeugt und gehasht.
3. **Unabhaengige Holdouts:** Mindestens eine Familie je Slot wird **nicht vom Modellautor** konstruiert (Codex oder Ari), vorab gehasht und versiegelt. Wer konstruiert: Entscheidung Johannes (analog RFI-01-A2). Bis dahin laufen nur Autor-Holdouts, gekennzeichnet "Autor-Holdout".
4. 3 Seeds, alle Gates in allen Seeds; Ressourcen-Gate wie bisher.
## B. Nano.02 v5
Ziel: Kontext-Mechanismus (F3) und Floor-Familien ohne Handkopplung; Hypothese zu pruefen: Kontextschluessel (Wort, Nomenklasse) wird gelernt, wenn Klasse aus Nachbarschaft statt KB kommt.
- Neue Familien: F1' (Konzession mit neuen Konjunktionen, nur im Test), F2' (Negation+Gradwort+Quantor), F3' Kontext mit **drei** neuen Adjektiv-Nomen-Paaren je Klasse (n ≥ 150 je Familie, Wilson-Intervall berichtet), F4' ungesehene Cues (Floor), F6' ungesehene Lexik (Floor), F7 Mehrfachsaetze mit Ablenker.
- Arme: N1, N2, D1, D2, R (Kontextschluessel gelernt), R-NoKB, R-NoOps, H; **zusaetzlich** LS-Parser-Arm (LS v0.2 als vorhandene Struktur-Komponente, Referenz) und Oracle-Arm (Gold-Struktur, nur obere Schranke).
- R-Aenderung (vor Lauf festgelegt): Nomenklasse wird aus Trainingsverteilung geclustert (Koinzidenz Nomen–Polaritaet), nicht aus Autor-KB; KB nur fuer D2. Aenderungen an R nach Sicht der Ergebnisse nicht erlaubt.
- Gates: G0 F0 ≥ 0,95; G1 gepoolt F1'+F2'+F3' Vorsprung ≥ 0,10 vor bestem N1/N2/D1/D2, Wilson-Untergrenze > bester Vergleichspunkt, alle Seeds; G2 KB-/Cluster-Ablation senkt F3' ≥ 0,2, Operatoren-Ablation senkt F1' oder F2' ≥ 0,2; G3 Ressourcen.
## C. Naechste Generationen der nicht qualifizierten Slots
| Slot | Ursache (ANALYSE) | Aenderung (vorab) | Gates |
|---|---|---|---|
| 06 dev2 | Modell ueberflaggt Beinahe-Treffer | Negativdaten mit "Erwaehnen vs. Verwenden" und Negation im Training (nicht im Holdout); Abstention-Schwelle auf Validierung fixiert; Floor unveraendert | unveraendert (G1–G3), Beinahe-Treffer-FPR ≤ 0,05 |
| 07 dev2 | Tabelle nur Oberflaeche; Mehrfachintent | Tabelle + deterministische Pruefregeln (Negations-/Mehrfachtreffer → clarify mit Begruendung); Vergleich gegen lernenden Arm | G1–G4 unveraendert; G3 Fehlerrate ≤ 0,05 |
| 08 dev2 | Vorlagen-Instabilitaet | ≥ 24 Trainingsvorlagen aus ≥ 6 Konstruktionstypen, Holdout-Vorlagen nach Konstruktionstyp getrennt (nicht nur einzeln neu) | G1–G3 unveraendert (G3 F1 ≥ 0,70 in allen Seeds) |
| 09 dev2 | Passiv/Negation 0,0, Typpaar-Anteil | Generator ohne Typpaar-Shortcut (Typpaar je Relation uniform ueber alle Labels via none/Gegenrelationen), Passiv und Negation als **Trainings**konstruktionen in Teilmenge der Rahmen, andere Rahmen nur im Holdout | G1, G2 unveraendert (gepoolt ≥ Muster + 0,10); Shortcut-Gate |
| 03 | Gold generatordefiniert | siehe D | – |
## D. Nano.03 – unabhaengiger Realtext-Benchmark (Vorbereitung, keine Daten geholt)
- **Quelle:** oeffentlich lizenzierte Korpora mit menschlichen Zusammenfassungen, DE und EN (Kandidaten zu pruefen: Lizenz, Weitergabe, Verfuegbarkeit): Nachrichten-/Wikipedia-Zusammenfassungskorpora. **Nichts geladen; Netzzugriff/Lizenzpruefung offen (Johannes/Ari).** Alternative ohne Fremdkorpus: von Menschen (Ari/Codex/Johannes) geschriebene Dokumente mit Gold-Annotation.
- **Gold:** extraktives Orakel (greedy ROUGE-1-F gegen Referenzzusammenfassung) – Orakel-Obergrenze wird je Dokument berichtet.
- **Splits:** nach Quelle/Zeitraum (nicht zufaellig), Dokumente mit Duplikat-/Near-Duplicate-Pruefung (Shingle-Jaccard), Holdout versiegelt (SHA-256) und vom Modellautor nicht gesehen; Trainings- und Holdout-Quelle disjunkt.
- **Schwere:** Stratifizierung nach Lead-Bias (Anteil der Orakelsaetze in den ersten 3 Saetzen); Holdout-Stratum "Lead-schwach" gesondert gewertet.
- **Metriken:** ROUGE-1/2/L-F1 der Auswahl (k wie Referenzlaenge), Satz-F1 gegen Orakel; Baselines Lead-3, TextRank, Zufall, Orakel; Konfidenzintervall ueber Dokument-Bootstrap.
- **Gate:** Modell ≥ Lead-3 + 0,03 ROUGE-1-F und ≥ TextRank auf Gesamt **und** auf Lead-schwachem Stratum; Shortcut-Audit (Position/Laenge/Ziffer) ≤ Mehrheit + 0,10 auf dem Stratum.
- **Datenpass:** `data-passports/` mit Herkunft, Lizenz, Hash, Splitregel (analog bestehende Passports).
## E. Reihenfolge und Freigaben
Autorisierte CPU-Entwicklung: ja (Generatoren, Shortcut-Audit, Prereg). Laeufe von v5/dev2 erst **nach** Commit dieser Prereg + Freeze-Manifest. Netz-/Lizenzschritte und Wahl des externen Holdout-Konstrukteurs: Entscheidung Johannes. RFI/ICL/Produktion: unveraendert HOLD/NO-GO.
