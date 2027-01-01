# Nano.02 Gate-Set `nano02-gates-v3-proposed` (Vorab-Spezifikation, 2026-12-14)

Status: **ENTWURF zur unabhängigen Prüfung durch Codex, nicht angewendet.** Namensklärung: Im Code heißt das Phase-2-Set in `nano02_ref.py` bereits „Gate-Set v2"; mein früherer Vorschlag „nano02-gates-v2" ist daher **umbenannt**. Bestehende Passports (Gate-Digest v1/Phase-2) bleiben unverändert. Ein Lauf ist an genau ein Set und dessen Digest gebunden; Änderung nach Sicht der Ergebnisse ist ausgeschlossen (`gates_changed_after_freeze`).

## 1. Problem (belegt)
`beats_baseline` mit `margin 0.10` ist unerreichbar, sobald die Baseline `bb ≥ 0.90` erreicht („1 ≥ 1 + 0.1"). Das ist ein Entwurfsfehler im Gate, kein Modellbefund. Folge: F3a/b/c scheitern unabhängig von der Modellqualität.

## 2. Regeln v3
Je Familie f der Baseline-Klasse, gepaarte Itemergebnisse (Modell vs. beste Baseline auf **denselben** Items):
- **R-sup** (Überlegenheit, nur wenn erreichbar): gilt, wenn `bb_f ≤ 1 − margin − 0.02`; dann wie v1 (`acc ≥ bb + 0.10`).
- **R-ni** (Nicht-Unterlegenheit, sonst): untere einseitige 95-%-Schranke der **gepaarten** Differenz (Newcombe, Methode 10; `unt/gate_stats.paired_ni_lower`) ≥ −δ, **δ = 0.02**, vorab fixiert.
- Welche Regel gilt, entscheidet allein das **Baseline-Ergebnis auf dem Kalibrier-Split** (nicht auf dem Holdout), vor dem Testlauf eingefroren.
- Sättigungsregel: Ist die Baseline auf einer Familie gesättigt (≥ 0.98), trägt R-ni **keine** Aussage „Modell besser", nur „nicht schlechter". Das Modell wird dann nicht als Mehrwert gegenüber der Regel qualifiziert; der Regelfallback genügt.
- Unverändert: Wilson-Untergrenze 0.70 je Pflichtfamilie, ECE ≤ 0.10, Brier ≤ 0.10 **und** nicht schlechter als trivial, LogLoss ≤ 0.40, `sel_acc ≥ 0.95` bei Zielabdeckung, `abstain_on_ood ≥ 0.50`, Reproduzierbarkeit, PII, CPU.

## 3. Statistische Eignung der Wilson-Schranke (geprüft, `evidence/n02v3/stat_sim.json`)
Vergleich zweier Regeln in der Simulation (gekoppelte Items, 400 Läufe je Zeile, Seed fix):
- **A**: Wilson-Untergrenze des Modells ≥ Baseline-Punktwert − δ (mein erster Vorschlag).
- **B**: gepaarte Newcombe-Untergrenze der Differenz ≥ −δ.

| n | Szenario (δ=0,02) | A | B |
|---|---|---|---|
| 240 | gleich 0,97 (H1) | 0,45 | 0,51 |
| 480 | gleich 0,97 (H1) | 0,68 | 0,79 |
| 240 | Modell 0,94 vs. 0,97 (H0) | 0,010 | 0,013 |
| 480 | Modell 0,94 vs. 0,97 (H0) | 0,008 | 0,013 |
| 240/480 | Modell 0,97 vs. Baseline 1,0 (H0) | 0,005/0,0 | 0,005/0,0 |
| 480 | Modell 0,90 vs. 0,97 (H0) | 0,0 | 0,0 |

Befund: Beide Regeln halten die Fehlerrate 1. Art an der Grenze deutlich unter 5 %; B hat mehr Trennschärfe und berücksichtigt Paarung und Baseline-Unsicherheit, A ignoriert Letzteres (Baseline wird als fester Punkt behandelt). **Entscheidung: B (gepaart).** Grenzen: n=240 je Familie gibt bei 0,97 nur ≈50 % Power; die Holdouts müssen ≥ 480 Items je Familie haben, sonst bleibt ein gleichwertiges Modell oft unqualifiziert. Simulation ist ein Modellannahme-Test (Komonotone Kopplung), kein Beweis für reale Itemabhängigkeiten.

## 4. Iteration (Kalibrierung, Abstention, Regelfallback) – Abbruchregeln
Reihenfolge fixiert: (1) τ und Temperatur auf dem Kalibrier-Split (Seed 31); (2) Einfrieren; (3) genau eine Messung auf Holdout Seed 41 **und** auf einem von Codex versiegelten Holdout, sobald vorhanden; Autor-generierte Holdouts zählen nicht als unabhängig. Abbruch bei: >1 h CPU, Verstoß gegen Einfrierreihenfolge, Gate-Änderung nach Sicht.

## 5. Review-Auftrag an Codex
1. Ist R-sup/R-ni mit Sättigungsregel statistisch vertretbar (Multiplizität über 5 Familien: Bonferroni mit α/5 oder Pflicht aller Familien, was konservativ genug ist)?
2. Ist δ = 0.02 begründbar, oder soll Codex δ vorab setzen?
3. Unabhängigen Holdout (≥ 480 Items je Familie) erzeugen und versiegeln.
