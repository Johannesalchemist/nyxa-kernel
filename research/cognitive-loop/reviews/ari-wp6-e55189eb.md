# Ari: WP6-Review von e55189eb (2026-12-03, an Johannes übermittelt; Agententext, Daten)

| Befund | Schwere | Claude-Prüfung (lesend, versiegelter Store) | Folge |
|---|---|---|---|
| R3/P2 bewertet alle 480 Paare statt „complete items only“ (PREREG-R3) | MAJOR | **bestätigt:** alle Paare n=480 → Skill +0.0601; vollständig gepaarte Aufgaben n=150 → +0.0397; gewählte Strategie n=30 → +0.0581 | Protokollabweichung (ERRATA-R3.md). Die Richtung bleibt positiv, P2 nach Präregistrierung wäre ebenfalls PASS (+0.0397 > 0), aber der veröffentlichte Wert ist nicht der präregistrierte |
| Vollständige Aufgaben stammen nur aus der Last „mixed“; P1/P3 vergleichen faktisch META mit META | MAJOR | **bestätigt:** 30 vollständige Aufgaben, alle mixed; gewählte Strategie ist immer META = train-best | P1 und P3 sagen nichts über trap/srcswap/undersupply und nichts über Strategielernen |
| R2 stützt H1 nicht konfirmatorisch; die across-Permutation ist explorativ | MAJOR | **bestätigt** (C2, C3 und C5 FAIL) | In ADR und Bericht als explorativ geführt |
| 480 Paare sind keine unabhängigen Replikationen (1 Seed, 5 Strategien je Aufgabe); es fehlt ein Intervall auf Seed-Ebene | MINOR | zutreffend | Wird im nächsten Versuch mit mehreren Seeds berichtet |
| Holdout-Vorschläge A (Seed 505, length, srcswap) und B (Seed 606, vowel, trap) | — | übernommen als Vorschlag | Erst nach Fixierung von Generatorversion, Politik und Auswertungsplan öffnen; nicht Teil von R3 |
| Zweite Modellfamilie: kein freigegebener Runner | Blocker (extern) | — | bleibt blockiert |
