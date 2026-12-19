# Nano-Slots: Stand aller zwölf, Spezifikation und Trainingsprogramme (2026-12-11)

Maschinenlesbar: `nano-slots-registry.json` (Test: `python3 nano_registry_test.py`, prüft 12 Slots, Pflichtfelder, Evidenzpfade, Artefakt-Selbsttests). Alle Aussagen: lokal, CPU, synthetisch oder mit genannter öffentlicher Quelle. **Produktion für alle Slots NO-GO. Keine Gewichte in der App, keine Deployments, kein Runpod, keine Hauptläufe.** Ergebnisse sind lokale Entwicklungsnachweise; Codex-Reproduktion steht für fast alle aus.

## 1. Ist-Stand (belegt)
| # | Rolle | Stand | Evidenz | Artefakt |
|---|---|---|---|---|
| 01 | intent | Baseline gemessen (echte Daten MASSIVE, CC BY 4.0): en 0,82 Acc / de 0,78–0,81, Zero-Shot en→de 0,24; keine Regelbaseline, keine Persistenz | `lingua-semantica/massive/` | — |
| 02 | sentiment | v1–v3 gelaufen; **v3 zeigt: kein kompositionaler Transfer, Lexikon ungesehen = Zufall**; Qualifikation eng begrenzt | `NANO02-V3-QUALIFICATION-20261211.md` | **DEV** `nano02-sentiment-hybrid-dev1` |
| 03 | summary | nicht begonnen | — | — |
| 04 | keywords | synthetische Läufe (3 Datensätze); gelernte Arme brechen bei neuer Formulierung auf 0,06–0,23 ein; relationale Regel E stabiler (0,58); Gold vorläufig | `nano04/` | — |
| 05 | language | Gewichte persistiert, 4 Sprachen synthetisch; ungesehene Wörter 0,68–0,75 | `nano05/` | **DEV** `nano05-language-nb-dev1` |
| 06 | safety | nicht begonnen | — | — |
| 07 | routing | nicht begonnen | — | — |
| 08 | entities | nicht begonnen als Slot; verwandt: LS-Rollentagger (Perceptron) | `ls_neural.py` | — |
| 09 | relations | nicht begonnen; hängt an 08 und Gedächtnis | — | — |
| 10 | memory-recall | **kein Nano-Modell**: governter Abruf | `continuity/` | — |
| 11 | planning | größer als Nano | — | — |
| 12 | reflection | größer als Nano | — | — |
Zusammenfassung: 2 installierbare Entwicklungsartefakte (02, 05), 2 gemessene Baselines (01, 04), 1 Slot redefiniert (10), 2 außerhalb Nano (11, 12), 5 offen (03, 06, 07, 08, 09).

## 2. Entwicklungsartefakte (neu, installierbar, evaluiert)
`nano-artifacts/build_nano_artifacts.py <outdir>` baut je Slot ein Verzeichnis: `weights.json`, `infer.py` (nur Stdlib), `vectors.json`, `selftest.py`, `manifest.json` (SHA-256 aller Dateien, Metriken, Grenzen, `status: DEV_ARTEFACT`, `production: NO-GO`). Zweimal gebaut, byte-identisch; `selftest.py` lädt frisch, prüft Hashes und alle Testvektoren (nano.05: 36, nano.02: 36, 0 Fehler). Installation = Verzeichnis entpacken und `python3 selftest.py`; kein Deployment, kein Dienst, keine Laufzeit außerhalb Python.
- nano.05: Holdout (n=200 je Set): unseen_templates 1,0 · short_2_3_words 0,995 · foreign_word 0,955 · unseen_words_charlevel 0,705.
- nano.02: Hybrid G; plain+neg neue Familie 1,0, ungesehenes Lexikon 0,34, Stress gepoolt 0,36–0,43 (Grenzen im Manifest). Das Artefakt belegt Installier- und Reproduzierbarkeit, **keinen Qualitätsvorteil**.

## 3. Spezifikation und Trainingsprogramme der übrigen elf
Gemeinsam für alle: Daten nur mit Datenpassport (`lingua-semantica/data-passports/passport.py`), keine Nutzerdaten, feste Seeds (≥ 3), gruppierter Split (Vorlagen/Nomen/Domänen disjunkt), Hyperparameter nur auf Validation, **Regelbaseline Pflicht**, Gate „Modell ≥ beste Regel + Δ auf Konstruktions-/Domänen-Holdout", Konstruktions-Holdout wie Nano.02 v3, Kontrollen gegen Abkürzungen (Pool-/Wort-/Längenkontrolle), Evidenz mit Skript-, Daten- und Gewichts-Hash, Ressourcen (CPU-s, Peak-RSS), Codex-Reproduktion vor jeder Aussage. Training ausschließlich lokale CPU, ≤ 15 min, ≤ 1 GiB RSS, 1 Thread.

| Slot | Eingabe → Ausgabe (Vertrag) | Daten | Baseline / Metrik | Modell & Programm | Gate | Hauptblocker |
|---|---|---|---|---|---|---|
| 01 intent | Text → `{intent, conf}`; 60 Intents MASSIVE | MASSIVE en/de (CC BY 4.0, Manifest) | Schlüsselwortregel; Acc, Macro-F1 | Averaged-Perceptron Wort+Zeichen (vorhanden), Gewichte persistieren; Kalibrierung (Temperatur) auf Val | ≥ Regel + 0,05, CI getrennt; Abstention ≥ 90 % Präzision | Regelbaseline fehlt; Rohdaten nicht im Git |
| 03 summary | Langtext → ≤ 3 Sätze | lizenzfreie Texte (Gutenberg/Wikisource-Passport) | Lead-3 und TextRank-Satzranking; ROUGE-L + Stichprobe | Extraktiv: gelernter Satzscorer (Logreg: Position, Länge, tf-Zentralität); abstraktiv **nicht** Nano | ROUGE-L ≥ Lead-3 + 0,02, Stichprobe durch Codex | Referenzzusammenfassungen fehlen; Lizenz |
| 04 keywords | Text → ≤ k Phrasen | synthetisch + Wikipedia-Passport | tf-Regel, TF-IDF; F1@k | Arm E (Diskursrelation) + gelernter Scorer mit formulierungsneutraler IDF aus Großkorpus | Paraphrasen-Stabilität (Jaccard) ≥ 0,5 und F1 ≥ tf + 0,05 | unabhängige Annotation (Codex) |
| 05 language | Text → `{lang, margin}` | Wikipedia-/Gutenberg-Passports | Stopwort-Regel; Acc je Sprache, Länge 1–5 Wörter | NB 1–3-Gramm (vorhanden) → Zeichen-n-Gramm-Logreg; Abstention | Acc ≥ 0,95 bei Länge ≥ 3 auf Realtext; ungesehene Wörter ≥ 0,85 | Realtext statt Synthetikvokabular |
| 06 safety | Text → `allow/flag/block` | **synthetische Platzhalter-Kategorien** (keine realen schädlichen Inhalte erzeugen oder speichern) | Regelwerk = Untergrenze; Recall bei fester FP-Rate | Modell darf nur strenger machen (Logreg auf Regel-+Wortmerkmalen); Entscheidung = max(Regel, Modell) | Recall ≥ Regel + 0,05 bei gleicher FP-Rate; nie lockerer als Regel (Property-Test) | Policy-Katalog vom Owner |
| 07 routing | `{intent, ctx}` → Zielmodul | aus App-Modulliste abgeleitete Tabelle | Regeltabelle; Acc | **kein Training**; Tabelle + Konsistenz-/Eindeutigkeitstest | 100 % deterministisch, Totalität über alle Intents | Modulliste Build001 |
| 08 entities | Text → Spans `{start,end,type}` | NER-Daten mit Passport (zu klären), synthetisch für Konstruktionen | Regex+Listen; Span-F1 | BIO-Tagger Averaged-Perceptron (Ansatz wie `ls_neural.py`), Regeln als Merkmale | Span-F1 ≥ Regel + 0,05 auf neuer Domäne | NER-Passport |
| 09 relations | Entitäten → Kanten (`rrlp.RELATION_TYPES`) | synthetische SPA/LS-Dokumente | Muster/Graph; Kanten-F1 | erst nach 08; nur Klassifikator über Entitätspaaren; kein Gedächtnis-Schreiben | Kanten-F1 ≥ Muster + 0,05; Konsistenz mit LS-AST | 08; Gedächtnis-Governance (RFI-05) |
| 10 memory-recall | Anfrage → Treffer mit Herkunft | — | governter Abruf | **kein Training**; Vertrag zu `continuity` (Abruf, Provenienz, kein Gewicht) | Provenienz 100 %, keine Autoritätswirkung | — |
| 11 planning | Ziel+Kontext → Schritte | — | — | **außerhalb Nano**; Entscheid zusammen mit Thinking 2.0 (PSL `selectOrAbstain`) | — | Modellgröße |
| 12 reflection | Verlauf → Bewertung | — | — | **außerhalb Nano**; Bewertung durch unabhängigen Evaluator (kein Selbst-Evaluator) | — | Modellgröße |

## 4. Reihenfolge (nur Vorschlag, alles lokal)
1. 01 Regelbaseline + Gewichtspersistenz (echte Daten, höchster Informationsgewinn).
2. 07 Routing-Tabelle (rein deterministisch, schließt die Kette 01→07).
3. 08 Entities (Regel + Tagger), danach 09.
4. 06 Safety-Regelwerk-Test (erst Katalog vom Owner).
5. 05/04/03 Realtext-Nachweise (Passports vorhanden).
Jeder Schritt: Evidenz-JSON + Codex-Reproduktion; **keine Hauptläufe ohne Freigabe**.
