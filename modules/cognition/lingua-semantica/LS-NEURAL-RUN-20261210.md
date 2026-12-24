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

## Nachtrag: Arm B (gleich budgetiert, ohne LS) und Kontrastpaare — `ls_armB.py`, `evidence_ls_armB_20261210.json`
B = flacher Averaged-Perceptron auf Uni+Bigram-Bag, Ziel = 3-Klassen-Sentiment-View des Gold-AST; gleiche 800 Zeilen, 6 Epochen, Seeds 1–3, ~20 MB RSS. C = Tagger+Assembler (None zählt als falsch). Kontrastpaar = Satz vs. Satz ohne Negator, nur Paare mit unterschiedlichem Gold-View; "both_ok" = beide korrekt.
| Set (Seeds 1–3) | B Acc | C Acc | B both_ok | C both_ok |
|---|---|---|---|---|
| ungesehene Familien | 0.67–0.69 | 0.82–0.82 | 0.30–0.38 | 0.64–0.65 |
| ungesehene Familien+Wörter | 0.37–0.44 | 0.31–0.46 | 0.00 | 0.16–0.22 |
| Trainingsfamilien, ungesehene Wörter | 0.43–0.46 | 0.29–0.56 | 0.00 | 0.17–0.30 |
| Validierung | 0.64–0.67 | 1.0 | 0.36–0.44 | 1.0 |
Lesart: Bei ungesehenen Familien hilft die Struktur messbar (Acc +0.14, Kontrast ~2x). Bei ungesehenen Wörtern ist die Acc nicht besser und streut stark über Seeds; B erkennt dort nie ein Kontrastpaar, C in 16–30 %. Alles synthetisch, selber Autor für Teacher, Gold und Parser; keine Aussage über echte Sprache. Nano02/Intent-Transfer weiterhin offen.

## Nachtrag: Transfer auf Nano02 v2 — `ls_nano02_transfer.py`, `evidence_ls_nano02_transfer_20261210.json`
Aufgabe: Nano02-v2-Sentiment (3 Klassen), Blind-Holdout mit neuen Templates (n je 300) und `blind_never` (n=90, nur Label neg), Seeds 1–3. Arme: Nano02 logreg, Nano02 rule_neg, LS A (eingefrorener Parser), LS C (Tagger+Assembler, nur auf dem LS-Teacher trainiert, nie auf Nano02-Daten).
- blind: logreg 1.0, rule_neg 1.0, LS A 1.0, LS C 0.845–0.891 (Coverage 1.0).
- blind_never: logreg 0.0, rule_neg 0.0 (bestätigt Codex' 0/12), LS A 1.0, LS C 1.0. Macro-F1 0.333 ist ein Artefakt (nur eine Klasse im Set).
Lesart: LS A/C beherrschen "never" ohne Nano02-Training, weil `never` als Negationsoperator im LS-Lexikon steht. Das Wort stammt aus meinem Lexikon, und Nano02-Stresssatz und LS-Parser hat derselbe Autor geschrieben: KEIN unabhängiger Beleg. Auf `blind` bringt LS keinen Vorteil gegenüber rule_neg. Kein Produktions-GO; Codex-Blindprüfung steht aus (wartet auf das gesammelte Snapshot-Refresh).
