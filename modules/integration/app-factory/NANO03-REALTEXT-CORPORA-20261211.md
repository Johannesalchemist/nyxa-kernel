# Nano.03 – Kandidaten fuer unabhaengige Realtext-Benchmarks (Recherche 2026-12-11)

**Status: Recherche, nichts heruntergeladen, keine Lizenz abschliessend geprueft.** Quelle: zwei Websuchen (Treffer unten; Aussagen daraus sind Suchergebnis-Angaben, keine Rechtsauskunft). Vor jeder Nutzung: Lizenztext im Original lesen, Provenienz-/Passport-Eintrag anlegen (`data-passports/`), Johannes-Entscheidung zu Datenabruf (Netzzugriff).
| Kandidat | Sprache | Referenzen | Lizenz (laut Suchtreffern) | Eignung / Risiko |
|---|---|---|---|---|
| MLSUM (de, Sueddeutsche Zeitung) | de | Redaktions-Teaser/Highlights, maschinell gescraped | HF-Karten: nur nicht-kommerzielle Forschung, Urheberrecht bei Rechteinhabern; TF-Katalog: "no known license" (widerspruechlich) | Gross, gut verfuegbar; **Referenzqualitaet fraglich** (Studie: >50 % des Trainingssets fuer abstraktive Zusammenfassung ungeeignet), Lizenz klaeren; Lead-Bias bei Nachrichten hoch |
| 20 Minuten (SwissText 2023) | de (Schweiz) | professionell geschriebene Zusammenfassungen | nicht aus Treffer ersichtlich | Qualitaetsmaessig vielversprechend; Lizenz/Zugang zu pruefen |
| CourtPressGER (2025) | de | menschlich verfasste Pressemitteilungen zu Urteilen | CC BY 4.0 (fuer Paper genannt; Datensatzlizenz unbestaetigt) | Domaene Recht; Lead-Bias vermutlich niedriger; gut als "Lead-schwach"-Stratum |
| LR-Sum (VOA) | 40 Sprachen, ob de enthalten unklar | menschlich geschrieben | CC BY 4.0 (laut Treffer) | Pruefen, ob Deutsch vorhanden; Newswire (Lead-Bias) |
| DBS (AIPHES) | de | koharente Extrakte (Multi-Dokument) | CC BY-SA 4.0 (Quelldokumente nicht redistribuiert) | Klein; Share-Alike-Folgen klaeren |
| GeWiki (LREC 2020) | de | Wikipedia-Einleitungen | Korpuslizenz unbestaetigt (Paper CC BY-NC) | Wikipedia-Einleitung als Referenz ist Lead-lastig |
| WikinewsSum | de u. a. | Wikinews | unbekannt | pruefen |
| CNN/DailyMail, XSum | en | Highlights / Einleitungssatz | in den Treffern nicht belegt | Standard-Benchmarks, aber Lead-Bias hoch (XSum abstraktiv); Lizenz/ToS pruefen |
**Empfehlung (Hypothese, nicht entschieden):** Primaerer Holdout aus einem Korpus mit klarer, freier Lizenz und menschlichen Referenzen (CourtPressGER/LR-Sum nach Lizenzcheck), Lead-schwaches Stratum gesondert; MLSUM nur nach Lizenzklaerung und mit Qualitaetsfilter; Orakel-Extraktion (greedy ROUGE) als Gold, dokumentiert als extraktive Naeherung. Vorgehen und Gate: PREREG-NANO-NEXT Abschnitt D. Alternative ohne Fremdlizenz: von Codex/Ari von Hand geschriebene Dokumente mit Referenz-Zusammenfassungen.
**Offen (Johannes):** Freigabe zum Herunterladen (Netzzugriff/Proxy), Lizenzentscheidung, Wahl des Konstrukteurs.
Sources: HF GEM/mlsum README (huggingface.co/datasets/GEM/mlsum), TF-Katalog mlsum, MLSUM-Paper (arxiv 2004.14900), CourtPressGER (arxiv 2512.09434), LR-Sum (arxiv 2212.09674), DBS (github.com/AIPHES/DBS), 20 Minuten (aclanthology 2023.swisstext-1.1), GeWiki (aclanthology 2020.lrec-1.821).
