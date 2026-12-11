# PREREG Nano.02 v4 — hybrider relationaler Ansatz (2026-12-11, VOR dem ersten Auswertungslauf)

Frage: Verbessern getrennte Repräsentationen (Lexikon · Syntax/Teilsatz · Komposition · Negationsreichweite · Kontext) die Generalisierung auf **neue Familien**, verglichen mit neuronalen, deterministischen und hybriden Ansätzen bei vergleichbaren Ressourcen? Synthetisch, Autor = Claude (Generator, KB, Konventionen, Operatorinventar), keine Realweltaussage, kein Produktiv-GO. Codex-Review des Designs steht aus.

## Arme
N1 logreg Wort+Bigramm+Zeichen-3..5 (v3-Arm F, Hyperparameter auf Val) · N2 MLP (gehashte Bag-Merkmale, 64 Hidden) · D1 `rule_D` aus v3 (unverändert, vor v4 festgelegt) · D2 = D1 + handgeschriebene KB-Kontextregeln (gleiches Wissen wie R, keine Lernanteile) · **R** relational (gelernt: Lexikon inkl. Kontext (Wort, Klasse), Token→Operator-Zuordnung; geliefert: Operatorinventar {IDENT, NEG, AFTER, SUBORD, NEUT}, Satzgrenzen, KB (Nomen→Klasse, Antonyme)) · **H** Gate: R, falls R im ausgewerteten Teilsatz ≥ 1 Polaritätswort findet (oder Frage), sonst N1 · Ablationen: R ohne KB-Kontext, R ohne Operatoren. Training aller Arme: dieselben 3000 Sätze (alle v3-Konstruktionen + Kontextbeispiele), 1 Thread; Ressourcen werden je Arm gemessen.

## Holdout-Familien (vorab festgelegt, alle mit neuen Nomen/Rahmen, Seeds 1–3, n je Seed in der Evidenz)
| Familie | Prüft |
|---|---|
| F0 Kontrolle | bekannte Konstruktionen, neue Nomen (Zulassungsgate) |
| F1 Konzessiv umgestellt | „X war A, although it was B“ (Hauptsatz zuerst; Training nur Konzessiv am Satzanfang) → Syntax/Teilsatz |
| F2 gestapelte Negation+Grad | „not/never + very/really/… + A“ → Negationsreichweite über Grad-Token |
| F3a Kontext, neue Nomen | „long/loud“ + ungesehene Nomen der gesehenen Klassen (Klasse nur über KB) |
| F3b Kontext, ungesehene Adjektive | „short/quiet“ (Antonym-Relation der KB) + gesehene Nomen |
| F3c beides ungesehen | |
| F4a/F4b ungesehene Cues | „yet/doch“ (Kontrast), „hardly/kaum“ (Negation) — **Floor-Familien**, ohne vortrainiertes Wissen nicht lösbar; berichtet, nicht gated |
| F6 ungesehenes Lexikon | Floor, nicht gated |
Konventionen: wie v3; Kontextpolaritäten: long/lang: Zeit-Nomen neg, Dauer-Nomen pos; loud/laut: Maschine neg, Freizeit pos; Antonyme kehren um. Rahmen der F3-Test-Sätze sind im Training nicht vorhanden. F3a/F3b/F3c haben nur n = 40–60 je Seed (kleine Rahmenmenge); Konfidenzintervalle (Wilson) werden berichtet.

## Gates (fest)
- **G0 Zulassung:** Arm wird nur gewertet, wenn F0 ≥ 0,95.
- **G1 Generalisierung (Mechanismusfamilien gepoolt F1+F2+F3a):** R (oder H) übertrifft den besten der Arme N1, N2, D1, D2 um ≥ 0,10 Accuracy, und die untere Wilson-Grenze von R liegt über dem Punktwert des besten Vergleichsarms, in allen 3 Seeds.
- **G2 Ablationsbeitrag:** Entfernen von KB-Kontext senkt F3a um ≥ 0,2; Entfernen der Operatoren senkt F1 oder F2 um ≥ 0,2 (sonst gilt der Mechanismus als nicht kausal belegt).
- **G3 Ressourcen:** R-Parameter ≤ 64 KiB (JSON), Training ≤ 120 s CPU, Peak-RSS ≤ 512 MiB.
- **Status:** G0∧G1∧G2∧G3 → `DEV_QUALIFIED_SYNTHETIC` (nur lokal, Codex-Reproduktion und unabhängige Paraphrasen ausstehend, kein Produktiv-GO); sonst `NOT_QUALIFIED` mit Befund je Familie. Installationstest-Gate (Artefakt lädt, Selbsttest besteht) ist davon getrennt und ersetzt keine Qualifikation.

## Offenlegung vor dem Lauf
Vor dem Einfrieren habe ich einmal R auf Seed 1 diagnostisch auf Val/F0/F1 geprüft: Das Operatorlernen hatte für das deutsche Konzessiv-Pronomen „er“ (nur maskuline Trainingsnomen) einen Shortcut gelernt (`er`→AFTER, `obwohl`→IDENT). Reaktion: Trainingsdiversität (feminine/neutrale Trainingsnomen „die Reise“, „das Essen“) — eine Änderung der Trainingsdaten, nicht des Testsatzes oder der Gates. Keine weitere Anpassung nach Sicht von Holdout-Ergebnissen. Für die Aussage zählt: Das Operatorlernen aus rein beobachtbaren Daten ist nicht identifizierbar, wenn ein Pronomen mit dem Cue perfekt korreliert; das wird als Befund berichtet.
