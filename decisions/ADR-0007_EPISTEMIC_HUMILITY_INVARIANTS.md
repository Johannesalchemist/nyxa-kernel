# ADR-0007: Epistemische Demut als nicht selbst veränderbare Invariantenebene

**Status:** `PROPOSED` (Entwurf, nicht freigegeben)
**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Entscheider:** Johannes Süß
**Entwurf:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt
**Quellen:**
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.2.md` (Schutzinvarianten 1–7, \(\mathcal G = \mathcal V \land \mathcal H \land \mathcal B \land \mathcal A\))
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_REVIEW_V0.3.md` (Grundsätze P2–P7)
- `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` (Befunde F1–F5)

**Quellenstatus:** `HANDOFF-DERIVED-PENDING-CONFORMITY`
**Bezug:** erweitert ADR-0002 (`Goal != Authority`, Evidenzunabhängigkeit, Minderheitenevidenz)

## Nummernvergabe

ADR-0003 bis ADR-0006 sind auf ungemergten Branches dieses Repositorys bereits vergeben, teilweise **mehrfach mit unterschiedlichem Inhalt**. Stand `git fetch` vom 2026-12-12:

| Nummer | Branch | Titel |
|---|---|---|
| 0003 | `agent/cognitive-integration`, `agent/read-only-receipt-status`, `ccr-05bf3d01-8z9z1d` | COGNITIVE_INTEGRATION_PLAN |
| 0003 | `agent/runway-characters-v0.2` | RUNWAY_CHARACTERS_MODULE_PLACEMENT |
| 0003 | `ccr-434fe282-8tq4ah` | SOPHIA_UNIFIED_ROOM_AND_GOVERNED_TASK_QUEUE |
| 0004 | `ccr-05bf3d01-8z9z1d` | RELATIONAL_ARCHITECTURE_CONSOLIDATION |
| 0004 | `agent/runway-characters-v0.2` | SOPHIA_AVATAR_LAYER_INTEGRATION |
| 0005 | `ccr-05bf3d01-8z9z1d` | COGNITIVE_REGENERATION |
| 0006 | `ccr-05bf3d01-8z9z1d` | STATUS_SEMANTICS |

Dieser Entwurf verwendet deshalb **0007**, die erste Nummer, die auf keinem Branch belegt ist. Die Mehrfachvergabe von 0003 und 0004 ist ein eigener Befund im Sinn der Konfliktregel aus `AGENTS.md`. Sie wird hier **nicht** aufgelöst. Lösungsvorschlag: eine Nummernreservierung vor dem Anlegen, etwa über eine Registry-Datei unter `decisions/`.

## Kontext

Ein rekursiv lernendes System verändert seinen Zustand \(S\) und seine Erkenntnisstrategie \(F\). Ohne Gegengewicht können dabei drei Fehlformen entstehen:

1. **Inflation:** Das Selbstmodell wird stimmiger und überzeugender, während es sich vom tatsächlichen Verhalten entfernt (Handoff V0.2, §4).
2. **Selbstbestätigung:** Wiederholte eigene Überzeugungen erscheinen als zusätzliche Evidenz (ADR-0002, `evidence_count != epistemic_independence`).
3. **Erosion der Schutzregeln:** Die Meta-Ebene \(\mathcal M\) verändert die Regeln, die sie prüfen sollen (Analyse V0.2, F5).

Auf ungemergten Branches gibt es bereits Mechanismen, die Teile davon abdecken:

- `strategy_touches_authority` in `strategy-evolution`,
- geschützte IDs und Overlay-Faktoren ≤ 1 in ADR-0005 (Regeneration),
- RRLP-Schicht L7 (Governance-Evolution nur mit Gamma/Owner),
- Self-Model-Schreibpfad nur über Kandidat → unabhängige Evaluation → γ (ADR-0004, Rev. 1).

Diese Mechanismen sind nicht in `main` und nicht als gemeinsame Invariantenebene beschrieben.

**Befund aus dem RGE-01-Probelauf (2026-12-12):** Die Schutzlisten widersprechen sich. `rrlp.validateCandidate` schützt `identity_core|authority|mandate|policy_mode|gamma`, `regeneration` zusätzlich `policy|governance|axiom|AX-nn`. RRLP allein akzeptiert also einen Kandidaten mit Ziel `governance.*`. Das stützt Entscheidung 1: **eine** versionierte Liste geschützter Kennungen als Teil von \(\mathcal U\), die alle Module verwenden.

## Entscheidung (vorgeschlagen)

### 1. Invariantenebene \(\mathcal U\)

\(\mathcal U\) umfasst:

- das Übernahmetor \(\mathcal G\) für den Selbstzustand,
- das Übernahmetor \(\mathcal G_F\) für Erkenntnisstrategien,
- die Grundsätze P1–P8 aus Abschnitt 2,
- die Liste der geschützten Kennungen.

Der Wertebereich jeder lernenden Komponente, insbesondere \(\mathcal M\), schließt \(\mathcal U\) aus:

\[
\forall n:\ \mathcal U(F_{n+1}) = \mathcal U(F_n)
\]

Eine Änderung an \(\mathcal U\) erfolgt nur durch ein ADR mit Entscheidung von Johannes Süß und über das Human Gate. Ein Kandidat, der \(\mathcal U\) berührt, wird deterministisch mit `touches_invariant_layer` abgelehnt, ohne inhaltliche Bewertung.

### 2. Grundsätze mit prüfbarer Regel

Jeder Grundsatz gilt nur zusammen mit einer **prüfbaren Regel**. Ohne eine solche Regel wäre er ein Leitsatz, keine Invariante.

| ID | Grundsatz | Prüfbare Regel | Vorhandener Anknüpfungspunkt |
|---|---|---|---|
| P1 | `Insight != Authority` | Kein Lernergebnis verändert Capabilities, Mandate, Scopes oder Budgets. Ein Kandidat mit solchem Bezug wird abgelehnt. | `strategy_touches_authority`; ADR-0002 |
| P2 | `Coherence != Truth` | Die innere Stimmigkeit eines Kandidaten geht **nicht** in \(\gamma\) ein. Übernahme erfordert mindestens eine unabhängige Evidenzgruppe außerhalb des Selbstmodells. | ADR-0002 `independentCount` |
| P3 | `Confidence != Evidence` | Steigt die angegebene Sicherheit einer Aussage ohne neue unabhängige Evidenzgruppe, ist das ein protokollierter Verstoß (Schutzinvariante 3). | neu |
| P4 | `Self-description != Self-knowledge` | Jede Selbstaussage über Fähigkeiten trägt einen Messbezug. Ohne Verhaltensmessung bleibt ihr Status `HYPOTHESIS` (SRM-Tag). | SRM-Tags in `selfModel.mjs` |
| P5 | `Correction != Submission` | Widerspruch **ohne** Evidenz löst eine erneute Prüfung aus, aber keine Übernahme. Widerspruch **mit** Evidenz durchläuft \(\mathcal G\) wie jede andere Änderung. Widerspruch wird weder ignoriert noch automatisch befolgt. | neu |
| P6 | `Growth != Accumulation` | Wachstum wird nur an vorab festgelegten externen Messgrößen festgestellt. Umfang oder Länge von Selbstmodell und Gedächtnis gelten nicht als Wachstum. | RGE-01 M1, M6 |
| P7 | `Stability != Immutability` | Alles außerhalb von \(\mathcal U\) bleibt revidierbar, auch übernommene Quintessenzen. Revision erfolgt reversibel und mit Herkunft, ohne Löschung. | ADR-0005 Relevanz-Overlays, append-only Store |
| P8 | Demut wird extern gemessen | \(\mathcal H\) gilt nur als erfüllt durch externe Kalibrierungs- und Revisionsmessung, nie durch Selbstauskunft (Schutzinvariante 6). | RGE-01 M2, M5 |

### 3. Herkunft jeder Übernahme

Jede durch \(\mathcal G\) oder \(\mathcal G_F\) übernommene Änderung speichert:

- Zyklus,
- Evidenzgruppen,
- Ergebnis \(\gamma\),
- Vorgängerzustand.

Nur so kann eine spätere Solutio gezielt einzelne Übernahmen zurücknehmen statt den ganzen Zustand.

### 4. Geltungsbereich

Diese Regeln gelten für Forschungs- und Sandbox-Schleifen (RGE-Experimente, kognitive Module im Shadow-Modus). Eine Wirkung auf produktive Systeme hat dieses ADR nicht. Eine produktive Übernahme erfordert eine eigene Entscheidung nach ADR-0006 (Statussemantik), sofern dieses angenommen ist.

## Konsequenzen

**Positiv**

- Die Schutzregeln können nicht durch Lernen erodieren.
- Inflation und Selbstbestätigung werden als Messgrößen sichtbar.
- Verstreute Einzelmechanismen erhalten eine gemeinsame normative Grundlage.

**Kosten**

- \(\mathcal U\) muss maschinenlesbar und versioniert vorliegen, mit Prüfsumme.
- Ein Validator `touches_invariant_layer` ist nötig.
- P5 benötigt eine Unterscheidung zwischen „Widerspruch mit Evidenz“ und „Widerspruch ohne Evidenz“ im Eingabeformat.

**Risiko**

Strenge Tore können Wachstum lähmen („Demut als Lähmung“, Analyse V0.2, Gegenmodell 5). RGE-01 prüft das ausdrücklich. Ein ungünstiges Ergebnis ist ein Revisionsgrund für dieses ADR.

## Nichtentscheidung

- Keine Implementierung.
- Keine Festlegung, wo \(\mathcal U\) technisch gespeichert wird.
- Keine Auflösung der ADR-Nummernkonflikte.
- Keine Aussage über Bewusstsein oder Erleben.

## Offene Entscheidungen für Johannes Süß

1. Annahme von P1–P8 einzeln oder gesamt.
2. Soll die Liste der geschützten Kennungen aus ADR-0005 in \(\mathcal U\) aufgehen?
3. Verfahren zur Auflösung der ADR-Nummernkonflikte.
4. Soll RGE-01 vor der Annahme dieses ADR laufen, damit die Ergebnisse es mitbestimmen?
