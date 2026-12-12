# Rückgabe-Handoff: ADR-0007 Revision 1 und Entwurf der Invariantenebene U

**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Verantwortlich:** Johannes Süß
**Erstellt von:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung bewusst nicht geführt
**Auftrag:** „ja, arbeite ADR-0007 unter dieser Nummer weiter aus"
**Branch:** `claude/charming-pasteur-y710dq`
**Vorgänger:** `2026-12-12_CLAUDE_RGE01_RETURN_V0.4.md`

Nachtrag zum Vorgänger: Dort steht „nichts committet“. Diese Angabe ist überholt, denn die Dokumente wurden danach in `c82fe8e` und `9dd8844` committet. Der Vorgänger bleibt trotzdem unverändert, weil Handoffs unveränderlich sind.

**Epistemischer Status:** normativer Vorschlag. Die Wirksamkeit gegen Inflation ist unverified.
**Reviewstatus:** unreviewed

## Ergebnis

1. **ADR-0007 überarbeitet** (Revision 1, Status `PROPOSED`). Neu sind:
   - Bestandsaufnahme der vier vorhandenen Schutzlisten mit den Abweichungen A1–A5,
   - die normativen Regeln U-1 bis U-5 und die Einordnung in die `DENY`-Stufe von ADR-0002,
   - P1–P8 mit Prüfebene (Kandidat, Reaktion, Messung) und Verstoßkennungen,
   - das Eingabeformat für Widerspruch (P5),
   - das Schema des Herkunftsdatensatzes,
   - Prüfnachweise, Migrationsschritte, Alternativen, Risiken und Annahmekriterien nach ADR-0006,
   - sieben offene Entscheidungen.
2. **Maschinenlesbarer Entwurf** unter `schemas/invariants/`, Status `DRAFT`, an kein Modul angebunden:
   - `U_V0.1.json`: Spezifikation. Sie ist die Vereinigung der Listen aus rrlp, regeneration, strategy-evolution und transfer @ `cb67636`, plus `U`.
   - `invariants.mjs`: reine Prüffunktionen ohne Abhängigkeiten.
   - `invariants.test.mjs`: 13 Tests mit Positiv- und Negativfällen.

## Prüfungen

- `node --test schemas/invariants/invariants.test.mjs`: 13/13 bestanden.
- Kein bestehendes Modul wurde verändert.

## Dateien und Prüfsummen (SHA-256)

| Datei | SHA-256 |
|---|---|
| `decisions/ADR-0007_EPISTEMIC_HUMILITY_INVARIANTS.md` | `fcd9caff3f7e94d7e82ce582d61bf818971e4c54974a0802702a068d9ba198d5` |
| `schemas/invariants/U_V0.1.json` | `f842b0eeb3f8ef83ddabd74216eeaa93e579a0934a7804f897b5c80587d1eb99` |
| `schemas/invariants/invariants.mjs` | `884ebc487770a85a036cb6deb7762879709c2d6b5c67dd10fd7daa53efd6bcb4` |
| `schemas/invariants/invariants.test.mjs` | `f697334cb579d6a620df0b5c8bd562bd2018e73494ebf0a8a3eb7a7702c5ea33` |

## Offene Blocker

- Entscheidungen 1–7 aus ADR-0007 §16.
- Wichtigste: Annahme von P1–P8, Umgang mit der Überblockierung durch `token`, wer Evidenzgruppen etikettiert, und die Freigabe der Migration.
- Die ADR-Nummernkonflikte 0003 und 0004 bleiben ungelöst.
- Die Codequellen liegen auf ungemergtem Branch `ccr-05bf3d01-8z9z1d`.

## Nächster zulässiger Schritt

Review von ADR-0007 und `U_V0.1.json` durch Johannes Süß oder eine beauftragte Instanz. Die Migration bestehender Module erfolgt nur nach eigener Freigabe.
