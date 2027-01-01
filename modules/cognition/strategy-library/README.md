# PSL-01 Adaptive Prompt & Strategy Library v0.1

2026-12-08 · Claude Code · `IMPLEMENTED` (Schema, Graph, Harness) · `TESTED` (5/5 PSL + 15/15 strategy-evolution unverändert) · Sandbox · nicht `CONNECTED`.

Auftrag: Johannes, PSL-01 (Ari × Claude × Codex). Governance: Inspect → Implement → Verify → Red Team → Commit → Observe. Keine produktive Promotion.

## Wiederverwendung statt Parallelarchitektur
`psl.mjs` erweitert `../strategy-evolution/strategyEvolution.mjs` und nutzt daraus Kandidatenschema, Digest, Statusmaschine, `regretProfile`, `promotionDecision` und Invarianten. Adoption läuft weiter nur über den bestehenden Proposal-Pfad (γ + Human Gate). Neu sind nur:

| Bibliotheksbedarf | Umsetzung |
|---|---|
| Original / Varianten getrennt | `prompts[]`: v1 = Original, unveränderlich; jede Variante mit `parent`, `change`, falsifizierbarer `hypothesis {claim, metric, prediction}`, `lengthDelta` |
| Relationaler Graph | `relate()` mit 7 typisierten Relationen und Evidenz je Kante; entdeckte Relationen sind `hypothesis`, erst ab 2 Beobachtungen `supported` |
| Kontraindikationen | `{when, because, source}`; Fehlanwendungen erzeugen nur **Kandidaten** (`misapplicationCandidates`), nie automatisch |
| Evidence History | append-only, hash-verkettet, kein Selbst-Evaluator (`verifyEvidence`) |
| Bewusst keine Strategie | `selectOrAbstain`: none_applicable / contraindicated / conflicting_strategies / overload |
| Stresstests | `stress()`: context_switch, conflicting_strategies, context_contamination, overload, identisch für alle Arme |
| Harness | `runExperiment`: identische Aufgaben, gesetzte Reihenfolge, Budget je Arm (Prompt + Output), unabhängiger Evaluator, **Pflicht-Längenkontrolle** (beantwortet „besser oder nur länger?“), Rohdaten getrennt von Scores |
| Evidence Passport | `evidencePassport`: Claim-Level `SIMULATION`, Grenzen, Hash |

## Offen und nicht rekonstruiert
- **Zwölf Strategiekategorien und Arme A–F:** laut Auftrag von Ari definiert, liegen mir nicht vor. Der Harness ist armagnostisch; Definitionen sind bei Ari angefragt. Erst danach entstehen die zwölf Referenzprompts.
- **Modelltransfer (Claude/GPT/lokal):** braucht Modell-Runner. Claude über den Claude Worker (Installation wartet auf Freigabe), GPT über Ari, lokale Modelle nur CPU, Runpod bleibt aus.
- **Statistik:** CRG-01-v2.2-Korrekturen (Cluster-CIs, Multiplizität) werden hier wiederverwendet, sobald fertig.
- **Codex-Review:** braucht frischen Codex-Snapshot (Passkey).

## Architekturvorschlag Thinking 2.0
Die Library ist eine **Wissensschicht**, keine Steuerungsschicht. Die Pipeline ist: Thinking-Funktion wählt den Modus (`ModeSelector`), dann prüft `selectOrAbstain`, ob eine Strategie aktiviert werden darf, dann folgt die Ausführung, dann der unabhängige Evaluator, dann `appendEvidence`, dann Kandidaten für Kontraindikationen und Relationen in den governten Kandidatenspeicher, dann Human Gate. Gemeinsame Befunde laufen über Shared Records (`finding`, `experiment`, `counter_evidence`). Individuelle Deutungen bleiben im Kanalspeicher.
