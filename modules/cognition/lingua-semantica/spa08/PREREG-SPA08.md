# PREREG SPA-08 — Ausgewogene Interventionen × Identifizierbarkeitsprüfung (2026-12-11)

Status: **vorab registriert, KEIN Hauptlauf freigegeben** (Freigabe nur nach Review der Definition in §3 und Gleichwertigkeitstests in §7). CPU, synthetisch, keine Kosten, keine Runtime-Anbindung, nicht durch Codex verifiziert. Bezug: SPA-07 (HOLD, unverändert). Auftrag laut Johannes/Ari (Mailbox-Meldung „versendet, QUEUED" ist eine weitergegebene Angabe, von mir nicht verifiziert).

## 0. Vorbefund über alle verfügbaren Rohdaten (deskriptiv, `diagnose_allocation_spa07.py`, vor SPA-08 erhoben)
Alle 728 SPA-07-Trajektorien (7 Seeds × 13 Klassen × 8 Episoden, N = 2688) wurden deterministisch regeneriert (keine neue Entscheidungsregel ausgewertet):
- Welten mit mindestens einer manipulierbaren Variable: 650 Episoden; Interventionseffekt d berechenbar (≥ 3 je Wert): 193 (30 %); ausgewogen (≥ 100 je Wert): 127 (20 %); Äquivalenztest bestanden: 50.
- **W1/iv, beide Variablen manipulierbar (53 Episoden): d in 0 von 53 berechenbar, Äquivalenztest 0 von 53, Median der kleinsten Gruppe 0.** Die gierige EIG-Wahl fragt dort nur gemeinsame Interventionen J.
- W1/iv, eine Achse (53): d berechenbar 30, ausgewogen 22, Äquivalenztest bestanden 16.
- W1/iv, keine Manipulation (6): `NO_RELATION` rein passiv möglich; in der E-Regel wird daraus `UNIDENTIFIABLE`.
Die frühere Diagnose (29 Episoden) ist damit über alle Rohdaten bestätigt und verschärft.

## 1. Fragestellung
Zwei mögliche Ursachen der verfehlten Kriterien in SPA-07: (B) **Datensammlung** fragt nicht die entscheidende Gegenbeobachtung (ungleiche Zuteilung), (C) **Entscheidung** behauptet Erkenntnis ohne Identifizierbarkeit (Posterior ≥ 0,95 genügt nicht). Faktoriell getrennt untersucht.

## 2. Arme (alle: Vollbudget bis n = N, Provenienzfilter, E-Regel aus SPA-07 inkl. Homogenitätstest, strikter Äquivalenztest)
| Arm | Interventionsauswahl | Identifizierbarkeit |
|---|---|---|
| A | EIG-gierig (wie SPA-07, aber Split 1/2, s. u.) | bisherige Regel (Posterior ≥ 0,95 + Bestätigung) |
| B | ausgewogen (§4) | bisherige Regel |
| C | EIG-gierig | Prüfung nach §3 |
| D | ausgewogen | Prüfung nach §3 |
| Z | Anker: SPA-07 SEP unverändert (Split 2/3, EIG, bisherige Regel) | – |

## 3. Formale Identifizierbarkeitsprüfung (nur aus protokollierten Daten und dem Hypothesenraum; **kein Zugriff auf Weltobjekt, Wahrheitstabelle, Marginalien oder Rauschrate des Simulators**)
Eingabe: Beobachtungsliste mit Herkunft (nach Provenienzfilter, eindeutige Herkunft), Menge der erlaubten Abfragetypen (aus der Schnittstelle: welche Variablen manipulierbar sind), Hypothesenraum HYP (15 Wahrheitstabellen), Modellkonstante η = 0,10 (wie bisher in `loglik`).
Abfragetypen: passiv c ∈ {4 Zellen}; J(c) (beide Variablen setzbar); P(v), Q(v). **Interventionstypen** U_int = J, P, Q. Passive Beobachtungen zählen **nicht** als entscheidende Evidenz, weil die Zellhäufigkeiten von unbekannten Marginalien abhängen (seltene Zellen sind passiv nicht von nicht vorhandenen unterscheidbar).
Vorhersageverteilung π_S(u) je Hypothese S und Typ u (bei leerem Zählzustand, normiert):
- J(c): Ausgang „machbar" mit Wkt 1−η falls c ∈ S, sonst η.
- P(v): al = {x ∈ S : x₀ = v}; Ausgang BLOCK mit Wkt 1−η falls al leer, sonst η/3; Ausgang y ∈ {0,1}: η/3 + [(v,y) ∈ S]·(1−η)/|al|. Q(v) analog. Normierung durch die Summe.
e(u) = Anzahl der protokollierten Beobachtungen vom Typ u.
**Λ(S\*,S′) = Σ_{u ∈ U_int} e(u) · KL(π_S\*(u) ‖ π_S′(u))** (erwarteter Log-Likelihood-Quotient zugunsten S\*, falls S\* zutrifft, gegeben die tatsächlich durchgeführten Abfragen).
**Zertifikat für eine Behauptung S\*** (NEW/KNOWN) — beide Bedingungen:
- (A) **Trennbarkeit:** min over S′ ≠ S\* von Λ(S\*,S′) ≥ ln 20 ≈ 3,0 (fest, nicht nachträglich änderbar).
- (B) **Stützung je Zelle:** für jede Zelle c ∈ S\*: in eindeutigen Beobachtungen ≥ 3-mal beobachtet (J = machbar bzw. als Ausgang einer Intervention auf c, passive Sichtung zählt für diesen Teil mit); für jede Zelle c ∉ S\*: Exposition E(c) = Anzahl Interventionen J(c), P(c₀), Q(c₁) ≥ 30 (bei bedingter Mindesthäufigkeit f_min = 0,10 wird eine vorhandene Zelle mit Wkt ≥ 0,96 gesehen).
Fällt das Zertifikat durch, lautet die Entscheidung **`UNIDENTIFIABLE`** (nicht `UNKNOWN`: „Evidenz reicht nicht, weil der Versuch die Frage nicht beantworten kann", getrennt von „noch nicht genug Daten"). `NO_RELATION` bleibt an den strikten Äquivalenztest gebunden (SPA-05/07, ≥ 3 je Wert, 90 %-Obergrenze ≤ δ). Posterior und Bestätigungsintervention bleiben zusätzliche Bedingungen, ersetzen aber das Zertifikat nicht.
**Erwartung vorab (Grenze):** Das Zertifikat sieht nur, ob die Abfragen die Hypothesen trennen können; es nimmt uniforme Zellhäufigkeiten innerhalb einer Intervention an. In Welten mit seltenen Zellen (W6: Q-Marginale ≈ 0,03) kann es daher Falschbehauptungen nur teilweise verhindern. Ob es das tut, ist Gegenstand des Versuchs; kein Ergebnis wird als „gelöst" gewertet, das K(b) unten verfehlt.

## 4. Ausgewogene Zuteilung (Arme B, D)
Interventionsanteil **1/2 von N** (statt 1/3; siehe §5). Zuteilung deterministisch in Quoten: in Welten mit beiden Variablen manipulierbar zuerst 24 Interventionen je J-Zelle (96, deckt Kontexte/bedingte Beziehungen ab), danach Rundlauf über P0, P1, Q0, Q1; bei einer manipulierbaren Variable Rundlauf über deren zwei Werte. Mindestgarantie je Gruppe ≥ ⌊Rest/4⌋ bzw. ⌊n_int/2⌋. Reihenfolge innerhalb eines Rundlaufs zufällig (seed-fest). Keine EIG-Berechnung nötig. Langfristig (nicht SPA-08): EIG-Auswahl innerhalb garantierter Mindestquoten.

## 5. Stichprobe und Power (neues Design, `power.py`, `power_calc.json`)
N = 2688 bleibt Vergleichsanker. Effektmaß d, binär, wahres d = 0, p = 0,5, einseitig α = 0,05 je Seite, δ = 0,10.
- Altes Design (SPA-07, 1/3 Interventionen = 896): bei zwei manipulierbaren Variablen 200 je Gruppe nach J-Quote, Power 0,64 je Achse (0,41 für beide Achsen gemeinsam); eine Achse 448 je Gruppe, Power 0,91. Obergrenze `NO_RELATION` in W1/iv (Welttypen 0,49 beide / 0,42 eine / 0,09 keine): **0,58**; das SPA-07-Kriterium (a) ≥ 0,70 war damit auch bei perfekter Allokation nicht erreichbar.
- Neues Design (1/2 Interventionen = 1344): 312 je Gruppe bei beiden (Power 0,80 je Achse, 0,65 gemeinsam), 672 bei einer (0,98). Obergrenze **0,727**. Der Interventionsanteil ist eine zusätzliche Änderung gegenüber SPA-07 (nötig, damit das Design die Power-Anforderung wenigstens für eine Achse 90 % und für zwei Achsen ~80 % je Achse erreicht); sie gilt für alle Arme A–D identisch. Arm Z hält den SPA-07-Anker.
- **Kriterium (a) wird deshalb vorab auf ≥ 0,55 gesetzt** (≈ 75 % der Obergrenze 0,727). Das ist eine bewusste, hier vor dem Lauf begründete Änderung gegenüber SPA-07 (0,70); SPA-06/07-Urteile bleiben unverändert. Johannes kann das vor Freigabe des Laufs ändern.
Episoden: 7 Seeds × 16 je Klasse = 112 je Klasse und Arm (Raten ca. ±0,09). Sensitivität N = 1152 (A, B, D; 8 je Klasse und Seed), deskriptiv.

## 6. Kriterien (fest)
- **M1 Allokation (B vs A):** (i) Anteil der Episoden mit manipulierbarer Variable und ≥ 100 je Wert in B und D ≥ 0,95 (Konstruktionsprüfung); (ii) NR in W1/iv steigt B vs A um ≥ +0,20 (Bootstrap-CI untere Grenze > 0).
- **M2 Identifizierbarkeit (C vs A):** Falschbehauptung gesamt sinkt um ≥ 0,03 (CI obere Grenze < 0), `UNKNOWN`/`UNIDENTIFIABLE` in iii/W6 steigt um ≥ +0,15 (CI untere Grenze > 0), OK-Makro sinkt höchstens um 0,02.
- **M3 Wechselwirkung:** D − B − C + A je Kennzahl, deskriptiv mit CI.
- **Gesamt (Arm D):** (a) NR W1/iv ≥ 0,55; (b) `UNKNOWN`/`UNIDENTIFIABLE` in iii/W6 ≥ 0,70; (c) `OUT_OF_SPACE` in W7 ≥ 0,70 bei Fehlalarm i/ii/iv ≤ 0,05; (d) Falschbehauptung gesamt ≤ 0,05; (e) NR in W2/W4 ≤ 0,10; (f) Falschbehauptung W8a und W8b je ≤ 0,05. `QUALIFIED_SYNTHETIC` nur bei D (a–f); sonst HOLD. Deskriptiv: Anteil `UNIDENTIFIABLE`, Beobachtungsbedarf, CPU, Speicher, Fehlklassifikationsmatrix, getrennt nach Welttyp (beide/eine/keine manipulierbar).

## 7. Prüfungen vor dem Lauf (Pflicht; bei Abweichung kein Lauf)
(1) Zertifikat (Λ, Stützung, Exposition) gegen unabhängig geschriebene numpy-Referenz auf 200 Zufalls-Zählkonfigurationen inkl. Randfälle (nur eine Zelle, alle Zellen, keine Interventionen, nur J, nur P), |Δ| < 1e-9 und identische Entscheidungen. (2) Allokationstest: Mindestgruppengrößen laut §4 per Konstruktion über alle Welttypen. (3) Orakelfreiheit: die Prüffunktion erhält nur (Beobachtungen, Herkunft, erlaubte Abfragetypen, HYP, η); statischer Test, dass kein Weltobjekt übergeben wird. (4) Bestehende Äquivalenzprüfungen (Likelihood 0 / EIG 1,9e-15, Homogenitätstest 0 Abweichungen) unverändert.

## 8. Grenzen und NO-GO
Synthetisch, von mir erzeugt; Hypothesenraum, Rauschmodell, Manipulierbarkeit vorgegeben; Protokollphasen (Passivphase zuerst, Interventionen im letzten Teil) bleiben, W7 wird deshalb nur über Passivdaten erkannt. Zwei Faktoren plus Interventionsanteil als zusätzliche Änderung (für alle Arme gleich, mit Anker Z). Das Zertifikat ist ein Entwurf (Schwellen ln 20, 3, 30, f_min 0,10 fest vorab gewählt, nicht kalibriert). **NO-GO unabhängig vom Ergebnis:** Aussagen über zuverlässige Nichtwissenserkennung, Produktivintegration. Codex-Reproduktion und unabhängiges Designreview stehen aus. JEV-RSI-01 bleibt eigener Strang; SPA-08 liefert ihm als Befund, dass ein Koordinator lernen muss, *welche Untersuchung* eine begründete Entscheidung ermöglicht, nicht nur welche Entscheidung richtig ist.

## Amendment A1 (2026-12-11, vor jedem Lauf; Anlass: methodische Hinweise von Johannes/Ari)
1. **Drei getrennte Zustände (ersetzt in §3 die Zeile „Fällt das Zertifikat durch → UNIDENTIFIABLE"):**
   - `UNIDENTIFIABLE` — *strukturell*, datenunabhängig: mit den über die Schnittstelle verfügbaren Interventionstypen (aus manP/manQ) gibt es mindestens eine Alternativhypothese S′, die für keinen verfügbaren Typ eine Vorhersage-KL ≥ κ = 0,05 nats je Beobachtung liefert. Ohne manipulierbare Variable gilt das für jede Hypothese, egal wie viele Daten vorliegen.
   - `INSUFFICIENT_COVERAGE` — strukturell trennbar, aber die **tatsächlich durchgeführten** Abfragen reichen nicht (Λ < ln 20, Zellstützung oder Absenznachweis fehlt). Das ist der Befund „die eigene Untersuchungsstrategie war unzureichend".
   - `UNKNOWN` — Zertifikat bestanden (Frage beantwortbar und ausreichend abgefragt), aber Posterior < 0,95 oder Bestätigung fehlgeschlagen: Evidenz reicht noch nicht.
   Die neue Prüfung (Arme C, D) wird auch bei Nicht-Behauptung auf die MAP-Hypothese angewandt, um `UNKNOWN` von `INSUFFICIENT_COVERAGE` zu trennen. Für Kennzahlen „Nicht-Behauptung" (iii/W6, W3, W4) zählen alle drei Zustände als korrekt (Nicht-Behauptung); die Aufteilung wird getrennt berichtet.
2. **Λ ist Design-Adäquanz, nicht Evidenz.** Λ(S\*,S′) hängt nur von den *Anzahlen* der durchgeführten Abfragetypen ab, nicht von deren Ausgängen (Test T9). Tatsächliche Evidenz ist der Posterior (≥ 0,95) und die Bestätigungsintervention; beide bleiben Pflicht.
3. **Absenznachweis ohne Willkür:** statt „≥ 30 Interventionen" gilt eine explizite Detektionsgarantie: eine in S\* fehlende Zelle c gilt nur dann als nachgewiesen abwesend, wenn die **Fehlwahrscheinlichkeit** einer tatsächlich vorhandenen Zelle mit bedingter Mindesthäufigkeit f_min höchstens 0,05 ist: Σ J(c)-Abfragen·(−ln η) + Σ (P(c₀)+Q(c₁))-Abfragen·(−ln(1−f_min)) ≥ −ln 0,05 (≈ 2,996). Bei f_min = 0,10 und ohne J sind das 29 Abfragen (28 reichen nicht). **Die Aussage gilt nur für Zellen mit Häufigkeit ≥ f_min**; seltenere Zellen sind ausdrücklich nicht abgedeckt und das wird so berichtet (Zertifikat „unter f_min = 0,10"). Sensitivität f_min ∈ {0,05; 0,10; 0,20}.
4. **Schwelle 0,55:** Obergrenze 0,727 wird zusätzlich durch **unabhängige Monte-Carlo-Simulation** des Äquivalenztests reproduziert (`ceiling_mc.py`, nicht aus der Hauptimplementierung abgeleitet) und für Codex zur Reproduktion bereitgestellt. Berichtet werden **beide** Schwellen (0,55 und die ursprüngliche 0,70) sowie alle Kriterien **je Weltklasse und je Seed**. Die Schwelle wird nach Sicht der Hauptergebnisse nicht verändert.
5. **Zusätzliche Vorab-Tests (T4–T10, `prerun_tests_spa08.py`):** (T4) strukturell nicht identifizierbar (keine Manipulation, beliebig viele Daten); (T5) strukturell identifizierbar, aber schlechte Abfragestrategie; (T6) seltene Zellen/asymmetrische Marginalien, Grenzfall 28 vs 29 Abfragen; (T7) hoher Posterior bei unzureichender Abdeckung; (T8) Sensitivität gegenüber Zertifikatsschwellen (ln 10/20/50, f_min, Stützung 3/5; strengere Parameter dürfen nie mehr zertifizieren); (T9) Λ unabhängig von Ausgängen; (T10) Obergrenzen-Reproduktion. Die numpy-Referenz (`ident_ref.py`) wird nur aus dieser Prereg-Spezifikation geschrieben (kein Import aus `ident.py`/`spa08_run.py`); sie ist vom selben Autor und daher **kein** unabhängiger Beleg — dafür ist die Codex-Prüfung (mathematische Gültigkeit des Zertifikats, Power-Rechnung, Trennung struktureller vs. Abdeckungsursache) nötig; das Prüfpaket `CODEX-REVIEW-PACKAGE-SPA08.md` wird bereitgestellt, der Versand an Codex bleibt wegen des gesperrten Mailbox-Schreibwegs offen (nicht umgangen).
6. **Hauptlauf bleibt HOLD**: `spa08_run.py` startet nur, wenn die Datei `GO_MAIN_SPA08` existiert (Schutz gegen versehentlichen Lauf).

## Amendment A2 (2026-12-11, nach den Vorab-Tests, vor jedem Hauptlauf)
**Befund T10: Die analytische Obergrenze 0,727 wird durch unabhängige Monte-Carlo-Simulation NICHT reproduziert.** Die analytische Rechnung nimmt eine bekannte Varianz an; der tatsächliche Test schätzt sie (SE aus p̂), das kostet Power (wie schon in SPA-06: analytisch 0,62, Monte-Carlo 0,29). Monte-Carlo (`ceiling_mc.py`, 20 000 Wiederholungen je Zelle):
| Design (N = 2688) | je Gruppe beide / eine Achse | Obergrenze NR W1/iv, Worst Case p = 0,5 | bei p ~ U(0,1; 0,9) | analytisch (Prereg §5) |
|---|---|---|---|---|
| SPA-07 (1/3 Interventionen) | 200 / 448 | 0,386 | 0,486 | 0,583 |
| **SPA-08 wie registriert (1/2)** | **312 / 672** | **0,577** | **0,687** | **0,727** |
| 2/3 Interventionen | 424 / 896 | 0,727 | 0,802 | – |
| 3/4 Interventionen | 480 / 1008 | 0,771 | 0,839 | – |
Konsequenzen: (1) Die von Johannes/Ari gestellte Bedingung für die Schwelle 0,55 (Obergrenze unabhängig reproduziert) ist **nicht erfüllt**. (2) Beim registrierten Design (1/2) wäre 0,55 bereits 95 % der Worst-Case- bzw. 80 % der realistischeren Obergrenze, d. h. praktisch nur mit nahezu idealer Allokation erreichbar. (3) Die in §5 genannten Obergrenzen 0,58 (SPA-07-Design) und 0,727 sind zu hoch angegeben; die SPA-07-Auswertung ändert das nicht (HOLD blieb), erklärt aber zusätzlich, warum NR dort so niedrig war.
**Nichts wird ohne Entscheidung geändert.** Es bleibt bei Design 1/2 und Schwelle 0,55, bis Johannes entscheidet. Entscheidungsoptionen: (A) 2/3 Interventionsanteil: Obergrenze 0,727/0,802, 0,55 ≈ 76 %/69 % davon (meine Empfehlung; die Schwelle behält ihre ursprüngliche Begründung „≈ 75 % der Obergrenze"); (B) Design 1/2 behalten und Schwelle auf ≈ 0,45 (≈ 78 % von 0,577); (C) unverändert lassen (hohes Risiko eines unerreichbaren Kriteriums). Unabhängig davon werden **beide** Schwellen (0,55 und 0,70) berichtet, jeweils je Weltklasse und Seed; nach Sicht der Hauptergebnisse wird nichts verändert.
**Vorab-Tests (`prerun_tests_result.json`):** T1–T9 bestanden (Referenz 200/200 identisch, Allokation per Konstruktion, Orakelfreiheit, strukturell nicht identifizierbar, schlechte Strategie → `INSUFFICIENT_COVERAGE`, Absenzgrenze 28/29 und 58/59 bei f_min 0,05, hoher Posterior bei unzureichender Abdeckung, Schwellen-Monotonie, Λ unabhängig von Ausgängen); **T10 nicht bestanden** (siehe oben). Hinweis zu T1/T2: beim ersten Durchlauf wichen T1 und T2 ab; Ursache waren Testfehler (T1: Zufallsdaten mit nicht verfügbaren Abfragetypen; T2: Zählung nur Nicht-BLOCK-Ausgänge statt gestellter Abfragen), nicht der Prüfcode; korrigiert und neu gelaufen, offen dokumentiert.
