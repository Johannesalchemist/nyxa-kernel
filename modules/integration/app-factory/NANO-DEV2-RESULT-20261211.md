# Nano.02 v5 und dev2 (06/07/08/09): Ergebnis (Entwicklungsnachweis, synthetisch, nicht von Codex reproduziert)

Prereg vor Laeufen: `nano02/PREREG-NANO02-V5.md`, `nano-dev/PREREG-NANO-DEV2-20261211.md` (committet vor dem jeweiligen Lauf). Seeds 11–13, CPU 1 Thread, Peak-RSS 53 MiB (v5) / ≤ ~25 MiB (dev2), Training je Arm ≤ ~5 s. Gates unveraendert. Shortcut-Audit vor jedem Lauf (v5: `evidence_v5_shortcut_audit_20261211.json`, 0 Verletzungen; 09-dev2: Typpaar-Shortcut-Gate im Lauf, 0 Verletzungen). Artefakte: `nano-artifacts/build_nano_dev2_artifacts.py` (bytegleich reproduzierbar, Selbsttests 5/5, 6–35 KiB).

| Slot | Gates (alle Seeds) | Status |
|---|---|---|
| nano.02 v5 (R) | G0–G3 **formal erfuellt** (G1 R 0,91–1,00 vs bester Vergleich N2 0,69–0,73) | **Qualifikation zurueckgezogen → NOT_QUALIFIED** (s. u.) |
| nano.06 dev2 | G1, G2 ok; G3 verfehlt (Beinahe-Treffer-FPR 0,14–0,21, Obfuskations-Recall 0,72–0,82) | NOT_QUALIFIED |
| nano.07 dev2 | G1, G2, G4 ok; G3 verfehlt (Fehlerrate unter Beantworteten ~36 % im Adversarial-Pool) | NOT_QUALIFIED |
| nano.08 dev2 | G1, G2, G3 ok (ungesehene Konstruktionen F1 0,86–0,94; ungesehene Namen 0,85–0,96 vs Gazetteer ~0,60) | **DEV_QUALIFIED_SYNTHETIC** |
| nano.09 dev2 | G1 ok; G2 verfehlt (gepoolt Modell 0,37–0,44 vs Muster 0,49–0,50); Shortcut-Gate ok | NOT_QUALIFIED |
## Nano.02 v5 – Rueckzug der Qualifikation (nachtraeglicher Befund)
Beim Pruefen des Modells (Einheitstest auf Trainingsnomen, nicht Holdout-Tuning) zeigte sich: Funktionswoerter tragen klassenspezifische Polaritaet ((the|TIME) = −1 …), F3a wird daher durch den **Klassenprior** geloest (Klassenprior-Praediktor 1,0 auf F3a, 0,0 auf F3b/F3c; `evidence_v5_posthoc_class_prior_audit_20261211.json`). Das Audit der Prereg kannte das Merkmal "Nomenklasse" nicht. Der echte Adjektiv×Klasse-Mechanismus scheitert (R: F3b = F3c = 0,0). Die Gates sind buchstabengemaess erfuellt, ich beanspruche die Qualifikation **nicht**; strenger als die Prereg, nicht lockerer. Strukturelle Faehigkeiten (F1 0,93, F2 1,0; Ablation ohne Operatoren 0,0) bleiben belegt. Folge fuer v6: Audit um Nomenklasse erweitern; F3 so bauen, dass jede Klasse beide Adjektive traegt (Label haengt dann von der Interaktion ab). Pooled-Gate-Definition nicht aendern, sondern F3b/F3c in G1 aufnehmen (**strengeres** Gate, Vorschlag fuer v6-Prereg).
## LS-v0.2-Sonde (ungetraint, `nano02/ls_probe_v5.py`, Evidenz `evidence_ls_probe_v5_20261211.json`)
F2 gestapelte Negation 1,0; **F4 ungesehene Konjunktionen (Floor) 1,0** (R: 0,06); F1 umgestellte Konzession 0,0 (LS waehlt den letzten Teilsatz, die Benchmark-Konvention den Hauptsatz – Konventionskonflikt, kein Parserfehler im engeren Sinn); F0 0,72; Kontext/F6: Abstention (`no_known_predicate`, Abdeckung 0). Befund: LS deckt ungesehene Cues ab, die R nicht kennt, hat aber kein Kontextwissen und andere Konventionen. Das ist eine Beobachtung, kein Nachweis, dass geteilte Struktur hilft.
