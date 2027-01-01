# CourtPressGER-04 – Ergebnis (2026-12-12)
**Status: RESEARCH_ONLY_UNCLEARED, keine Qualifikation.** Datenlizenz ungeklaert (vorlaeufige, nicht-kommerzielle Forschungsnutzung auf Weisung von Johannes, keine Weitergabe; siehe `COURTPRESSGER-PASSPORT-20261212.md`). Entwicklungsnachweis, nicht von Codex reproduziert. Prereg `PREREG-COURTPRESS04-20261212.md` und Code vor Preprocessing committet (78e8dcb), Freeze-Manifest vor dem Testlauf (ea10313), Test einmalig (n = 1005). Gewichte nicht im Git (`nano-artifacts-courtpressger/models/`, Hashes im Manifest). Keine Texte in Reports.

## Daten
Vor Dedup train 4794 / val 747 / test 1051; entfernt wurden exakte Urteils-Duplikate (train 242, val 126, test 40), keine Beinahe-Duplikate (Jaccard >= 0,5). Nutzbar: Train-Stichprobe 1498, val 620, test 1005 (k = 5 Saetze, Orakel waehlt im Mittel 4,99).

## Testergebnis (ROUGE-1, 95 %-KI Bootstrap ueber Dokumente)
| Arm | R1 | R2 | RL |
|---|---|---|---|
| Lead-5 | 0,225 [0,217; 0,233] | 0,106 | 0,134 |
| Random-5 | 0,211 | 0,067 | 0,118 |
| TextRank-5 | 0,274 | 0,113 | 0,155 |
| PosOnly | 0,336 | 0,126 | 0,168 |
| CPBase | 0,337 | 0,127 | 0,167 |
| CPSem | 0,337 [0,331; 0,342] | 0,127 | 0,167 |
| Orakel | 0,436 | 0,241 | 0,252 |

Gepaarte Differenzen R1: CPSem − Lead-5 +0,111 [0,105; 0,117]; CPSem − TextRank-5 +0,062 [0,058; 0,067]; CPSem − PosOnly +0,0006 [−0,0013; 0,0024]; CPSem − CPBase +0,00005 [−0,0004; 0,0006].
Gates: G1, G2, G4, G5, G6, G7 bestanden, **G3 nicht bestanden** (gelerntes Modell nicht besser als Position/Laenge allein) → ALL_PASS = False. G7: Auswahl aus gecachten Merkmalen 0,1 ms/Dokument; Merkmalsberechnung (inkl. LS-Parse) nicht eingerechnet – G7 daher nur eingeschraenkt aussagekraeftig.

## Fakt / Inferenz / Hypothese
**Fakt.** (1) Gelernte Auswahl schlaegt Lead-5 und TextRank deutlich. (2) Sie schlaegt PosOnly nicht (KI schliesst 0 ein); Dev und Test stimmen ueberein. (3) LS-Merkmale tragen nichts bei (CPSem−CPBase ≈ 0). (4) LS parst nur 0,41 % der 174.163 Testsaetze (`not` 0,07 %). (5) Lead-5 ist fuer Pressemitteilungen eine schwache Basis (Anfang = Tenor/Rubrum; 99 % der Lead-Saetze im ersten Viertel; Bundesverfassungsgericht Lead 0,086). (6) Negationserhalt: Lead 0,50, gelernt 0,97, Orakel 0,96. (7) Orakel-Luecke gross (0,436 vs 0,337).
**Inferenz.** Der Gewinn stammt aus gelernter Positions-/Laengenverteilung (Pressemitteilungen fassen vor allem die Gruende, nicht den Anfang zusammen), nicht aus Inhaltsmerkmalen; die LS-Nulleffekt-Aussage gilt nur wegen der minimalen Abdeckung.
**Hypothese.** Ein Rollenparser mit relevanter Abdeckung deutscher Rechtssaetze koennte Inhaltsmerkmale liefern; das wuerde einen kontrollierten Vergleich (Orakel-Arm mit Gold-Strukturen) erfordern. Pairwise-/redundanzbewusste Auswahl und Abschnittserkennung (Tenor, Gruende) als naechste Hebel.

## Grenzen
Satzsegmentierung per Regel (Abkuerzungsliste), keine Stemming/Lemmatisierung; ROUGE-1-F auf Woertern; Referenzen sind Pressemitteilungen mit Boilerplate-Rest moeglich; Duplikate pro Gericht; nur 1498 Trainingsdokumente; Rechtslage der Daten ungeklaert. **LS-ROLE-01** ist im Repo nicht definiert (nur Abdeckung und Beitrag der LS-Merkmale gemessen).
