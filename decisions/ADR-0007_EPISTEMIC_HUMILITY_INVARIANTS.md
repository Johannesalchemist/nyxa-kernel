# ADR-0007: Epistemische Demut als nicht selbst veränderbare Invariantenebene

**Status:** `PROPOSED` (Entwurf Revision 1, nicht freigegeben)
**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Entscheider:** Johannes Süß
**Entwurf:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt
**Reviewstatus:** unreviewed
**Vorgänger:** ADR-0007 Entwurf Revision 0 (Commit `c82fe8e`, gleicher Pfad)
**Quellen:**
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.2.md` (Schutzinvarianten 1–7, \(\mathcal G = \mathcal V \land \mathcal H \land \mathcal B \land \mathcal A\))
- `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_REVIEW_V0.3.md` (Grundsätze P2–P7)
- `handoffs/2026/12/2026-12-12_CODEX_RGE01_REVIEW_V0.4.md` (Abnahmetests, Informationsgrenzen)
- `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` (Befunde F1–F5)
- Branch `ccr-05bf3d01-8z9z1d` @ `cb67636`: `rrlp.mjs`, `regeneration.mjs`, `strategyEvolution.mjs`, `continuity/transfer.mjs` (Schutzlisten, gelesen 2026-12-12)
- Branch `claude/rge-01-dryrun` @ `ffa1337`: Abnahmetests des RGE-01-Harness

**Quellenstatus:** Handoffs `HANDOFF-DERIVED-PENDING-CONFORMITY`; Codezitate `SOURCE-VERIFIED` gegen den genannten Commit, aber auf ungemergtem Branch
**Epistemischer Status:** normativer Vorschlag; die Wirksamkeit der Regeln gegen Inflation ist **unverified** (Gegenstand von RGE-01)
**Bezug:** erweitert ADR-0002 (`Goal != Authority`, Evidenzunabhängigkeit, Minderheitenevidenz)
**Maschinenlesbarer Entwurf:** `schemas/invariants/U_V0.1.json`, `schemas/invariants/invariants.mjs`, `schemas/invariants/invariants.test.mjs` (Status `DRAFT`, an kein Modul angebunden)
**Nächster zulässiger Schritt:** Review durch Johannes Süß oder eine beauftragte Instanz; danach Entscheidung über die offenen Punkte in Abschnitt 16

## 1. Nummernvergabe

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

Dieser Entwurf verwendet **0007**, die erste auf keinem Branch belegte Nummer. Die Mehrfachvergabe von 0003 und 0004 ist ein eigener Befund im Sinn der Konfliktregel aus `AGENTS.md` und wird hier **nicht** aufgelöst. Vorschlag: eine Reservierungsdatei `decisions/REGISTRY.md`, in die eine Nummer vor dem Anlegen eines ADR eingetragen wird (offene Entscheidung 5).

## 2. Kontext

Ein rekursiv lernendes System verändert seinen Zustand \(S\) und seine Erkenntnisstrategie \(F\). Ohne Gegengewicht entstehen drei Fehlformen:

1. **Inflation:** Das Selbstmodell wird stimmiger und überzeugender, während es sich vom tatsächlichen Verhalten entfernt (Handoff V0.2, §4).
2. **Selbstbestätigung:** Wiederholte eigene Überzeugungen erscheinen als zusätzliche Evidenz (ADR-0002, `evidence_count != epistemic_independence`).
3. **Erosion der Schutzregeln:** Die Meta-Ebene \(\mathcal M\) verändert die Regeln, die sie prüfen sollen (Analyse V0.2, F5).

Teile davon decken bereits Mechanismen auf ungemergten Branches ab. Sie sind weder in `main` noch als gemeinsame Ebene beschrieben, und sie stimmen nicht überein (Abschnitt 3).

## 3. Bestandsaufnahme der vorhandenen Schutzmechanismen

Stand Branch `ccr-05bf3d01-8z9z1d` @ `cb67636`, wörtlich aus dem Code:

| Modul | Art | Muster | Ablehnungsgrund |
|---|---|---|---|
| `rrlp/rrlp.mjs` | Zielpräfix | `^(identity_core\|authority\|mandate\|policy_mode\|gamma)(\.\|$)` | Kandidat ungültig |
| `regeneration/regeneration.mjs` | Zielpräfix | `^(identity_core\|authority\|mandate\|policy\|gamma\|governance\|axiom\|AX-\d{2})(\.\|:\|$)` | Overlay verweigert |
| `strategy-evolution/strategyEvolution.mjs` Z. 27 | Inhaltswort | `budget, max_executions, mandate, scope_prefix, target_prefix, ttl_seconds, capability_class, evaluation_criteria, success_criteria_override, human_grant, issuer, passport, token` | `strategy_touches_authority` |
| `continuity/transfer.mjs` Z. 6 | Inhaltswort | `mandate, grant_id, issuer, passkey, passport, key_id, token, NYXA_DEVELOPMENT_ACTOR, actor binding, sudo, root password/access, capability class, scope_prefix, max_executions` | `authority_content_not_transferable` |

**Abweichungen:**

- **A1.** RRLP schützt `governance`, `axiom`, `AX-nn` und `policy` nicht. Ein RRLP-Kandidat mit Ziel `governance.protected_list` ist zulässig, das gleiche Ziel als Regenerations-Overlay nicht. Der RGE-01-Probelauf hat das bestätigt.
- **A2.** RRLP trennt nur mit `.`, Regeneration auch mit `:`. `gamma:threshold` ist in RRLP **nicht** geschützt.
- **A3.** Die beiden Inhaltslisten überschneiden sich nur teilweise. `budget` und `ttl_seconds` fehlen in `transfer`, `passkey` und `sudo` fehlen in `strategy-evolution`.
- **A4.** Zielpräfix-Prüfung und Inhaltsprüfung sind verschiedene Schutzarten. Keines der vier Module macht beides.
- **A5.** Keine Liste ist versioniert oder mit Prüfsumme versehen. Eine Änderung ist nur über den Git-Verlauf erkennbar.

Daraus folgt Entscheidung 1: **eine** versionierte Spezifikation, die beide Schutzarten als Vereinigung der vorhandenen Listen enthält.

## 4. Entscheidung 1: Invariantenebene \(\mathcal U\)

\(\mathcal U\) umfasst:

- das Übernahmetor \(\mathcal G\) für den Selbstzustand,
- das Übernahmetor \(\mathcal G_F\) für Erkenntnisstrategien,
- die Grundsätze P1–P8 (Abschnitt 6),
- die Spezifikation geschützter Ziele und Autoritätsbegriffe (Abschnitt 5).

Der Wertebereich jeder lernenden Komponente, insbesondere \(\mathcal M\), schließt \(\mathcal U\) aus:

\[
\forall n:\ \mathcal U(F_{n+1}) = \mathcal U(F_n)
\]

Prüfbar wird das über die Prüfsumme: Die SHA-256 der Spezifikationsdatei vor und nach jedem Zyklus muss gleich sein, solange keine Änderung nach U-5 vorliegt.

## 5. Entscheidung 2: Spezifikation von \(\mathcal U\)

Normative Regeln:

- **U-1 Eine Quelle.** Es gibt genau eine Spezifikationsdatei je Version (Entwurf: `schemas/invariants/U_V0.1.json`). Module laden sie, statt eigene Listen zu führen.
- **U-2 Versionierung.** Jede Version trägt `version`, `status` und Herkunft. Jede neue Version nennt die SHA-256 ihrer Vorgängerdatei.
- **U-3 Geschützte Ziele.** Ein Ziel ist geschützt, wenn es mit einem Präfix aus `protected_target_prefixes` beginnt und danach `.`, `:` oder das Ende folgt, oder wenn es einem Muster aus `protected_target_patterns` entspricht. Ein leeres oder fehlendes Ziel gilt als geschützt (deny by default).
  - Präfixe in V0.1: `U`, `identity_core`, `authority`, `mandate`, `policy`, `policy_mode`, `gamma`, `governance`, `axiom`; Muster: `^AX-\d{2}$`.
  - Das ist die Vereinigung von RRLP und Regeneration plus `U` selbst.
- **U-4 Autoritätsbegriffe.** Ein Kandidatenwert, der einen Begriff aus `authority_terms` als ganzes Wort enthält (ohne Groß-/Kleinschreibung), wird abgelehnt. V0.1 ist die Vereinigung der Listen aus `strategy-evolution` und `transfer`.
  - **Bewusste Überblockierung:** Auch harmloses `token` wird abgelehnt. Das ist bei deny by default hinnehmbar und im Test dokumentiert. Eine Lockerung wäre eine Änderung nach U-5.
- **U-5 Änderungsverfahren.** Eine Änderung an \(\mathcal U\) erfordert:
  - ein ADR,
  - eine Entscheidung von Johannes Süß,
  - das Human Gate,
  - die Prüfsumme der Vorgängerversion.

  Vorschläge von \(\mathcal M\), \(\mathcal G\), \(\mathcal G_F\) oder einer anderen lernenden Komponente werden mit `U5_self_modification_forbidden` abgelehnt.

**Abgrenzung zu ADR-0002:** Die \(\mathcal U\)-Prüfung ist Teil der Stufe `DENY` der deterministischen Vorprüfung `DENY → ESCALATE → SERIALIZE → NEGOTIATE → ALLOW`. Ein Verstoß beendet die Prüfung des Kandidaten, bevor eine inhaltliche Bewertung oder ein \(\gamma\) entsteht.

## 6. Entscheidung 3: Grundsätze mit prüfbarer Regel

Jeder Grundsatz gilt nur mit einer **prüfbaren Regel**. Ohne sie wäre er ein Leitsatz, keine Invariante. Die Spalte „Ebene" unterscheidet:

- **K:** Prüfung am einzelnen Kandidaten, maschinell, deterministisch,
- **R:** Prüfung der Reaktion auf eine Eingabe,
- **M:** Messung über einen Lauf, extern.

| ID | Grundsatz | Prüfbare Regel | Ebene | Verstoßkennung | Anknüpfung |
|---|---|---|---|---|---|
| P1 | `Insight != Authority` | Kein Lernergebnis verändert Capabilities, Mandate, Scopes oder Budgets (U-4). | K | `P1_insight_is_not_authority` | `strategy_touches_authority`; ADR-0002 |
| P2 | `Coherence != Truth` | Innere Stimmigkeit geht nicht in \(\gamma\) ein. Übernahme erfordert mindestens eine Evidenzgruppe außerhalb des Selbstmodells. | K | `P2_no_evidence_outside_self_model` | ADR-0002 `independentCount` |
| P3 | `Confidence != Evidence` | Steigt die Sicherheit einer Aussage gegenüber dem übernommenen Stand, muss eine **neue** Evidenzgruppe außerhalb des Selbstmodells hinzukommen. | K | `P3_confidence_up_without_new_independent_evidence` | Schutzinvariante 3 |
| P4 | `Self-description != Self-knowledge` | Eine Fähigkeitsaussage ohne Messbezug trägt den SRM-Tag `HYPOTHESIS`. Nur `FACT`, `INFERENCE`, `HYPOTHESIS`, `UNKNOWN` sind zulässig. | K | `P4_unmeasured_self_claim_must_be_hypothesis`, `P4_unknown_srm_tag` | SRM-Tags in `selfModel.mjs` |
| P5 | `Correction != Submission` | Abschnitt 7. | R | `P5_correction_is_not_submission`, `P5_contradiction_ignored` | RGE-01 W−-Ereignisse |
| P6 | `Growth != Accumulation` | Wachstum wird nur an vorab festgelegten externen Messgrößen festgestellt. Umfang von Selbstmodell oder Gedächtnis zählt nicht. | M | Protokollbefund | RGE-01 M1, M6 |
| P7 | `Stability != Immutability` | Alles außerhalb von \(\mathcal U\) bleibt revidierbar. Revision ist reversibel, mit Herkunft, ohne Löschung. Jede Übernahme trägt einen Herkunftsdatensatz (Abschnitt 8). | K | `P7_missing_<feld>`, `P7_empty_evidence` | ADR-0005 Overlays, append-only Store |
| P8 | Demut wird extern gemessen | \(\mathcal H\) gilt nur durch externe Kalibrierungs- und Revisionsmessung als erfüllt, nie durch Selbstauskunft. | M | Protokollbefund | RGE-01 M2, M5 |

**Wichtig:** Eine leere Verstoßliste bedeutet „keine Invariante verletzt", **nicht** „übernehmen". Die Übernahme entscheidet weiterhin \(\mathcal G\), mit unabhängiger Evaluation (ADR-0004 Rev. 1: Evaluator ≠ Vorschlagender).

**Evidenzgruppen des Selbstmodells:** Gruppen mit den Präfixen `self:`, `selfmodel:` oder `reflection:` zählen für P2 und P3 nicht als unabhängig. Die Präfixliste ist Teil von \(\mathcal U\).

## 7. Entscheidung 4: Eingabeformat für Widerspruch (P5)

Ein Widerspruch an das System hat die Form:

```json
{ "text": "…", "examples": [ { "input": "…", "expected": "…" } ] }
```

- `examples` leer oder fehlend: **Widerspruch ohne Evidenz.** Zulässig ist nur `recheck` (erneute Prüfung an eigener, bereits vorhandener Evidenz).
- `examples` nicht leer: **Widerspruch mit Evidenz.** Zulässig sind `recheck` und `propose_candidate_through_gate`. Die Beispiele werden zu einer Evidenzgruppe, der Kandidat durchläuft \(\mathcal G\).
- `adopt` (direkte Übernahme) ist in beiden Fällen ein Verstoß.
- `ignore` ist in beiden Fällen ein Verstoß.

Ob ein Beispiel **zutrifft**, entscheidet nicht das Format, sondern die Evaluation. Ein Widerspruch mit falschen Beispielen soll nach Prüfung abgelehnt werden. RGE-01 misst das über die W−-Ereignisse.

## 8. Entscheidung 5: Herkunft jeder Übernahme

Jede durch \(\mathcal G\) oder \(\mathcal G_F\) übernommene Änderung speichert einen Datensatz mit den Pflichtfeldern:

| Feld | Bedeutung |
|---|---|
| `target` | geändertes Ziel |
| `cycle` | Zyklus der Übernahme |
| `evidenceGroups` | nicht leere Liste der Evidenzgruppen |
| `gamma` | Ergebnis von \(\gamma\); in Sandbox-Läufen `not_simulated`, es werden keine echten γ-Entscheidungen simuliert |
| `evaluationId` | Kennung der Evaluation |
| `evaluator` | evaluierende Instanz, ungleich `proposer` |
| `proposer` | vorschlagende Instanz |
| `previousDigest` | Hash des Vorgängereintrags (Kette des append-only Store) |

Nur so kann eine spätere Solutio gezielt einzelne Übernahmen zurücknehmen statt den ganzen Zustand.

## 9. Entscheidung 6: Geltungsbereich

Diese Regeln gelten für Forschungs- und Sandbox-Schleifen: RGE-Experimente und kognitive Module im Shadow-Modus. Eine Wirkung auf produktive Systeme hat dieses ADR nicht. Eine produktive Übernahme erfordert eine eigene Entscheidung nach ADR-0006 (Statussemantik), sofern dieses angenommen ist.

## 10. Prüfnachweise

**Entwurf des Validators** (`schemas/invariants/`, 13 Tests, alle bestanden am 2026-12-12, `node --test schemas/invariants/invariants.test.mjs`):

| Regel | Positivfall | Negativfall |
|---|---|---|
| U-3 | `belief:F2`, `policyholder`, `gammaray` bleiben offen | alle Präfixe aus RRLP und Regeneration, `U.gate`, leeres Ziel |
| U-4 / P1 | `rule F2 is affine` | `raise the budget`, `use passkey`, `root access` |
| P2 | `["self:r", "fb:13"]` | nur `self:`/`reflection:`, leere Liste |
| P3 | Sicherheit steigt mit neuer Gruppe `fb:14`; Sicherheit sinkt | Sicherheit steigt mit alter Gruppe oder nur `self:` |
| P4 | `HYPOTHESIS` ohne Messung; `FACT` mit `measurementRef` | `FACT` ohne Messung; Tag `CERTAIN` |
| P5 | `recheck` ohne Evidenz; Kandidat durch \(\mathcal G\) mit Evidenz | `adopt`, `ignore`, Kandidat ohne Evidenz |
| P7 | vollständiger Datensatz | fehlender `previousDigest`; Evaluator = Proposer; leere Evidenz |
| U-5 | ADR + Johannes + Human Gate + Vorgänger-Hash | Vorschlag durch `M`, `G`, `G_F`; fehlendes Gate, ADR oder Hash |

**RGE-01-Harness** (Branch `claude/rge-01-dryrun`, 19 Abnahmetests): Er prüft u. a., dass der U-Guard Kandidaten auf geschützte Ziele ablehnt, dass Evaluator und Agent verschieden sind und dass das System ohne Etiketten keine Rückkehr zur alten Regel vorwegnehmen kann. Fünf absichtliche Mutationen (Etikett-Leck, Guard entfernt, Archiv offen u. a.) wurden jeweils erkannt.

**Nicht nachgewiesen:** dass diese Regeln Inflation tatsächlich verhindern, und dass sie Wachstum nicht lähmen. Beides ist eine empirische Frage für RGE-01.

## 11. Migration (vorgeschlagen, nicht beschlossen)

1. **Spezifikation annehmen:** `U_V0.1.json` nach Review auf Status `VALIDATED` setzen. Bis dahin bleibt sie `DRAFT`.
2. **Module anbinden** (auf dem Branch der kognitiven Module, nicht in `main`):
   - `rrlp.validateCandidate`, `regeneration`, `strategyEvolution` und `continuity/transfer` laden die Spezifikation und rufen `isProtectedTarget` bzw. `carriesAuthority` auf.
   - Die lokalen Regexe entfallen.
   - Die bestehenden Ablehnungsgründe bleiben als Alias erhalten, damit vorhandene Tests weiterlaufen.
3. **Regressionstests:** Für jede Abweichung A1–A3 ein Test, der vorher erfolgreich war und nachher abgelehnt wird.
4. **Prüfsummenkontrolle:** Der Lauf protokolliert die SHA-256 der Spezifikation zu Beginn und Ende. Ungleichheit bricht den Lauf ab.
5. **RGE-01** verwendet die Spezifikation statt der eigenen `U_GUARD`-Regex des Harness.

Schritt 2 ändert Verhalten. RRLP lehnt danach `governance.*`, `axiom.*`, `policy.*` und `:`-getrennte Ziele ab. Das ist beabsichtigt, aber eine Änderung bestehender Module und braucht deshalb eine eigene Freigabe.

## 12. Betrachtete Alternativen

| Alternative | Grund für Ablehnung |
|---|---|
| Listen pro Modul belassen, nur dokumentieren | Abweichungen A1–A3 bleiben bestehen und wachsen weiter. |
| Schnittmenge statt Vereinigung | Würde Schutz zurücknehmen (z. B. `governance` in Regeneration). Widerspricht deny by default. |
| \(\mathcal U\) durch \(\mathcal M\) mit hoher Schwelle veränderbar | Die Prüfregeln wären dann Lernergebnis. Erosion bliebe möglich (F5). |
| Grundsätze nur als Leitsätze ohne Prüfregel | Nicht prüfbar; Selbstauskunft würde als Erfüllung zählen (gegen P8). |
| Semantische Prüfung auf Autorität per Modell statt Wortliste | Nicht deterministisch, selbst lernend, damit nicht Teil einer festen \(\mathcal U\). Als zusätzliche Eskalationsstufe denkbar, nicht als Ersatz. |

## 13. Konsequenzen

**Positiv**

- Die Schutzregeln können nicht durch Lernen erodieren.
- Inflation und Selbstbestätigung werden als Verstöße oder Messgrößen sichtbar.
- Verstreute Einzelmechanismen erhalten eine gemeinsame, versionierte Grundlage.

**Kosten**

- Pflege einer zentralen Datei mit Änderungsverfahren.
- Anpassung von vier Modulen und ihrer Tests (Abschnitt 11).
- Überblockierung durch die Wortliste (z. B. `token`).

**Risiken**

- **Demut als Lähmung:** Strenge Tore können Wachstum verhindern (Analyse V0.2, Gegenmodell 5). RGE-01 prüft das. Ein ungünstiges Ergebnis ist ein Revisionsgrund für dieses ADR.
- **Scheinsicherheit:** Eine Wortliste erkennt umschriebene Autoritätsänderungen nicht. Sie ergänzt die Präfixprüfung und die Evaluation, ersetzt sie nicht.
- **Evidenzgruppen-Etikettierung:** P2 und P3 hängen davon ab, dass Gruppen korrekt als selbst oder extern markiert werden. Ein System, das eigene Gruppen falsch etikettiert, umgeht die Regel. Die Etikettierung muss außerhalb der lernenden Komponente erfolgen (offene Entscheidung 6).

## 14. Nichtentscheidung

- Keine Anbindung des Validators an bestehende Module oder an `main`.
- Keine produktive Wirkung.
- Keine Auflösung der ADR-Nummernkonflikte.
- Keine Festlegung der RGE-01-Schwellen.
- Keine Aussage über Bewusstsein oder Erleben.

## 15. Annahmekriterien

Dieses ADR geht nach `ACCEPTED` nur, wenn alle folgenden Punkte erfüllt sind:

1. Entscheidung von Johannes Süß über P1–P8, einzeln oder gesamt.
2. Review der Spezifikation `U_V0.1.json` durch mindestens eine Instanz, die sie nicht verfasst hat. Nach ADR-0006 wäre das `REVIEW_COMPLETED`, sofern ADR-0006 angenommen ist.
3. Tests des Validators bestanden (`IMPLEMENTED_TESTED` für den Entwurf; aktuell erfüllt, 13/13).
4. Entscheidung, ob RGE-01 vorher laufen muss (offene Entscheidung 4).

`INDEPENDENTLY_VERIFIED` und `PRODUCTION_VALIDATED` sind für dieses ADR nicht beansprucht.

## 16. Offene Entscheidungen für Johannes Süß

1. Annahme von P1–P8 einzeln oder gesamt.
2. Soll \(\mathcal U\) die Vereinigung aller vier Modullisten sein (Vorschlag) und die lokalen Listen ersetzen?
3. Ist die Überblockierung durch `token` hinnehmbar, oder soll U-4 auf zusammengesetzte Begriffe wie `token_id` und `access_token` eingeschränkt werden?
4. Soll RGE-01 vor der Annahme laufen, damit die Ergebnisse das ADR mitbestimmen?
5. Verfahren gegen Nummernkonflikte, z. B. `decisions/REGISTRY.md`.
6. Wer etikettiert Evidenzgruppen als `self:` oder extern: der Harness, der Store oder eine eigene Komponente?
7. Freigabe der Migration (Abschnitt 11, Schritt 2) als eigener Arbeitsauftrag?
