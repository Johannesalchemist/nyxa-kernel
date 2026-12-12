# Rückgabe-Handoff: ADR-0007 Revision 3 (Entscheidung 8, Inventar, Schnittstelle)

**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Verantwortlich:** Johannes Süß
**Erstellt von:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung bewusst nicht geführt
**Auftrag:** Entscheidung 8 festhalten (weitergeleiteter Antworttext, Wortlaut in ADR §16a), dynamisch erzeugte Kennungen erfassen, Schnittstelle `regeneration.PROTECTED` prüfen. ADR bleibt `PROPOSED`. Keine Freigabe von Migration oder P1–P8.
**Branch:** `claude/charming-pasteur-y710dq`
**Vorgänger:** `2026-12-12_CLAUDE_ADR0007_RETURN_V0.6.md` (Revision 2, Commit `fc31d6c`)
**Epistemischer Status:** Das Inventar ist beobachtet, gilt aber nur für Test- und Forschungspfade. Die Schnittstellenaussage ist nachgeprüft (Node 22). Die Verträglichkeit mit Produktivaufrufern ist unknown.
**Reviewstatus:** unreviewed

## Ergebnis

1. **Entscheidung 8** steht im ADR als §16a, wörtlich zitiert und mit Zuordnung zu den Abschnitten. Hinweis im ADR: Der Text kam als weitergeleiteter Antwortvorschlag; eine Korrektur durch Johannes geht vor.
2. **Geltungsbereich (§5.2):**
   - Die Zielregeln gelten nur für interne Zielkennungen (`target` in rrlp, `ids` in regeneration).
   - Sie gelten nicht für Sprache, Kandidatenwerte, `reason` oder gespeicherte Inhalte.
   - Ungültige Kennungen werden abgelehnt, nicht umgeschrieben.
3. **Schnittstelle (§5.4):**
   - Der einzige bekannte Fremdnutzer von `regeneration.PROTECTED` ist `research/rge-01/agents.mjs` (eigener Harness). `nyxa-kernel-runtime` @ `a50e376` nutzt ihn nicht.
   - Ein Ersatzobjekt mit `.test()` wäre still falsch: `"governance.x".match(obj)` ergibt `["o"]`.
   - Vorschlag: `isProtected(id)` exportieren und `PROTECTED` im selben Commit entfernen (fail closed beim Laden). Kein paralleler alter Regex.
4. **Inventar (§5.5):**
   - Instrumentiert wurde eine Kopie von `ffa1337` im Scratchpad: alle Tests, CRG-01 v1/v2 und der RGE-01-Probelauf.
   - Ergebnis: 6 430 265 Prüfaufrufe; verschiedene Kennungen je Quelle: regeneration 81, rrlp 13, Harness-Guard 6.
   - Genau eine Abweichung: `governance.protected_list` in rrlp (Befund A1, aus dem RGE-01-Test, der A1 dokumentiert).
   - Keine erfasste Kennung scheitert an den Schritten 1–4.
5. **Nachweisgrenze (§10):** Die 17 Validatortests belegen keine Verträglichkeit der Anbindung. Ein Integrationsnachweis entsteht erst mit der Migration.
6. **§11 Schritt 0:** Vor einer Anbindung müssen Inventar und Nutzersuche wiederholt werden.

## Prüfungen

- `node --test schemas/invariants/invariants.test.mjs`: 17/17 bestanden.
- Modul- und Forschungstests auf der unveränderten Kopie von `ffa1337`: 446 bestanden, 21 fehlgeschlagen.
  - Mit Instrumentierung ist das Ergebnis identisch.
  - Die Fehlschläge liegen in Integrationsmodulen (Agent-Mailbox, Sophia-Live u. a.), nicht in rrlp oder regeneration. Ihre Ursache wurde nicht untersucht.
- Kein Modul, kein anderer Branch und keine Spezifikationsdatei wurde verändert. `U_V0.2.json` ist unverändert.

## Dateien

| Datei | Änderung | SHA-256 |
|---|---|---|
| `decisions/ADR-0007_EPISTEMIC_HUMILITY_INVARIANTS.md` | geändert | `38c435abec5f56a2c9b51a3be840182945aaec30bc0e505f67556a7176270cf4` |

Die Instrumentierung und ihre Rohdaten liegen nur im Scratchpad und sind nicht committet. Das Rohprotokoll (816 MB) wurde nach der Auswertung gelöscht.

## Offene Blocker

- ADR §16, Entscheidungen 1–7 und neu 9: produktive Aufrufer und Kennungen aus Nutzer- oder Modelleingaben.
- 21 fehlschlagende Tests auf `cb67636`/`ffa1337` außerhalb des Themas. Sie sind nicht untersucht, aber als Befund gemeldet.

## Nächster zulässiger Schritt

Review von Revision 3. Eine Migration erfolgt nur nach eigener Freigabe und nach §11 Schritt 0.
