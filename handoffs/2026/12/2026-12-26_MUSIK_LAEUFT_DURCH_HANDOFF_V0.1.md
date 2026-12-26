# HANDOFF: Musik läuft durch V0.1

**Datum:** 2026-12-26, CET  
**Verantwortung:** Johannes Süß  
**Erzeugendes System:** Claude Code (Cloud-Session); Modell hier nicht angegeben  
**Branch:** `claude/tender-sagan-wz1soj`  
**Vorgänger:** `handoffs/2026/12/2026-12-26_ZWILLINGSWELT_HILARION_HANDOFF_V0.1.md`  
**Quellen:** Fehlermeldung von Johannes vom 2026-12-26: Die Musik beginnt nach dem Antippen und bricht nach wenigen Tönen ab  
**Artefaktstatus:** `DRAFT`  
**Epistemischer Status:** Messwerte aus dem Browser; die Ursache auf dem Gerät ist eine Vermutung  
**Quellenstatus:** `UNVERIFIED`  
**Reviewstatus:** `PENDING INDEPENDENT REVIEW`

## Dateien

| Datei | SHA-256 |
|---|---|
| `research/studien/NYXA_93_WESEN_IM_RAUM_V0.1.html` (geändert) | `07846ef701a81ef1c82e35b71e8d434276fdba82ee287901e5313606d6fb7ee4` |
| diese Datei | nicht selbst gehasht |

## Änderungen

- Töne, Flächen und Chor werden einmal vorgerechnet und dann abgespielt, statt laufend aus vielen Oszillatoren erzeugt.
- Wächter: Hält der Ton an oder verstummt er, wird er geweckt oder neu gestartet. Gelingt das nicht, erscheint ein Hinweis zum Antippen.
- Größerer Vorlauf bei der Planung der Töne.

## Prüfung und Reviewziel

Das Repository enthält keine Validatoren. Im Browser gemessen: Rechenlast des Klangs von rund 24 bis 30 auf rund 8 bis 11 Prozent eines Kerns; 45 Sekunden Musik ohne Lücke bei fünffach gebremster Leistung; Erholung nach Anhalten und nach Verstummen; Weltenwechsel ohne Skriptfehler.

## Offene Blocker

- Der Abbruch ließ sich hier nicht nachstellen. Ob er auf dem Gerät von Johannes behoben ist, ist `unverified`.
- Die Blocker des Vorgängers bestehen weiter.

Reviewziel und nächster Schritt: Hörprobe durch Johannes Süß. Kein Merge und kein Freeze beantragt.
