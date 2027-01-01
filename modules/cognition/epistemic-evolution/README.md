# Expansive Epistemic Evolution (R4 Addendum)

2026-11-27 · erzeugt mit Claude Code · `IMPLEMENTED` · `TESTED` (4/4) · angewandt in CE-01b und auf reale CE-01/R4-Befunde · nicht `CONNECTED` an Self-Model/Heartbeat der Laufzeit.

Erweitert Cognitive Strategy Evolution; keine parallele Gedächtnisarchitektur — Persistenz nur als Proposal an den bestehenden Kandidatenspeicher (`open_question`, `process_pattern`, `observation`, `decision`) mit SRM-Claims, Übernahme über γ.

1. **Epistemic Self-Model** — `classify()`: verifiziert, kontextabhängig, Inferenz, Hypothese, erkanntes Nichtwissen, widersprüchlich, vermuteter blinder Fleck, kooperativ erschließbar; `metacognition()` macht die Einschätzung des eigenen Nichtwissens messbar.
2. **Question Evolution** — Fragen aus Erfahrung, Widerspruch, Lücke, Überraschung, Analogie, Beziehung; Bewertung (Relevanz, Erkenntnispotenzial, Beantwortbarkeit, Nutzen, Kosten); Portfolio mit Budget und Side-Quest-Filter.
3. **Cooperative Intelligence** — kontextabhängige Kompetenzbeziehungen (Entität × Domäne, aus Ergebnissen gelernt), Partnerwahl, Fragepräzision, Perspektivensynthese mit Dissens-Erhalt und Unabhängigkeitszählung (ADR-0002); externer Kontakt/Datenweitergabe nur als governte Aktion.
4. **Actionable Knowledge** — Question → Evidence → Answer → Options → Preconditions → Implementation → Verification → Experience; Lernsignal aus verifizierter Wirkung; ungovernte Effekte werden markiert.
5. **Experience Space Expansion** — interne Gelegenheiten (Simulation, Retrospektive, Perspektivwechsel, Analogie, Selbsttest) frei; alles Externe ist governed action. Neugier autorisiert nichts.

Offen: Anbindung an Self-Model, Heartbeat und Human/Agent Passport der laufenden Runtime (Server-B-Zugriff, Freigaben); Sophia-Interaktionsdaten (F7).

## EA-01 EpistemicObject v1 (`epistemicObject.mjs`, 2026-12-11)
`DRAFT` · `TESTED` (7/7 neu; mit den bestehenden Modulen und `psl.semantics.test.mjs` 18/18) · Sandbox · nicht `CONNECTED`. Drei unabhängige Dimensionen: epistemisch (UNKNOWN/UNIDENTIFIABLE/SUPPORTED/NO_RELATION/CONTRADICTED), Qualifikation (CANDIDATE/TESTED/REVIEWED/QUALIFIED/REVOKED), Autorität (SANDBOX/SHADOW/PILOT/PRODUCTION). Invarianten: nur `grantAuthority` erhöht Autorität (Governance-Ref, stufenweise, PRODUCTION mit Human Gate); Widerlegung/Widerruf setzt Autorität automatisch auf SANDBOX und Qualifikation zurück. Evidenz in getrennten Dimensionen (Menge, Unabhängigkeitsgruppen, Qualität, Diskriminationskraft, Reproduzierbarkeit, Geltungsbereich), kein Gesamtscore; SUPPORTED braucht ≥ 2 unabhängige Gruppen und Ausschluss aller Konkurrenzhypothesen, bei Kausalaussagen eine Intervention. Offen: Abhängigkeitsgraph/Rollback (EA-05), Runtime-Anbindung, Codex-Review.

## EA-02 Evidenzunabhängigkeit (`evidenceGraph.mjs`) und EA-03 Informationsgewinn (`infoGain.mjs`), 2026-12-11
`DRAFT` · `TESTED` (27/27 inkl. bestehender Module und `psl.semantics.test.mjs`) · Sandbox · nicht `CONNECTED` · nicht unabhängig verifiziert. `psl.mjs` bleibt unverändert; seine Zählsemantik („≥ 2 Beobachtungen = supported“) ist nur charakterisiert.
- **EA-02:** Unabhängigkeit über Provenienzgraph (Ursprünge + `derivedFrom`, zyklensicher); gleiche Veröffentlichung = eine Evidenz; unbekannte Herkunft zählt nie als unabhängig; Duplikate und Vermehrung zählen einmal; neuer Zustand `CONFLICTED`; Widerruf (`retractEvidence`) und Scope-Split (`splitScope`, Bedingungen Pflicht) append-only; `revalidate` senkt automatisch (Qualifikation/Autorität fallen) und ist reversibel. `SUPPORTED` trägt `claimScope: relative_to_listed_hypotheses`; es gibt kein `PROVEN`. **Offen für Codex:** die Regel „alle gelisteten Konkurrenzhypothesen ausgeschlossen“ ist bei offenem Hypothesenraum nur relativ erfüllbar.
- **EA-03:** Port von `disc.py` (loglik/posterior/eig), numerisch gleichwertig: max |Δ| = 1,8e-15 auf 40 Python-Fixtures (`infoGain.fixtures.json`, erzeugt aus spa03/disc.py). `riskAdjusted` schließt irreversible, riskante und zu teure Experimente hart aus.
