# SPA-06 – Größeres Beobachtungsbudget für den Äquivalenztest (Prä-Registrierung vor Code und Lauf)

Bezug: SPA-05 (HOLD; Äquivalenztest bei δ = 0,10 und N ≤ 72 meldete nie `NO_RELATION`; `spa05/SPA05-RUN-20261211.md`). SPA-06 ändert **nur das Beobachtungsbudget** (und die dafür nötige Rechenmethode); Welten, Arme A–F, Ausgaben, Zielausgaben, Falschbehauptungs-Definition und Kriterien H1–H4 aus SPA-05 bleiben unverändert (inkl. Amendment A1, soweit nicht unten ersetzt). δ = 0,10 bleibt primär (Entwurfsparameter, nicht qualifiziert). CPU, 7 Seeds, keine Kosten, keine Runtime-Anbindung. Nicht durch Codex verifiziert.

## Vorab-Machbarkeitsrechnung (nicht ergebnisabhängig)
Die obere 90 %-Grenze von d (Interventionseffekt) ist bei wahrem d = 0 und p ≈ 0,5 ungefähr 1,645·√(0,5/n_je_Gruppe). Für ≤ 0,10 braucht es n_je_Gruppe ≳ 135; bei einem Drittel Interventionen also N ≳ 800. Für ρ (passiv) reichen etwa 70–100 passive Beobachtungen. **Erwartung vorab:** NO_RELATION ist ab N ≈ 1152 erreichbar; bei δ = 0,05 wäre N ≈ 4000+ nötig, das wird **nicht** gerechnet und ausdrücklich als „unerreichbar im Budget“ berichtet.

## Budgets und Umfang
Primär **N = 1152** (2/3 passiv = 768, 1/3 Intervention = 384). Sensitivität: N ∈ {144, 576}; δ ∈ {0,05; 0,20} bei N = 1152. Arme A, B, C, D, E, F; 13 Klassen; 8 Episoden je Klasse und Seed (primär), 4 je Klasse und Seed für die Sensitivitäten N = 144/576; 7 Seeds. Die Wahl des Primärwerts ist endgültig; kein nachträgliches Ausweichen auf ein „besser passendes“ N.

## Rechenmethode (Abweichung zu SPA-05, vorab dokumentiert)
Die Likelihood wird aus Zählstatistiken berechnet statt sequentiell (Dirichlet-Vorhersage ist für gleiche Zählungen reihenfolgeinvariant; Ausreißeranteil η = 0,10 je Beobachtung wie bisher). Vor dem Lauf wird die numerische Gleichwertigkeit gegen die sequentielle Implementierung auf ≥ 200 Zufalls-Beobachtungsfolgen (N ≤ 72) geprüft (Toleranz |Δ log-Likelihood| < 1e-9); schlägt der Test fehl, wird der Lauf nicht gestartet. EIG-Neuberechnung und Interventionswahl erfolgen in Blöcken von 12 Beobachtungen (innerhalb eines Blocks dieselbe Wahl). Der Changepoint-Faktor (Arm C) wird auf einem Raster von höchstens 40 Wechselpunkten berechnet. Stoppregeln aus SPA-05 A1 gelten unverändert, frühestens n = 6, Prüfung blockweise.

## Zusätzliche Kriterien (neu, fest)
Alle H1–H4 unverändert (Primär N = 1152, δ = 0,10). Zusätzlich:
- **H7a:** Arm B/F: `NO_RELATION` in W1/iv ≥ 0,70.
- **H7b:** `NO_RELATION` in W2 und W4 (reale, aber schwache bzw. bedingte Beziehung) ≤ 0,10 für F.
- **H7c (deskriptiv):** Beobachtungszahl bis zur Entscheidung; Anteil der Episoden, in denen das Budget nicht reicht (UNKNOWN wegen Budgetende).
Gesamturteil `QUALIFIED_SYNTHETIC` nur bei H1–H4 und H7a/b; sonst HOLD. **NO-GO bleibt unabhängig vom Ergebnis:** Aussagen über zuverlässige Nichtwissenserkennung, Produktivintegration. Grenzen: synthetisch, von mir erzeugt; Hypothesenraum, Rauschmodell, Manipulierbarkeit vorgegeben; ein Budget von ~1000 Beobachtungen ist für reale Experimente meist unrealistisch, das Ergebnis gilt nur als Machbarkeitsgrenze des Verfahrens.
