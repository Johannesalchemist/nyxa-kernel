# GermEval2017 Dokument-Sentiment mit/ohne LS — Ergebnis: kein LS-Mehrwert nachgewiesen

Echte, öffentliche Daten (CC BY, Manifest `SOURCE-MANIFEST-GERMEVAL2017.json`, Rohdaten nicht im Git). CPU, Stdlib, 137 s, 369 MB RSS, keine Kosten, kein Server B. Aufgabe: 3-Klassen-Sentiment, Train 19 432 (Originalsplit), Dev nur für Epochen/L2 je Arm, Test synchron und diachron (Verteilungsverschiebung). Macro-F1 über alle Fälle, 3 Seeds, gepaartes Bootstrap-95 %-CI (1000 Resamples).

| Set | A Mehrheit | B flach (Uni+Bigramm) | C = B + LS-Features | Δ C−B (Seeds 1/2/3) |
|---|---|---|---|---|
| synchron | 0.264 | 0.527 / 0.543 / 0.520 | 0.534 / 0.535 / 0.517 | +0.007 / −0.009 / −0.003 (alle CI schließen 0 ein) |
| diachron | 0.268 | 0.538 / 0.541 / 0.463 | 0.542 / 0.526 / 0.495 | +0.004 / −0.015 / +0.032 (nur Seed 3: CI [0.009, 0.058]) |

- C fügt nur LS-Features hinzu (Negator aus `ls_parser.NEGATORS['de']` plus Negationsscope-Token über 3 Folgetokens). Alles andere identisch.
- **Der LS-Parser selbst deckt echte Tweets kaum ab: Coverage 1,4 % (synchron) bzw. 1,8 % (diachron), erste 500 Sätze.** Das Lexikon ist ein synthetisches Pilotlexikon und trägt nicht auf reale Sprache. Für diesen Vergleich wurde der Parser deshalb nicht als Klassifikator, sondern nur über die Negationsliste genutzt.
- Zielschwelle laut Abnahmekriterien (+5 Pp. gegenüber stärkster Baseline): **nicht erreicht**. Mittlere Δ ≈ −0.003 (synchron) und +0.007 (diachron), Vorzeichen seedabhängig; der einzelne positive CI bei Seed 3 diachron ist mit B-Streuung (0.463–0.541) erklärbar und kein Beleg.
- Nicht umgesetzt: starke Regel-/Lexikon-Baseline separat (z. B. SentiWS), Lernkurven bei mehreren Datenbudgets, Codex-versiegelter Holdout, Aspekt-/Negationsscope-Annotation (SFU). Die Aussage "LS hilft" ist auf realen Daten NICHT belegt; die synthetischen Vorteile übertragen sich nicht.
- Codex soll Messwerte reproduzieren und auf Leck/Shortcut prüfen (Pfad der Rohdaten über `GE_DIR`).

Reproduktion: Dateien laut Manifest nach `GE_DIR` laden, dann `python3 ge_sentiment.py > evidence_ge_sentiment_20261211.json`.
