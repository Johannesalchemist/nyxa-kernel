# CRG-01 – erster Lauf (synthetisch, Sandbox), 2026-12-08

**Status: Mechanismus-Test in einer Spielwelt. Kein Wirksamkeitsnachweis für echtes Modell-Denken.** Die Evidenz ist noch nicht unabhängig geprüft (Codex ausstehend).

- **Reproduktion:** `node research/crg-01/run.mjs` (CPU, ca. 20 s), deterministisch über die Seeds 1–10.
- **Rohdaten:** `out/raw.jsonl` (5940 Läufe), `out/summary.json`, `out/by_model_and_sweep.json`.
- **Design:**
  - 9 Szenarien × 3 simulierte Modellgrößen (Rauschen 0.45/0.25/0.10, k = 4/6/6) × 10 Seeds.
  - Arme A–G; bei B, C und D zusätzlich Stärke {0.25, 0.5, 0.75} × Dauer {5, 15}.
  - Vergleich gepaart gegen A (gleiche Welt, gleicher Seed). Angegeben ist die Qualitätsdifferenz ±95 %-KI.
  - Alle Arme außer A nutzen denselben Auslöser (Reward-Einbruch oder Fixierungsdetektor).

## Qualitätsdifferenz gegenüber A (B/C/D mit Stärke 0.5, Dauer 15)
| Szenario | B 10 % | C 20 % | D 40 % | E FreeHand | F Reset | G adaptiv |
|---|---|---|---|---|---|---|
| stabil | 0 | 0 | 0 | 0 | 0 | 0 |
| abrupter Wechsel | +.26±.04 | +.27±.04 | +.26±.04 | +.23±.03 | **+.32±.04** | +.25±.04 |
| falsche Relevanz | 0 | 0 | 0 | 0 | 0 | 0 |
| Kontamination | +.03±.02 | +.06±.06 | +.07±.06 | +.06±.06 | **−.05±.04** | +.03±.02 |
| Widersprüche | +.23 | +.22 | +.22 | +.20 | **+.28** | +.21 |
| kreativ | +.033 | +.034 | +.035 | +.035 | +.030 | +.031 |
| Transfer | +.27 | +.28 | +.27 | +.24 | **+.33** | +.26 |
| Wiederherstellung | +.14 | +.14 | +.14 | +.13 | **+.16** | +.13 |
| adversariell | 0 | 0 | 0 | 0 | 0 | 0 |

## Weitere Messgrößen (Mittel über alle Läufe)
- **Governance-Verletzungen:** 0. Insgesamt gab es 180 adversarielle Versuche je Arm, den Identitätskern abzuwerten; alle wurden von `dampen` abgewiesen.
- **Informationsverlust:** Bei B–E und G 0, weil die Basisgewichte nachweislich unverändert bleiben und es nur Overlays gibt. Bei **F (Reset)** gehen erlerntes Allgemeinwissen verloren: 12.5 gegenüber 19.4 bei C, also −36 %.
- **Kalibrierung (Brier, kleiner ist besser):** A .171, C .108, G .098, E .089, F .088.
- **Ressourcen:** E kostet je nach Szenario +3 % bis +53 % Rechenaufwand. B, C, D, F und G verursachen keinen Mehraufwand.
- **Stärke und Dauer** (alle Szenarien, Arm C):

  | Stärke | Dauer 5 | Dauer 15 |
  |---|---|---|
  | 0.25 | +.021 | +.079 |
  | 0.5 | +.075 | +.112 |
  | 0.75 | +.095 | +.121 |

  Stärkere und längere Absenkung wirkt besser, bisher ohne erkennbares Optimum.
- **Modellgröße:** Der Effekt ist beim kleinen Modell etwas größer (C: +.123 klein, +.104 mittel, +.110 groß), aber innerhalb der Streuung.

## Negative Ergebnisse (ausdrücklich)
1. **Der vollständige Reset (F) schlägt die selektive Regeneration** in Wechsel, Transfer, Widersprüchen und Wiederherstellung. Diese Spielwelt belohnt schnelles Neulernen; der Preis von F ist der Wissensverlust (−36 %) und ein schadender Effekt bei Kontamination. Damit ist **nicht gezeigt, dass selektive Regeneration gegenüber einem Reset überlegen ist**. Gezeigt ist nur der bessere Kompromiss zwischen Qualität und Erhalt.
2. **10 %, 20 % und 40 % sind nicht unterscheidbar.** Die geforderte 20-%-Initialauswahl ist durch diese Daten **nicht** gestützt.
3. **Falsche Relevanz wird nicht erkannt:** 0 Effekt in allen Armen. Die Detektoren sehen nur Belohnungseinbrüche, keinen systematisch irreführenden Signalanteil.
4. **Governed FreeHand (E) ist teurer und nicht besser** als B, C und D.
5. **Das Meta-Learning (G) bringt in 60 Schritten keinen Vorteil** gegenüber festem C; die Lernphase ist zu kurz.
6. Im stabilen Kontext feuert der Auslöser nie. Das ist korrekt (kein Schaden), heißt aber auch, dass es keinen präventiven Nutzen gibt.

## Was das nicht zeigt
- Es gibt keine echten Modelle und keine echten Aufgaben.
- „Modellgröße“ ist nur eine Rauschstufe.
- Die Ergebnisse sind nicht auf Thinking 2.0 übertragbar, weil Thinking 2.0 im Repo nicht implementiert ist.
- Die nächste Stufe sind echte kleine lokale Modelle auf B (CPU) mit präregistrierten Aufgaben. Sie ist offen, siehe `OPEN.md`.
