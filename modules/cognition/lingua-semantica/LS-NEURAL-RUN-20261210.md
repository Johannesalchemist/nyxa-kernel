# LS neural tagger run (2026-12-10) — Ergebnis: gemischt, kein Generalisierungsnachweis

Skript `ls_neural.py` (gelernter Averaged-Perceptron-Rollentagger + symbolischer Assembler zum v0.2-AST). Teacher = Generator mit Satzfamilien und Wortsplits. Parser-Freeze e32911f. CPU, ~0,4 s Training (800 Zeilen), ~20 MB RSS, keine GPU/Kosten.

## Befunde
- Validierung (Trainingsfamilien): 1.0 auf allen Metriken. Das ist Auswendiglernen der Familien, kein Beleg.
- **Gold-Fehler gefunden (nachträglich, nach Sicht der Holdout-Ergebnisse):** In `agreed_that` war "everyone" mit Rolle `O` gelabelt, der AST enthielt keinen Quantor. Der Tagger sagte korrekt `Q_all` voraus. Korrigiert auf `Q_all`. Beide Läufe bleiben als Evidenz: `..._goldv1_asrun.json` (Original) und `..._goldv2.json` (korrigiert). Dass der eingefrorene Regel-Parser auf Gold v2 von 0.443 auf 0.803 steigt, stützt die Korrektur, ersetzt aber keine unabhängige Prüfung. Gold v2 ist ein vom selben Autor nachträglich geänderter Standard.
- Unseen families, AST exakt (Gold v2): Regel-Parser 0.803, Tagger 0.713 (Seed 1). Der Tagger schlägt den Regel-Parser nicht; Scope-Genauigkeit 1.0, Sentiment-View 0.823 vs 0.897.
- **Designgrenze:** Die Rolle `BUT` kommt in keiner Trainingsfamilie vor; `but_clause` ist für den Tagger prinzipiell nicht lernbar. Das ist ein Teacher-Defizit, kein Modellversagen.
- Ungesehene Wörter: Tagger 0.09–0.17 AST exakt, Regel-Parser 0.13–0.23 (strict) bei Coverage 0.52–0.57. Beide schwach.
- Nicht umgesetzt: Arm B (gleichbudgetiertes gelerntes Modell ohne LS), Nano02/Intent-Transfer, Kontrastpaar-Genauigkeit. Die Aussage "LS-Struktur hilft beim Lernen" ist damit NICHT belegt.

## Reproduktion
`python3 ls_neural.py > evidence_ls_neural_20261210_goldv2.json` (Seeds 1–3). Gewichte Seed 1: `ls_tagger_seed1.weights.json`.
