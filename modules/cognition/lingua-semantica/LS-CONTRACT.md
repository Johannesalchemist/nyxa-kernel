# Lingua Semantica (LS) v0.1 — Inventur, Vertrag, Pilot (Dev/Sandbox, 2026-12-10)

## Inventur (vor dem Bau)
- **Kein LS-Code, kein LS-Vertrag, keine Version, keine Tests im Repo** (Suche: `lingua`, `semantica`). LightNet ist nach ADR-0004 / `research/architecture-consolidation/INSPECT-2026-12-06.md` nur `conceptual`; `rrlp.mjs` fuehrt L6 `lightnet_transfer` als `conceptual` (braucht Gamma, Johannes und unabhaengige Evaluation).
- Vorhandener relationaler Kern: `modules/cognition/strategy-library/psl.mjs` (7 typisierte Relationen mit Evidenz je Kante, Hypothese vor `supported`), `epistemic-evolution/relationalIntelligence.mjs`.
- **Fehlende Definitionen (explizit offen):** (1) Semantik von `negation_scope` jenseits `predicate` (clause/quantifier sind im Vertrag benannt, im Parser NICHT implementiert und ungetestet); (2) Zeit-/Kontext-Operatoren sind Felder ohne Semantikpruefung; (3) Abbildung LS-Entitaet -> Gedaechtnis-/Relationsknoten; (4) Wahrheit der Label-Konvention (`not bad` = neu) ist Konstruktion, kein Linguistikbefund; (5) LightNet-Austausch: nur Entwurf unten, nichts gebaut; (6) Nano05 Language ueber echte Sprachprofile nicht pilotiert (nur Abstention bei unbekannter Sprache).

## Vertrag `nyxa-ls-op-v0.1` (`ls_contract.py`)
Operatoren: entity, predicate, relation, negation (Tiefe 0-3 + Scope Pflicht), quantification, time, context, uncertainty (0..1), provenance (source Pflicht). Relationstypen == `psl.mjs` RELATIONS (Test liest die .mjs). **Invariante:** Negation ist ein Operator ueber der Proposition mit `polarity_lexical` unveraendert; ein Feld `sentiment` im Dokument ist verboten (`sentiment_is_a_view_not_a_field`) — Sentiment ist die ersetzbare Sicht `ls_parser.sentiment_view`.
Tests `test_ls.py`: 9 gruen; Mutationen (Sentiment-Feld-Verbot entfernt; "ungerade Negation => immer neg" statt Konvention) machen sie rot. Ein erster Neutral-Flip-Mutant war aequivalent (kein Test faellt) und zaehlt nicht.

## Pilot `ls_pilot.py` (CPU, Stdlib, 17 MB, wenige Sekunden)
Arme: A lexikalische Baseline, A2 negationsbewusste Regel, B Logreg + Datenaugmentation (Seeds 1-3), C LS-Parser (echt, regelbasiert, mit Abstention), D Oracle (nur obere Schranke). Versiegelter Satz n=393 (sha256 858ce1485546...; Kategorien: new_negator 114, new_template_plain 105, double_negation 87, neg_on_neutral 65, litotes_prefix 14, unknown_language 8). Rohdaten: `evidence_ls_pilot_20261210.json`.

| Arm | Coverage | Macro-F1 (beantwortet) | strikte Acc (Abstention = falsch) | double_neg | new_negator | litotes |
|---|---|---|---|---|---|---|
| A lexikalisch | 1,00 | 0,630 | 0,641 | 0,71 | 0,37 | 0,00 |
| A2 rule_neg | 1,00 | 0,427 | 0,484 | 0,00 | 0,37 | 0,00 |
| B Logreg+Aug (S1/2/3) | 1,00 | 0,454/0,465/0,456 | 0,49-0,50 | 0,03-0,06 | 0,35-0,39 | 0,29 |
| C LS-Parser | 0,98 | 1,000 | 0,980 | 1,00 | 1,00 | 1,00 |
| D Oracle | 1,00 | 1,000 | 1,000 | – | – | – |

## Was das NICHT beweist (wichtig)
- **Der Satz ist fuer C nicht versiegelt:** Ich habe Parser und Testsatz selbst geschrieben; die "neuen" Negationswoerter (hardly/barely/kaum/keineswegs/never/nie) stehen in der Parser-Liste, und Label-Konvention und Lexikon sind gemeinsam. C=1,0 zeigt nur, dass eine explizite Operatordarstellung mit Scope/Tiefe die konstruierten Faelle konsistent loest, die Lexikon- und Lernarme verfehlen — **nicht** Generalisierung. Fuer die Aussage braucht es einen von Codex (oder einem anderen Agenten) unabhaengig erzeugten, versiegelten Satz mit fuer den Parser-Autor unbekannten Negationswoertern, Scopes (clause/quantifier) und Sprachen.
- Kein Transfer auf einen weiteren Slot gemessen (offen). Kein Produktiv-GO, keine Realweltleistung, Labels sind Konstruktion.
- Beobachtung: A2 (`rule_neg`, bisher "Referenz") faellt hier auf 0,43, weil Doppelnegation/neue Negatoren fehlen — der Benchmark von Nano.02 v2 misst nur das bekannte Muster.

## LS-Teacher-Agent und LightNet (nur Vertragsentwurf, nichts gebaut)
- **Teacher:** erzeugt ausschliesslich pruefbare Lehrbeispiele (Text + Gold-LS-Dokument), Gegenbeispiele (minimale Paare) und Lernvorschlaege als `candidate` in den governten Kandidatenspeicher; keine Autoritaet, keine automatische Promotion, getrennte Modelllernzustaende je Lerner (kein gemeinsamer Zustand). Jedes Beispiel wird vor Verwendung von `ls_contract.validate` und einem unabhaengigen Pruefer geprueft.
- **LightNet (isolierter Austauschpilot):** Austauschobjekt = versioniertes LS-Dokument + Herkunft + Einwilligungsvermerk + Hash; Empfaenger validiert lokal, uebernimmt nie automatisch, erzwingt keinen Konsens, keine Autoritaetsuebertragung, keine privaten Rohdaten. Nach ADR-0004/RRLP L6 braucht ein echter Austausch Gamma, Johannes und unabhaengige Evaluation; hier nur Format + lokale Validierung.
