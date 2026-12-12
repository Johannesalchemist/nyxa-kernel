# Rückgabe-Handoff: ADR-0007 Revision 2

**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Verantwortlich:** Johannes Süß
**Erstellt von:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung bewusst nicht geführt
**Auftrag:** ADR-0007 unter dieser Nummer weiter ausarbeiten mit drei Teilen:
- gemeinsame, versionierte Schutzliste für rrlp und regeneration,
- Prüfung geschützter Ziele,
- Vorschlag zur Nummernreservierung.

Andere Branches bleiben unangetastet. Das ADR bleibt `PROPOSED`.
**Branch:** `claude/charming-pasteur-y710dq`
**Vorgänger:** `2026-12-12_CLAUDE_ADR0007_RETURN_V0.5.md` (Revision 1, Commit `7012958`)
**Epistemischer Status:** normativer Vorschlag. Die Wirksamkeit gegen Inflation ist unverified.
**Reviewstatus:** unreviewed

## Ergebnis

1. **Gemeinsame Schutzliste** in `schemas/invariants/U_V0.2.json`, Abschnitt `protected_targets`:
   - Sie ist eine Obermenge der wörtlichen Listen aus rrlp und regeneration @ `cb67636`, plus `u`.
   - `U_V0.1.json` wurde entfernt. V0.2 nennt Pfad, Commit und SHA-256 der Vorgängerdatei (Regel U-2).
2. **Prüfung geschützter Ziele** (`checkTarget`, ADR §5.2): fünf Schritte in fester Reihenfolge.
   - fehlt,
   - zu lang,
   - Zeichensatz (nur druckbares ASCII),
   - Kopfgrammatik,
   - geschützter Kopf, ohne Unterschied von Groß- und Kleinschreibung.

   Der erste zutreffende Schritt liefert den Grund.
3. **Neue Befunde** gegen die wörtlichen Regexe:
   - **A6:** Regeneration schützt `policy_mode` nicht.
   - **A7:** Beide Listen lassen sich umgehen, nämlich über Groß- und Kleinschreibung, führenden Leerraum, Nullbreitenzeichen, kyrillische Buchstaben, `/` als Trenner und `AX-` mit drei Ziffern.

   Ob ein Aufrufer solche Ziele heute erzeugt, ist unknown.
4. **Anbindungsskizze** für rrlp und regeneration (ADR §5.3). Die bisherigen Ablehnungsgründe bleiben gleich. Die Skizze ist nicht umgesetzt.
5. **Vorschlag zur Nummernreservierung** (ADR §17):
   - `decisions/REGISTRY.md` auf `main`,
   - Reservierung per Merge einer einzelnen Registerzeile,
   - keine Wiederverwendung von Nummern,
   - 0003 und 0004 werden als `CONFLICT` eingetragen, ohne Umnummerierung,
   - eine nur lesende Duplikatprüfung.

   Die Registerdatei wurde nicht angelegt.
6. **RGE-01-Modellpilot:** Als Nichtentscheidung vermerkt. Ausführungsort und Modell bleiben offen, solange Modellbestand, Ressourcen und Isolation auf Server B ungeklärt sind.

## Prüfungen

- `node --test schemas/invariants/invariants.test.mjs`: 17/17 bestanden. Neu sind die Tests für Obermenge, Lücken, Umgehungen, Verträglichkeit, keine Überanpassung und Reihenfolge.
- Sechs Mutationen wurden in einer Kopie im Scratchpad eingebaut. Jede wurde erkannt; zwischen 2 und 7 Tests schlugen fehl.
- ADR-Nummern über alle Remote-Branches erneut geprüft: ADR-0007 gibt es nur auf diesem Branch.
- Kein bestehendes Modul und kein anderer Branch wurde verändert.

## Dateien und Prüfsummen (SHA-256)

| Datei | Änderung | SHA-256 |
|---|---|---|
| `decisions/ADR-0007_EPISTEMIC_HUMILITY_INVARIANTS.md` | geändert | `f2c2c0e7749ea921072316eaccb90311866208d932758ed7ce08e656dc9853bb` |
| `schemas/invariants/U_V0.2.json` | neu | `ed13aa9d1f6fbc5fff854c8059133d4dada9286cdcc56f322daec898b61ebc62` |
| `schemas/invariants/U_V0.1.json` | entfernt (Vorgänger `f842b0ee…`) | – |
| `schemas/invariants/invariants.mjs` | geändert | `d3a4574914aa91ee45e8880e133332e19a7a2f5449409e1db65487160bdd5485` |
| `schemas/invariants/invariants.test.mjs` | geändert | `ec4227b4cdd573797c63921b6d6e5332fcde444f69f03266cfd844aa3fc66af8` |

## Offene Blocker

Offen sind die Entscheidungen 1–8 aus ADR §16. Neu hinzugekommen ist Entscheidung 8: ob die strengeren Zielregeln (ASCII-Zwang, Kopfgrammatik) gewollt sind.

## Nächster zulässiger Schritt

Review von ADR-0007 Revision 2 und `U_V0.2.json`. Die Migration der Module und das Anlegen des Registers erfolgen nur nach eigener Freigabe.
