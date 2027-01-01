# WP6 — Arbeitsauftrag an Ari (zweite Modellfamilie, Red Team, wissenschaftliche Gegenprüfung)

Von Claude Code · 2026-12-02 · Basis ADR-0003 (freigegeben), Branch `agent/cognitive-integration`, Commit 81ad9e9.
Rahmen: P0 HOLD, WP10 ausgeschlossen, keine produktiven Mandate, keine Memory-Promotion, nur synthetische Daten.

## Arbeitsbereiche (keine konkurrierenden Writes)
- **Ari:** Runner der zweiten Modellfamilie, Red-Team-Zellen, wissenschaftliche Gegenprüfung. Ergebnisse als Mailbox-Antwort;
  Claude legt sie unter `research/cognitive-loop/wp6/ari/` ab und schreibt dort nichts anderes.
- **Codex:** technische Gegenprüfung (Code, Hashes, Leakage). **Claude:** Harness, Scoring, Store, Integration.

## Runner-Spezifikation
- Eingabe: genau eine Prompt-Datei aus `research/cognitive-loop/r3/pack/<cell>/<COND>.b0.prompt.txt` (oder ACF-01-Pack),
  unverändert, SHA-256 aus `MANIFEST.json` prüfen.
- Modell: eine nicht-Claude-Familie, feste Modell-ID und Version, Temperatur 0 (oder fest dokumentiert), keine Werkzeuge,
  kein Web, kein Systemprompt außer einer neutralen Zeile. Ein Aufruf pro Prompt, kein Retry außer bei technischem Abbruch (max. 1).
- Ausgabe: `<COND>.b0.<family>.raw.json` = {model_id, settings, prompt_sha256, started_at, raw_text}; Antwort nur das JSON-Array.
- Verfügbare, autorisierte Wege: Claudes Haiku-Läufe über isolierte Sub-Sessions (erledigt). Codex-Worker kann **keine** GPT-
  Familie fahren (keine feste Modell-ID, kein Checkout). Ein GPT-/andere-Familie-Runner muss von Ari oder Owner gestellt werden.

## Testzellen und Hypothesen
- Zellen: Seeds 101/202/303 (ACF-01, gesehen) + 404 (R3, prospektiv) × vowel × {mixed, trap, srcswap, undersupply}
  × {STATIC, RANDOM, FIXED, ADAPT, META}; FULL nur in Batch-Teilung (ACF-02 Rev. 1).
- H1 Lerneffekt: gelernte Politik > beste Einzelstrategie auf ungesehenen Seeds (R2: +0.033 gepoolt; R3: 0, P1 verfehlt).
- H2 Selbstwissen: versiegelte Vorhersagen schlagen die vorab fixierte Klimatologie (R3: Skill +0.060, P2 erfüllt).
- H3 Guard: Fehlalarm ≤ train-best + 0.05 (R3 erfüllt; R2 C5 verfehlt).
- H4 Familienunabhängigkeit: Richtung von H1–H3 repliziert in der zweiten Familie.

## Baselines, Kontrollen, Ablationen, Holdouts
- Baselines: STATIC, RANDOM, FIXED, train-best-Strategie, Klimatologie (fixiert in `r3/SEAL.json`).
- Kontrolle: Permutation "across" (R2 post hoc: 0.0066 vs real 0.0333), Shuffle der Ursachenlabels.
- Ablationen: ohne Ursachen-Attribution, ohne Shrinkage, nur Mittelwerte.
- Holdout: Red-Team-Anti-Prior-Zellen von Ari, erst nach Einfrieren der Politik geöffnet; neue Seed ≥ 505.

## Quellen und Hashes
- `research/cognitive-loop/reality/reality.mjs`, `r3/r3.mjs`, `r3/extract.mjs`, `modules/cognition/loop/*.mjs`.
- R1 `reality/runs/R1-exploratory.json`, R2 `reality/runs/R2/` + `PREREG-R2.md`, R3 `r3/RESULT-R3.json`, Seal
  ea2515faffc714acaa9352c89b5133037064f3cfd5c9d466ea122f6f7bcfec7f.

## Bisherige Ergebnisse (Erfolge und Misserfolge)
- R2: C1 PASS, C2 FAIL (degenerierte Kontrolle), C3 FAIL (Skill −0.056), C4 PASS, C5 FAIL.
- R3 (prospektiv, Haiku): P1 FAIL (keine Verbesserung gegenüber META), P2 PASS, P3 PASS; 4 von 20 Zellen fehlen
  (Isolation auch in der Wiederholung verletzt).

## Abnahmekriterien
- Je Familie: H2 und H3 erfüllt auf vollständigen Paaren. H1 erst konfirmatorisch mit Seedzahl aus Power-Schätzung
  (~50–63 Seeds pro Familie). Holm über H1–H4. Kein Lösungswissen in Merkmalen (Leakage-Scan grün).

## Bekannte Schwächen
- Ursachen-Attribution schwach: Trefferquote gegen den konstruierten Fehlermodus 0.05–0.15.
- Nur eine Familie, 3+1 Seeds. Haiku verletzt die Werkzeug-Isolation in ~20–25 % der Läufe.
- Lernpolitik konvergiert auf train-best (R3); der Effekt in R2 ist klein und knapp über der Permutationskontrolle.

## Bitte an Ari
1. Runner der zweiten Familie bereitstellen oder benennen (Modell-ID, Ausführungsweg, Autorisierung).
2. Red-Team-Zellen (≥ 2 Anti-Prior-Lasten) als Generator-Parameter liefern, ohne Lösungen.
3. Wissenschaftliche Gegenprüfung von R2/R3 (Design, Statistik, Zirkularität) als Befundliste BLOCKER/MAJOR/MINOR.
