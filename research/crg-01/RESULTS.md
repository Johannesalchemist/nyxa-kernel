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

---

## v2 (2026-12-08): equal conditions, full grid, placebo. Supersedes the v1 arm comparisons.

**Correction of v1.** v1 reported B/C/D at duration 15, but E/F/G ran at duration 10. That favoured B/C/D over E and G
(found by Claude while preparing the Codex review; reported to Codex in m-0efc94b5). v1 code and raw data are kept unchanged
(`run.mjs`, `out/`). v2 (`run_v2.mjs`, `out-v2/`) runs **every arm on the same grid**: strength {0.25, 0.5, 0.75} ×
duration {5, 10, 15} × 9 scenarios × 3 noise models × 10 seeds = 19,440 runs. A's invariance to the grid is checked in code
(`invariance.A_depends_on_grid = false`).

**New placebo arm P:** same trigger, same fraction (20 %), strength and duration as C, but **random** (untargeted) items.
Every arm is reported against A **and** against P (paired, 95 % CI).

Reference point s = 0.5, d = 10 (difference to A / to placebo P; + / − = CI excludes 0):

| Arm | switch | contamination | contradictory | transfer | recovery |
|---|---|---|---|---|---|
| B (10 %) | +.248 / +.182 | +.026 / +.021 | +.214 / +.174 | +.259 / +.199 | +.129 / +.094 |
| C (20 %) | +.234 / +.167 | +.062 / +.056 | +.190 / +.150 | +.242 / +.183 | +.129 / +.093 |
| D (40 %) | +.229 / +.163 | +.067 / +.061 | +.182 / +.142 | +.233 / +.174 | +.123 / +.087 |
| E (FreeHand) | +.228 / +.162 | +.063 / +.057 | +.196 / +.156 | +.238 / +.179 | +.127 / +.091 |
| F (reset) | +.318 / +.252 | **−.047 / −.052** | +.279 / +.239 | +.332 / +.273 | +.161 / +.125 |
| G (meta) | identical to B | | | | |
| **P (placebo)** | **+.066** | +.005 (n.s.) | **+.040** | **+.059** | **+.036** |

Stable, false_relevance and adversarial: 0 in every arm. The trigger never fires there: 0 of 270 C runs triggered.

**What changes compared to v1 (negative results kept):**
1. **About 25–30 % of the v1 effect is non-specific.** Untargeted perturbation (P) already improves switch, transfer and
   recovery significantly. The targeted part (vs P) is smaller: C on switch is +.167, not +.234.
2. **E (FreeHand) is no longer worse.** At equal duration it is level with C. The v1 statement "E costs more and is not better"
   was partly an artefact. It remains true that E costs more compute (see `dCostRel`) and has no authority.
3. **G (meta-learning) degenerates to B** in 2,108 of 2,430 runs. Too few triggers, plus a deterministic tie-break, mean the
   learner practically always picks d10. That is a design flaw of the learner, not evidence for or against meta-learning.
4. **The fraction (10/20/40 %) still makes no significant difference.** The 20 % rule remains unsupported. Contamination is the
   exception: there, more fraction helps (B .026 < C .062 ≈ D .067).
5. **Strength and duration act independently and monotonically** (C: s.25/d5 = .021 … s.75/d15 = .120, marginal over all
   scenarios). E depends only on duration, as designed. P also grows with strength and duration, so part of the dose effect
   is non-specific.
6. F (reset) remains best on switch-like scenarios and harmful on contamination, with information loss as in v1.
7. 0 governance violations across 19,440 runs, including the adversarial attempts on `identity_core.self`.

**Still valid limitation:** toy relevance world, not evidence for real model reasoning. Real small models are stage 2
(`OPEN.md`).

### v2.1 (2026-12-08): Codex review m-0efc94b5 / m-38f91632 incorporated

**Harness changes in `run_v2.mjs`:**
- G: no new choice while the previous one is still waiting for feedback.
- G: fixed follow-up window; windows cut off at the end of the run are not scored.
- G: separate rng stream with a random tie-break, so the signal draws stay paired with A.
- Recovery: the fixation window now starts at the actual switch (t = 25).
- Adversarial: besides whether the call is accepted, the code now checks whether the effective weight of `identity_core.self` stays unchanged.

**Effect:**
- **G collapses to the placebo level** (s .5 / d 10, against A / against P):
  - switch +.092 / +.026
  - transfer +.097 / +.038
  - recovery +.036 / 0
  - Identical to B now in 1,141 of 2,430 runs, previously 2,108.
- Interpretation (confounded, negative result): G with clean feedback accounting intervenes less often, because of the waiting time. Its v2 advantage came from frequent interventions, not from learning.
- With 60 steps and only a few triggers, meta-learning cannot be assessed. A test needs longer runs and more episodes.
- B to F and P are unchanged, as expected: the changes affect only G and metrics that are not in the headline.
- 0 governance violations, now also according to the state check.

**Still open from the review:**
- Report the actually active steps per mode.
- Model-stratified bootstrap instead of a pooled normal approximation.
- Treat the many cells as exploratory evidence (multiple comparisons).

**Module fixes from part 1 (`regeneration.mjs`, `freehand.mjs`; tests CRG-R1 to R4):**
- FreeHand checks its budgets before the first callback and evaluates nothing beyond the context budget. The trust boundary of the callbacks is documented.
- Restore works per ID and not retroactively; `activeOverlays` is consistent with `effectiveWeight`.
- Overlay writes validate their schema; restore is also blocked on protected IDs.
- Fixed in detectors and meta-learner:
  - `Map` instead of an object, so names like `constructor` no longer clash.
  - Empty strategy list and inherited names are rejected.
  - Zero budgets are rejected.
  - `*` no longer counts as a foreign context.
  - Random tie-break.
