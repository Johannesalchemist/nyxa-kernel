# Nano.03/06/07/08/09 – Ergebnis der Entwicklungslaeufe (Entwicklungsnachweis, synthetisch, nicht von Codex reproduziert)

Prereg: `nano-dev/PREREG-NANO-SLOTS-DEV-20261211.md` (Commit 13d02ac, vor dem ersten Lauf). Code: `nano-dev/slots.py` + `nano-dev/lib/`. Evidenz: `nano-dev/evidence_nano{07,06,08,09,03}_20261211.json`. 3 Seeds, CPU 1 Thread, Peak-RSS 17-20 MiB je Slot, Training <= 4 s CPU. Gates mussten in allen Seeds gelten; nach dem Lauf wurde nichts veraendert.

**Zwei Dinge sind getrennt:** (a) Installations-Selbsttest der Artefakte (alle 5 bestanden, Build bytegleich reproduzierbar, 7-25 KiB), (b) Modellqualifikation. Nur (b) entscheidet ueber den Status.

| Slot | Status | Gates | Kernbefund |
|---|---|---|---|
| nano.03 Extraktiv | **DEV_QUALIFIED_SYNTHETIC** | G1-G3 ok | Positions-Holdout F1 0,85-0,88 vs Lead-k 0,0 / TextRank 0,74; ohne Positionsmerkmal gleich (kein Positions-Shortcut). Gold ist generatordefiniert (Zentralitaet+Zahl): TextRank liegt ebenfalls hoch; Realtext offen. |
| nano.06 Safety | NOT_QUALIFIED (Floor ok) | G1,G2 ok; G3 verfehlt | Regel-Floor: Recall 1,0, FPR 0, Monotonie 100 %. Modell hebt Obfuskations-Recall von 0,0 auf 0,83, ueberflaggt aber harmlose Beinahe-Treffer (FPR 0,38-0,67). Floor nutzbar, Modell nicht. |
| nano.07 Routing | NOT_QUALIFIED | G1,G2,G4 ok; G3 verfehlt | Tabelle ist total/deterministisch/widerspruchsfrei (5000 Fuzz). Auf irrefuehrenden Schluesselwoerter-Saetzen ist jede beantwortete Route falsch (Abdeckung auf Paraphrasen ~11 %). |
| nano.08 NER | NOT_QUALIFIED | G1,G2 ok; G3 verfehlt (Seed 2) | Ungesehene Namen F1 0,96-0,98 (Gazetteer ~0,68). Ungesehene Vorlagen 0,82 / 0,61 / 0,80: instabil. Kleinschreibung und Namen+Vorlagen neu: Floor (0,22-0,50). |
| nano.09 Relation | NOT_QUALIFIED | G1 ok; G2 verfehlt | Gepoolt Modell 0,35 vs Muster 0,60: Passiv 0,0, Negation 0,0, Ablenker 0,38. Der als Floor gedachte Test unbekannter Trigger liegt bei 1,0 (Modell) – Typpaar-Anteil im Generator (Typpaar allein 0,74 in-dist, Mehrheit 0,37; siehe `nano-dev/shortcut_audit_20261211.json`, korrigiert in NANO-COGNITION-02-ANALYSE). |

## Einschraenkungen
- Alle Daten sind vom selben Autor synthetisch erzeugt; Konventionen und Gold gehoeren dem Generator. Keine Realtext-/Produktivaussage.
- nano.09: Das Typpaar allein erklaert 0,74 in-dist; der In-Distribution-Wert 1,0 ist wenig aussagekraeftig (kein vollstaendiger Shortcut).
- nano.07/06 haben bewusst adversariale Anteile (Mehrfachintent, irrefuehrende Woerter, Beinahe-Treffer): Die Fehlschlaege sind dort gewollt sichtbar.
- Qualifikation (a) ersetzt keine Modellqualifikation; Produktion NO-GO fuer alle Artefakte.

## Registerstand (7 von 12 Slots mit ausfuehrbarem Dev-Artefakt)
nano.02, 03, 05, 06, 07, 08, 09. Davon `DEV_QUALIFIED_SYNTHETIC`: nano.03 (und das fruehere nano.05 mit dessen eigenem Status); alle anderen NOT_QUALIFIED mit dokumentierten Luecken und naechstem Schritt in `nano-slots-registry.json`.
