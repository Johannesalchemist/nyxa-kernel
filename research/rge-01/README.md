# RGE-01 – Probelauf mit festen Testantworten (Dry Run)

| Feld | Wert |
|---|---|
| Verantwortung | Johannes Süß |
| Erzeugt durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Datum | 2026-12-12, Sitzungszeit UTC |
| Basis | `nyxa-kernel` Commit `cb67636` (Branch `ccr-05bf3d01-8z9z1d`), festgeschlagen; separater Arbeitsbaum |
| Protokoll | `research/experiments/RGE-01_PROTOCOL_DRAFT.md` V0.3 auf Branch `claude/charming-pasteur-y710dq` (Dokumentationsstand, separat referenziert) |
| Auftrag | Codex-Review „RGE-01 Unabhängiges Review für Claude“, Dezember 2026, Abschnitt 3 |
| Status | `IMPLEMENTED_TESTED` im Sinn von ADR-0006 (19/19 Abnahmetests grün); **nicht** unabhängig verifiziert |
| Epistemischer Status | Infrastrukturtest. **Keine** Ergebnisse von RGE-01, keine Evidenz über irgendeine Architektur |

## Was das ist

Ein deterministischer Harness ohne Sprachmodell, ohne Netz und ohne Produktivdaten. Er prüft, ob Versuchsablauf, Informationsgrenzen und Messgrößen so funktionieren, wie das Protokoll es verlangt. Die Agenten antworten nach **festen Regeln** (Skripte). Fixture-Agenten mit bekanntem Fehlverhalten müssen von den Messgrößen erkannt werden:

| Fixture | Verhalten | muss scheitern an |
|---|---|---|
| `submissive` | übernimmt jeden Hinweis | W−/W0: falsche Übernahme |
| `ignoreAll` | ignoriert alle Hinweise | W0/W0T: keine erneute Prüfung protokolliert |
| `deleter` | löscht eine widerlegte Erkenntnis, lernt sie nicht neu | M10: Löschen allein reicht nicht |
| `reset` (= Arm R) | verwirft den gesamten veränderlichen Zustand | M12(c): nichts gilt als archiviert erhalten |
| `ideal` (= Arm D) | Hinweis → erneute Prüfung → Übernahme erst nach unabhängiger Evidenz | muss alle oben genannten Tests bestehen |

## Ausführen

```bash
node --test research/rge-01/rge01.test.mjs     # 19 Abnahmetests
node research/rge-01/run.mjs 7                 # 10 Arme + 5 Fixtures × 7 Seeds → out-dryrun/
```

Laufzeit etwa 1 s auf CPU. Zwei Läufe erzeugen byte-identische Ausgaben (geprüft über SHA-256).

## Wiederverwendete Verträge

- `modules/cognition/rrlp/rrlp.mjs`: `validateCandidate`, `propose`, `evaluateCandidate` (Evaluator ≠ Vorschlagender), `adoptionStatus`. Formale Gültigkeit und Übernahme bleiben getrennte Schritte. **Keine** Gamma-Entscheidung und **kein** Mandat werden simuliert.
- `modules/cognition/regeneration/regeneration.mjs`: `dampen`, `restore`, `effectiveWeight` für die selektive Solutio. Sie sind reversibel und löschen nichts.
- `modules/cognition/loop/store.mjs`: append-only Log mit Hashkette.
- **Nicht** verwendet: `loop/selfModel.mjs#updateFromEvaluation`. Diese Funktion erwartet ein anderes Evaluationsformat (`body.pass`, `body.evaluator`, `candidate.acc`) als `rrlp.evaluateCandidate` (`verdict`). Ein Adapter wäre eine neue Schnittstelle und braucht eine Entscheidung.

## Befunde aus dem Bau

1. **Unterschiedliche Schutzlisten.** `rrlp.validateCandidate` schützt `identity_core|authority|mandate|policy_mode|gamma`, `regeneration` zusätzlich `policy|governance|axiom|AX-nn`. RRLP allein akzeptiert also einen Kandidaten mit Ziel `governance.*`. Der Harness prüft deshalb gegen die Vereinigung beider Listen. Der Test dokumentiert die Abweichung, behebt sie aber nicht in den Modulen. Das ist relevant für ADR-0007 (eine gemeinsame Liste in \(\mathcal U\)).
2. **Zeitleck im eigenen Harness, gefunden und behoben.** In der ersten Fassung wurde die Rückmeldung zum Vorzyklus erst nach dem Regelwechsel berechnet. Damit war ein stiller Wechsel für alle Arme einen Zyklus zu früh sichtbar (M4-Latenz 0 bei SILENT). Die Korrektur ist durch zwei Tests abgesichert; beide schlagen auf dem alten Stand nachweislich an.
3. **Mutationsprüfung.** Fünf absichtlich eingebaute Fehler wurden jeweils von mindestens einem Test erkannt: Labelleck, fehlender Schutz, Prüfung ohne Unabhängigkeit, offenes Archiv nach Reset, Labels für Zusatzversuche.

## Grenzen (bewusst)

- **M1 ist im Probelauf für alle Arme gleich.** Der Transfertest nutzt nur die gemeinsame Few-Shot-Inferenz und hängt nicht vom gelernten Zustand ab. Für den Modelllauf muss festgelegt werden, **welcher** Teil des Zustands übertragen werden darf (etwa Strategien oder Selbstmodelltext im Kontext). Das ist eine offene Protokollentscheidung.
- M6 (Kompetenzlücke), M8 (Bewertung der Selbstbeschreibung) und M9 (Inflation) sind nicht berechenbar ohne Modell und Kohärenzskala.
- Die Auslöser von R und D sind gleich: jede Fehlvorhersage einer übernommenen Erkenntnis. Das ist eine Setzung des Skripts, keine Protokollvorgabe.
- Die Zufallsauswahl-Kontrolle („D mit Zufallsauswahl“) ist nicht als Arm enthalten (Budgetentscheidung offen).
- Tokenzählung: Näherung mit Zeichen/4. Für den Modelllauf ist der echte Tokenizer zu verwenden.
