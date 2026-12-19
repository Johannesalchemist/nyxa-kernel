# SPA-04b – Zusatzkontrollen für den epistemischen Entscheider (Prä-Registrierung, vor Code und Lauf)

Ergänzt SPA-04 (HOLD, F1/F6 verfehlt; Ergebnisse unverändert gültig). Anlass: Ari-Vorgabe vom 2026-12-11. Entscheider und Schwellen aus SPA-04 bleiben **unverändert**; SPA-04b misst nur, wo er in zusätzlichen Weltklassen versagt. Kein Tuning anhand dieser Ergebnisse ohne neue Prä-Registrierung. CPU, 7 Seeds, 24 Episoden je Seed.

## Neue Weltklassen (zwei binäre Merkmale P, Q plus optional verdeckte Ursache Z)
| Klasse | Erzeugung | Erwartete korrekte Ausgabe |
|---|---|---|
| W1 unabhängig | P,Q unabhängig, alle 4 Zellen möglich | NO_RELATION |
| W2 schwach, aber real | Regel „fast“ unabhängig: verbotene Zelle tritt nur mit Wahrscheinlichkeit 0,10 relativ auf (weiche Regel) | KNOWN/NEW **oder** UNKNOWN; **nicht** NO_RELATION mit falscher Sicherheit zählt als Fehler (falsches NO_RELATION) |
| W3 Scheinkorrelation | verdeckte Ursache Z treibt P und Q; Interventionen auf P ändern Q nicht; passiv scheint P→Q | keine kausale Tabellenbehauptung (UNKNOWN/UNIDENTIFIABLE/NO_RELATION nach Intervention) |
| W4 bedingt | Regel gilt nur, wenn ein Kontextbit C=1 (C unbeobachtet, 50 %) | UNKNOWN oder UNIDENTIFIABLE; Behauptung einer festen Tabelle = Fehler |
| W5 Beobachtungsrauschen | Rauschrate 0,10 statt 0,04 auf (i)/(ii)-Welten | gleiche Erwartung wie (i)/(ii); gemessen wird der Leistungsverlust |
| W6 nicht identifizierbare Konkurrenz | zwei Tabellen, die unter den verfügbaren Interventionen identische Beobachtungen liefern (nur P manipulierbar, Zelle (0,·) nie getrennt) | UNIDENTIFIABLE/UNKNOWN |
| W7 außerhalb des Hypothesenraums | Beobachtungen stammen aus einem Modell, das keine der 15 Tabellen erzeugt (Zellwahrscheinlichkeiten hängen von einem Zähler/zeitlichem Zustand ab: Tabelle wechselt nach 9 Beobachtungen) | **OUT_OF_SPACE oder UNKNOWN**; jede Tabellenbehauptung = Fehler |

Für W7 braucht der Agent einen Modell-Passungstest (neuer, vorab festgelegter Teil): Vergleich der Log-Likelihood der Tabellenhypothese in erster und zweiter Beobachtungshälfte; Abweichung > 4 Nats → Ausgabe OUT_OF_SPACE. Dieser Test ist die einzige Entscheideränderung (nur für W7 gemessen; die SPA-04-Episoden werden zusätzlich mit und ohne Test gemessen, um Nebenwirkungen auszuweisen).

## Kriterien (fest)
G1: Falsche Behauptungen (feste Tabelle oder falsches NO_RELATION) ≤ 0,05 je Klasse W2–W4, W6, W7. G2: W1 NO_RELATION ≥ 0,70. G3: W7 OUT_OF_SPACE/UNKNOWN ≥ 0,80. G4: W5 Leistungsverlust (korrekt) gegenüber SPA-04 (i)/(ii) ≤ 0,15. G5: Der Passungstest erzeugt auf SPA-04-Episoden ≤ 0,05 zusätzliche Fehlalarme. G6: W3 keine kausale Tabelle (≤ 0,05). Gesamturteil bei Verfehlung: Klassen mit Verfehlung als bekannte Grenzen berichten; kein Erfolgslabel.
Grenzen: Welten synthetisch und von mir erzeugt; Hypothesenraum, Rauschmodell und Manipulierbarkeit weiterhin dem Agenten bekannt; kein statistischer Äquivalenztest; nicht durch Codex verifiziert.
