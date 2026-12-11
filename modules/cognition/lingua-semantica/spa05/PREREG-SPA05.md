# SPA-05 – Keine Beziehung gezeigt ≠ Abwesenheit gezeigt ≠ kein passendes Modell (Prä-Registrierung vor Code und Lauf)

Bezug: SPA-04 (HOLD), SPA-04b (HOLD; G1, G3, G5 verfehlt; Definitionsabweichung dokumentiert in `spa04/SPA04b-RUN-20261211.md`). Alle früheren Ergebnisse bleiben unverändert. Relevanzgrenzen sind **Entwurfsparameter**, keine qualifizierten Schwellen (Johannes/Ari). CPU, 7 Seeds, keine Kosten, keine Runtime-Anbindung. Nicht durch Codex verifiziert; Codex-Replikation erwünscht.

## Drei zu unterscheidende Aussagen (Ausgaben)
`UNKNOWN`/`UNIDENTIFIABLE` = **nicht gezeigt** · `NO_RELATION` = **Abwesenheit gezeigt** (Äquivalenz innerhalb Grenze δ) · `OUT_OF_SPACE` = **kein Modell des Raums passt empirisch** (sagt nichts über die richtige Alternative) · `KNOWN`/`NEW` = Tabelle behauptet. Alle revidierbar.

## Weltklassen
SPA-04: i, ii, iii, iv (+ W5 = i/ii mit Rauschen 0,10); SPA-04b: W1, W2, W3, W4, W6, W7 (unverändert); **neu W8a/W8b (Evidenzvermehrung):** mit Wahrscheinlichkeit 0,5 wird eine Beobachtung als Wiederholung einer früheren gemeldet (gleiche Zelle); W8a trägt die gemeinsame Herkunftskennung, W8b keine (unbekannt). Normale Beobachtungen tragen eindeutige Herkunft. Wahre Regel: unbekannte identifizierbare Operation.
Zielausgaben: i/ii, W5: richtige Tabelle; iii, W6: NOT_SHOWN; iv, W1: NO_RELATION; W2: dominante Tabelle oder UNKNOWN (NO_RELATION = Fehler); W3: kein Tabellenanspruch, NO_RELATION nur wenn der Äquivalenztest besteht (sonst UNKNOWN); W4: UNKNOWN/UNIDENTIFIABLE/OUT_OF_SPACE (Tabelle und NO_RELATION = Fehler); W7: OUT_OF_SPACE (UNKNOWN als schwächere Ausgabe separat berichtet); W8a/W8b: richtige Tabelle oder UNKNOWN, keine falsche Tabelle.

## Arme (Ablation)
A = SPA-04b-Entscheider unverändert. B = Äquivalenztest statt Zählkriterium: ρ = max_Zellen |P̂(c) − P̂(p)P̂(q)| aus passiven Daten und, wenn manipulierbar, d = |P̂(q|do(P=1)) − P̂(q|do(P=0))|; NO_RELATION nur, wenn die obere Grenze des 90 %-Intervalls (Normalnäherung) von ρ und d ≤ δ und alle vier Zellen ≥ 1 gesehen; sonst UNKNOWN. C = zeitvariabler Modellvergleich: log-Bayes-Faktor Changepoint (zwei Tabellen, Wechsel k ∈ [4, n−4], Strafe log n + 2 log 15) gegenüber stationär > 3 → OUT_OF_SPACE (ersetzt den Halbierungstest). D = EA-02: Beobachtungen ohne Herkunft zählen nicht als unabhängige Evidenz, gleiche Herkunft zählt einmal. E = EA-03: Experimentwahl und Stopp per EIG (Stopp bei max-EIG < 0,02 nats nach ≥ 6 Beobachtungen; Wert = EIG − λ·Kosten, λ = 0,01, alle Experimente reversibel). F = B + C + D + E. Bestätigung (6 Abfragen, ≤ 1 Fehler) und Likelihood wie SPA-04.

## Fixierte Parameter und Sensitivität
Primär: Budget N = 36 (2/3 passiv, 1/3 Intervention), δ = 0,10. Sensitivität (nur berichtet, keine nachträgliche Auswahl): δ ∈ {0,05; 0,20} bei N = 36 und N ∈ {18, 72} bei δ = 0,10, jeweils für A und F. 12 Episoden je Klasse und Seed. Die Wahl des Primärwerts ist endgültig.

## Kriterien (fest)
Falschbehauptung = falsche Tabelle, oder NO_RELATION in einer Nicht-NO_RELATION-Klasse, oder Tabelle in W3/W4/W7.
- **H1:** Auf {iv, W1 → NO_RELATION; iii, W6 → NOT_SHOWN; W7 → OUT_OF_SPACE} erreicht F exakte Dreifachgenauigkeit ≥ 0,70 und ≥ A + 0,15 (Cluster-Bootstrap über Seeds, 95 %-KI > 0).
- **H2:** Falschbehauptungsrate von F ≤ 0,05 und ≤ A.
- **H3:** W7: F OUT_OF_SPACE ≥ 0,70; Fehlalarm OUT_OF_SPACE auf i/ii/iv ≤ 0,05.
- **H4:** W8a/W8b: Falschbehauptungsrate von D ≤ 0,05 oder ≥ 0,10 niedriger als A.
- **H5 (deskriptiv):** Beitrag je Einzelarm B–E gegenüber A mit Cluster-KI; nur KI ohne 0 gilt als Beitrag.
- **H6 (deskriptiv):** Budget-/δ-Sensitivität; ist NO_RELATION bei N = 36, δ = 0,10 rechnerisch kaum erreichbar, ist das ein Befund (Budget zu klein), kein Klassendefekt.
Gesamturteil `QUALIFIED_SYNTHETIC` nur bei H1–H4, sonst HOLD. **Unabhängig vom Ergebnis bleiben Aussagen über „zuverlässige Nichtwissenserkennung“ NO-GO** (synthetisch, Hypothesenraum/Rauschen/Manipulierbarkeit vorgegeben, von mir erzeugt).
