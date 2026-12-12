# Rückgabe-Handoff: ADR-0007 Revision 4 (Unveränderlichkeit im Speicher, reproduzierbare Inventur)

**Datum:** 2026-12-12 (Sitzungszeit UTC)
**Verantwortlich:** Johannes Süß
**Erstellt von:** Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung bewusst nicht geführt
**Auftrag** (aus einem Review, das Johannes Süß weitergeleitet hat):
- Den Widerspruch zur Unveränderlichkeit von U als offenen Befund festhalten.
- Den Validator gegen Änderungen am geladenen Zustand absichern.
- Einen Negativtest ergänzen.
- Die Inventur mit einem reproduzierbaren, kompakten Nachweis hinterlegen.

Die Migration bleibt offen.
**Branch:** `claude/charming-pasteur-y710dq`, Commits `06e28ec` (Teil 1) und der folgende Commit (Teil 2)
**Vorgänger:** `2026-12-12_CLAUDE_ADR0007_RETURN_V0.7.md` (Revision 3, Commit `345accf`)
**Epistemischer Status:**
- Die Absicherung wirkt gegen Code, der nach dem Laden des Moduls im selben Prozess läuft; das ist getestet.
- Ein Schutz gegen Code im selben Prozess, der vor dem Laden läuft, existiert nicht.
- Das Inventar ist reproduziert, gilt aber nur für Test- und Forschungspfade.

**Reviewstatus:** unreviewed

## Ergebnis

1. **ADR §4a, offener Befund:** Die Dateiprüfsumme belegt die Gleichung aus §4 nicht. Zusätzlich nachgeprüft:
   - `Object.freeze` verhindert weder `Set#add` noch `RegExp#compile`.
   - `compile` ersetzt das Muster, bevor der `TypeError` geworfen wird.
2. **Absicherung im Validator:**
   - tief eingefrorene Spezifikation und tief eingefrorenes Kompilat,
   - keine `Set`/`Map` und keine erreichbaren `RegExp` im Kompilat (Muster liegen in einer privaten `WeakMap`),
   - nur registrierte Kompilate werden angenommen (private `WeakSet`),
   - `digest` der wirksamen Regeln und `verifyCompiled`,
   - beim Laden erfasste Intrinsics; Kopf und Zeichensatz werden ohne `split`, `toLowerCase` oder Regex geprüft.
3. **Grenze:** Gegen Code im selben Prozess, der vor dem Laden läuft oder das Modul austauscht, schützt das nicht. Dafür ist die neue offene Entscheidung 10 (Isolationsgrenze) eingetragen.
4. **Reproduzierbare Inventur:**
   - Werkzeug: `research/invariants/inventory/collect.mjs` (`git archive` in ein Temp-Verzeichnis, Zählung im Speicher).
   - Ergebnis: `INVENTORY_ffa1337.json` (16 KB).
   - Zwei Läufe ergaben dieselbe `result_sha256` `7e5584aa…f5c`.
   - 6 430 265 Aufrufe; je Quelle 81, 13 und 6 verschiedene Kennungen.
   - Eine Statusänderung: `rrlp:governance.protected_list`.
   - Keine Kennung scheitert an den Schritten 1–4.
5. Die Inventur beantwortet Entscheidung 9 nicht; das ist im ADR vermerkt.

## Prüfungen

- `node --test schemas/invariants/invariants.test.mjs`: 23/23 bestanden, davon 6 neue Tests zum geladenen Zustand.
- Sieben Mutationen der Absicherung wurden je erkannt:
  - kein tiefes Einfrieren des Kompilats,
  - Guard aus,
  - Prüfung der Spezifikation aus,
  - `loadSpec` ohne tiefes Einfrieren,
  - `exec` live statt erfasst,
  - `charCodeAt` live statt erfasst,
  - `Set` statt Array.
- Inventur zweimal ausgeführt, Ergebnis identisch.
- Kein Modul und kein anderer Branch wurde verändert. `U_V0.2.json` ist unverändert.

## Dateien (SHA-256)

| Datei | SHA-256 |
|---|---|
| `decisions/ADR-0007_EPISTEMIC_HUMILITY_INVARIANTS.md` | `1bc7fd1ae6bb4c84571577ada97097f042509fff596bf0885f86356486b0736e` |
| `schemas/invariants/invariants.mjs` | `80a06df9208ed90e808d00c901c85860f3394b1c271ef5c6aa11b174dd4ed04f` |
| `schemas/invariants/invariants.test.mjs` | `85ada7618f64a46451d505af3d6fe53e0bf9ca0af42c3c7e123119a5683ae05c` |
| `schemas/invariants/U_V0.2.json` (unverändert) | `ed13aa9d1f6fbc5fff854c8059133d4dada9286cdcc56f322daec898b61ebc62` |
| `research/invariants/inventory/collect.mjs` | `c182bcc60165db65f117de09f8c3caed542120f878364c8fc55bea97464c31ea` |
| `research/invariants/inventory/INVENTORY_ffa1337.json` | `ff83e09f78af69fedf637b5fc4c20a8ae58e6e4996cdd64f4bc928ecc359c8fe` |

## Offene Blocker

- ADR §16, Entscheidungen 1–7, 9 und 10.
- 21 fehlschlagende Tests auf `ffa1337` außerhalb des Themas. Ihre Ursache ist nicht untersucht.

## Nächster zulässiger Schritt

Review von Revision 4. Eine Migration erfolgt nur nach eigener Freigabe, nach §11 Schritt 0 und nach Entscheidung 10.
