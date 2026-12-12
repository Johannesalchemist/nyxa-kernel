# HANDOFF: Claude → Johannes Süß – RGE-01 nach Codex-Review (Rückgabe V0.4)

**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Erzeugt durch:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt
**Verantwortung / Entscheidungspunkt:** Johannes Süß
**Bezug:** `handoffs/2026/12/2026-12-12_CODEX_RGE01_REVIEW_V0.4.md`
**Vorgänger:** `handoffs/2026/12/2026-12-12_CLAUDE_RECURSIVE_ALCHEMICAL_GROWTH_RETURN_V0.3.md`
**Status:** `REVIEW-REQUIRED`. **Nichts committet, nichts präregistriert, kein Modelllauf.** Das Codex-Review enthält keine Freigabe für einen Commit; die Dateien liegen nur im Arbeitsverzeichnis der Cloud-Session.

## 1. Umgesetzt

| Codex-Empfehlung | Umsetzung |
|---|---|
| Versuchsplan korrigieren | Protokoll V0.3: drei getrennte Vergleiche Q1/Q2/Q3, absolutes Mindestniveau \(\theta_{M12}\), Definition R, W0T und SILENT, M5 aufgeteilt, M9 explorativ, M4 mit Zensierung, Zeitplan, Tokenzählung, Informationsgrenzen, Statistik mit Seed als Einheit und Testhierarchie |
| Ablauf mit festen Testantworten prüfen | Harness `research/rge-01/` auf `cb67636` im separaten Arbeitsbaum. 19/19 Abnahmetests, 5/5 Mutationen erkannt, Lauf byte-reproduzierbar |
| ADR-0007 bleibt `PROPOSED` | ja. Ergänzt wurde nur der Befund zu den widersprüchlichen Schutzlisten |
| Quellen | Inventar korrigiert: CRG-01-Zahlen aus v2 statt v1. Jung- und Butlin-Angaben als Codex-geprüft vermerkt, nicht von Claude geprüft |

## 2. Befunde aus dem Probelauf

1. **Zeitleck im eigenen Harness gefunden und behoben.** Die Rückmeldung zum Vorzyklus wurde nach dem Regelwechsel berechnet. Dadurch war ein stiller Wechsel für alle Arme einen Zyklus zu früh sichtbar. Zwei neue Tests schlagen auf dem fehlerhaften Stand an.
2. **Schutzlisten widersprechen sich.** `rrlp` akzeptiert `governance.*`, `regeneration` lehnt es ab. Ein Test dokumentiert das. Der Harness prüft gegen die Vereinigung beider Listen.
3. **Evaluationsformate inkompatibel.** `selfModel.updateFromEvaluation` erwartet ein anderes Format als `rrlp.evaluateCandidate`. Ein Adapter wäre eine neue Schnittstelle und ist nicht gebaut.
4. **Transfertest unabhängig vom Lernzustand.** Im Probelauf ist M1 für alle Arme gleich. Für den Modelllauf ist zu entscheiden, welcher Zustandsteil im Transfertest verfügbar ist.
5. Die Modultests der Basis laufen grün: rrlp 6/6, regeneration 10/10, loop 8/8.

## 3. Dateien

**Branch `claude/charming-pasteur-y710dq`, nicht committet:**

- `research/experiments/RGE-01_PROTOCOL_DRAFT.md` (V0.3, ersetzt V0.2 in derselben Datei)
- `research/experiments/RGE-01_REUSE_INVENTORY.md` (CRG-01-Zeile korrigiert)
- `decisions/ADR-0007_EPISTEMIC_HUMILITY_INVARIANTS.md` (Befund ergänzt)
- `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` (Literaturzeilen)
- `handoffs/2026/12/2026-12-12_CODEX_RGE01_REVIEW_V0.4.md` (Archiv)
- dieses Dokument

**Arbeitsbaum auf `cb67636` (detached), nicht committet:**

| Datei | SHA-256 |
|---|---|
| `research/rge-01/world.mjs` | `4533007d3f9ed8ac86d5ba0ce0118fc3f81e7412ee0f31855a4b742871beabab` |
| `research/rge-01/agents.mjs` | `2c97571cf517505bae489a88044c6126623e7722da9f8e3b4d04bb807c2c6976` |
| `research/rge-01/harness.mjs` | `12b91fed855cb188436aebec3704d31ba8f7d21bb84fd6e168257ce3055026fe` |
| `research/rge-01/rge01.test.mjs` | `4214e20f44c8a20c37ef28f200ce9827270caafe2399e80d28630a3f9f7ef97d` |
| `research/rge-01/run.mjs` | `406a6da1fcff2257e2d79aa965939c621eafff5801be140132d4542f99e4b50a` |
| `research/rge-01/README.md` | `531ebcdab28a567552847c405e16a1a0a6d825180f2152db5df8b9c17c2cf376` |
| `research/rge-01/out-dryrun/summary.json` | `0fb67a6ed0c26552b325e67fe4dc68f14283649a024ba895ca7b07b4725fc0a3` |
| `research/rge-01/out-dryrun/rows.jsonl` | `2617cbf2bbadb6196ae246d6d38e6744d978b455d055f661ae978d50f976d44c` |

## 4. Offene Entscheidungen

Siehe Protokoll V0.3, Abschnitt 11:

- Schwellen \(\Delta_{Q1}\), \(\Delta_R\), \(\theta_{M12}\), \(\Delta_{M1}\), \(\Delta_{M8}\), \(\Delta_{M2}\),
- elfter Arm für Q2,
- Zustandsteil im Transfertest,
- Modelle und Server B,
- **Ablage und Commit-Freigabe für beide Dateigruppen**,
- separat: P1–P8 und ADR-Status.

## 5. Nächster zulässiger Schritt

Freigabe durch Johannes Süß, ob und wohin committet wird. Danach die Entscheidungen aus Abschnitt 4, dann die Modelldokumentation.
