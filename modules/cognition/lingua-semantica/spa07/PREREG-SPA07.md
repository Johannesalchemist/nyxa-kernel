# PREREG SPA-07 — Vereinfachung: Stoppregel, Entscheidungsregel, Provenienz getrennt (2026-12-11)

Status: vorab registriert, **vor** jedem SPA-07-Lauf. CPU, synthetisch, keine Kosten, keine Runtime-Anbindung, nicht durch Codex verifiziert. SPA-06 bleibt unverändert dokumentiert (HOLD). Leitidee (Johannes): weniger Komplexität, mehr Erkenntnis – es wird nichts hinzugefügt, sondern vereinfacht.

## 0. Vorbefund aus SPA-06 (deskriptiv, aus den Rohdaten, vor SPA-07 erhoben)
Arm F (N = 1152, δ = 0,10) stoppt in W7 bei 89,3 % der Episoden (50/56) bei n ≤ 288, d. h. **vor oder an** der Wechselstelle (⌊1152/4⌋ = 288); Median 108. Über alle Klassen stoppt F in 87 % bei n ≤ 288. Arm A stoppt in W7 zu 100 % bei n ≤ 288 und meldet dennoch 26/56 `OUT_OF_SPACE`: diese Meldungen können nicht auf dem Wechsel beruhen (Fehlalarmrate in i/ii/iv 0,39). Die Hypothese „die Untersuchung endet, bevor die entscheidende Veränderung stattfindet" ist damit für F bestätigt; sie erklärt W7, nicht allein H7a.

## 1. Faktoren (getrennt untersucht)
- **S (Stopp):** Referenz = SPA-06-Stopp (Basis ≥2 je Zelle bzw. EIG < 0,02). Variante: **keine Frühstopps**, das Budget wird vollständig ausgeschöpft; Entscheidung am Budgetende.
- **E (Entscheidung):** Referenz = SPA-06-Arm-F-Regel (Äquivalenz oder Posterior ≥ 0,95 ohne FULL). Variante, einfacher: Schätze auf den Daten (i) passive Assoziation ρ̂ je Zellverteilung, (ii) Interventionseffekt d̂ je manipulierbarer Variable (≥ 3 je Wert zwingend), je mit 90 %-Konfidenzintervall. `NO_RELATION` nur, wenn alle oberen Grenzen ≤ δ und alle Effekte berechenbar. Eine Wahrheitstabelle (`NEW`/`KNOWN`) wird nur behauptet, wenn Posterior ≥ 0,95 **und** die Bestätigungsintervention besteht (wie SPA-06). Sonst `UNKNOWN` (Evidenz reicht nicht) bzw. `UNIDENTIFIABLE` (nicht manipulierbar). Kein Zellenzählen, keine Halbierungs-/Changepoint-Zusatzregeln.
- **P (Provenienz):** Referenz = keine (roh). Variante: Beobachtungen mit gleicher oder unbekannter Herkunft zählen **einmal** (EA-02: unbekannt ist nie unabhängig); gilt für Likelihood und Effektschätzung.
- **Wechselerkennung (nur E-Variante):** ein einziger Homogenitätstest: erste vs. zweite Hälfte der Beobachtungen, z-Test auf d̂ je Variable und χ² auf passive Zellverteilung, Bonferroni α = 0,01 gesamt; Ablehnung → `OUT_OF_SPACE`.

## 2. Arme
R (Referenz = SPA-06-F), S, E, P, SE, SEP (alle drei). A (SPA-06-Arm A) als Bezugsarm. Alle Arme auf identischen Trajektorien je Episode.

## 3. Welten, Budget, Stichprobe
Welten W1–W8 und Klassen i–iv wie SPA-05/06; W7-Wechsel bei ⌊N/4⌋. δ = 0,10 primär (Entwurfsparameter).
**Stichprobenbegründung (Teststärke vorab):** Effektmaß d, binär, gleich große Gruppen, wahres d = 0, Worst Case p = 0,5, einseitig α = 0,05 je Seite (90 %-Intervall), geforderte Power **90 %**: n je Gruppe = 0,5·((z₀,₉₅+z₀,₉₀)/δ)² = **428**. Bei einem Drittel Interventionen: N ≥ 2568. **Primär N = 2688** (896 Interventionen, 448 je Gruppe; analytische Power 0,911; für 80 % wären 310 je Gruppe nötig, nicht gewählt). Die Power gilt nur für wahres d = 0 gegen δ = 0,10; bei kleinem wahrem d > 0 (z. B. 0,05) sinkt sie deutlich (wird in `power.py` ausgewiesen) und `NO_RELATION` ist dann zu Recht seltener. Szenarien: 7 Seeds × 8 Episoden je Klasse = 56 je Klasse und Arm; Raten sind daher nur auf ca. ±0,12 genau, das wird mit Bootstrap-Intervallen berichtet.
Sensitivität (deskriptiv): N = 576 und N = 1152 für R, S, SEP (4 Episoden je Klasse und Seed).

## 4. Kriterien (vorab fest; keine nachträgliche Schwellenänderung)
- **K1 Stopp (S vs R):** F-3-Wege-Quote H1 steigt um ≥ +0,10 (Bootstrap-CI untere Grenze > 0) und Falschbehauptungsrate steigt höchstens um 0,02.
- **K2 Entscheidung (E vs R, auf Referenz-Stopp):** Falschbehauptungsrate ≤ 0,05 und nicht schlechter als R.
- **K3 Provenienz (P vs R):** Falschbehauptung in W8a und W8b je ≤ 0,05 (bei vollem Budget); kein Verlust > 0,02 in anderen Klassen.
- **K4 Gesamt (SEP):** (a) `NO_RELATION` in W1/iv ≥ 0,70; (b) `UNKNOWN`/`UNIDENTIFIABLE` in iii/W6 ≥ 0,70; (c) `OUT_OF_SPACE` in W7 ≥ 0,70 bei Fehlalarm in i/ii/iv ≤ 0,05; (d) Falschbehauptung gesamt ≤ 0,05; (e) `NO_RELATION` in W2/W4 ≤ 0,10.
- Gesamturteil `QUALIFIED_SYNTHETIC` nur bei K4 (a–e). Sonst HOLD. K1–K3 erlauben nur Aussagen zur jeweiligen Ursache (nicht zur Qualifikation).
- Interaktion: SE vs S und E getrennt ausweisen; ein Erfolg nur im Verbund SEP wird als solcher berichtet.

## 5. Deskriptiv (ohne Schwelle)
Beobachtungen bis Entscheidung, Anteil Budgetende, CPU-Zeit je Episode und Arm, Peak-RSS, Fehlklassifikations-Matrix je Klasse, Entscheidungsanteile `UNKNOWN` wegen Evidenzmangels.

## 6. Prüfung vor dem Lauf
Numerische Gleichwertigkeit der Schätzer mit einer unabhängigen Referenzrechnung (200 Zufallsfolgen, Randfälle: Nullhäufigkeiten, Konstantfolgen, nur-Intervention, Wechsel, Kopien) mit Toleranz 1e-9 und identischen Entscheidungen; bei Abweichung kein Lauf. Rechenmethode: exakt inkrementell, Reihenfolge der Beobachtungen bleibt erhalten.

## 7. Grenzen und NO-GO
Synthetisch, von mir erzeugt; Hypothesenraum, Rauschmodell und Manipulierbarkeit vorgegeben; ein Budget von ~2700 Beobachtungen ist für reale Experimente selten realistisch (Machbarkeitsgrenze). **NO-GO unabhängig vom Ergebnis:** Aussagen über zuverlässige Nichtwissenserkennung, Produktivintegration. Codex muss unabhängig reproduzieren (Mailbox-Übergabe noch gesperrt, nicht umgangen). JEV-RSI-01 ist ein getrennter Forschungsstrang; im Repository existiert dazu keine Spezifikation (Suche ohne Treffer), er wird hier nicht vorweggenommen.
