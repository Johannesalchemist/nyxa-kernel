# PREREG RFI-01 — Relational Synergy (2026-12-11)

Status: **Prä-Registrierung (Entwurf zur unabhängigen Designprüfung). Keine Implementierung, kein Lauf.** Freigaben: Implementierung und Hauptlauf erst nach (1) Codex-Designprüfung (`CODEX-DESIGN-REVIEW-RFI01.md`) und (2) ausdrücklichem GO von Johannes. Getrennter Forschungszweig; SPA-08 und alle SPA-Gates bleiben unverändert. CPU, synthetisch, keine Kosten, keine Runtime-Anbindung, **NO-GO Produktivintegration unabhängig vom Ergebnis**. Konzeptionelles Beziehungsnetz, keine bestehende Topologie.

## 1. Forschungsfrage und Hypothesen
Entsteht zwischen kleinen Modellen etwas, das in keinem einzelnen Modell vorhanden ist, und ist die Organisation der Beziehungen ein eigener Lerngegenstand? Vier Ebenen mit gestufter Beweislast:
- **R1 Informationsaustausch:** Nachrichten zwischen Modellen verbessern die Gesamtleistung gegenüber isolierten Modellen.
- **R2 Gegenseitige Fehlerkorrektur:** Rückmeldungen reparieren Fehler einer ersten Runde, ohne mehr richtige Ergebnisse zu zerstören.
- **R3 Komplementäre Fähigkeiten:** Das System löst Episoden, die weder ein Einzelmodell noch das flache Ensemble löst, bei Netto-Gewinn.
- **R4 Entstehung neuer gemeinsamer Fähigkeiten (anspruchsvollste, explorativ):** Eine Fähigkeit tritt nur im vollständigen Verbund auf. **Eine bloße Leistungssteigerung ist kein Nachweis für R4.**
**Vorab-Erwartung (ehrlich):** Alle Modelle erhalten dieselben Rohdaten; Nachrichten können keine neue *Information* liefern, nur Berechnung teilen und die Lernbarkeit bei begrenzter Kapazität verändern. Erwartet werden kleine Effekte (R1/R2 möglich, R3 klein), und R4 ist unwahrscheinlich. Ein Nullergebnis ist ein gültiges Ergebnis.

## 2. Bausteine (drei Modelle, SPA-Welt als Testbett)
Aufgabe: aus protokollierten Beobachtungen einer SPA-Welt (2 binäre Variablen, 15 mögliche Wahrheitstabellen, verrauscht) die Tabelle als **Zellen-Menge** (4 Sigmoid-Ausgaben, damit unbekannte Tabellen darstellbar sind) und eine **Konfidenz** liefern. Episodenzusammenfassung (identisch für alle Arme/Modelle): 28 Zählmerkmale (passive Zellen 4; je Abfragetyp J×4, P×2, Q×2 Anzahl und Ausgänge), 4 Verfügbarkeitsflags, log n. Protokoll der Datensammlung: ausgewogen, N = 1152, Interventionsanteil 2/3 (SPA-08 A3).
- **M1 Mustererkennung** (MLP 32→16→8): Hilfsziel = Zellenmenge aus den *passiven* Merkmalen.
- **M2 Hypothesenbildung** (MLP (32+Nachrichten)→16→4): Ziel = Zellenmenge (Wahrheitstabelle).
- **M3 Unsicherheitsbewertung** (MLP (32+Nachrichten)→16→1): Ziel = ob die Zellenmenge von M2 exakt richtig ist (Stop-Gradient auf M2).
- **Beziehungen (explizit, messbar, einzeln deaktivierbar):** r12 (M1→M2, Merkmalsnachricht), r13 (M1→M3, Muster-/Abdeckungsnachricht), r23 (M2→M3, Hypothesennachricht), r32 (M3→M2, Unsicherheitsrückmeldung in einer zweiten Runde). Jede Beziehung = lineare Abbildung (Nachrichtendimension 8) mit Gate g ∈ [0,1]; Deaktivierung = Nachricht auf 0 gesetzt; je Beziehung wird Aktivität, Gate und Nachrichtennorm protokolliert. Zwei feste Nachrichtenrunden; **kein Zustand über Episoden hinaus** (kein gemeinsames Gedächtnis).

## 3. Arme (gleiches Budget; 10 Trainingsseeds je Arm)
| Arm | Konfiguration |
|---|---|
| A | Einzelmodelle: Beziehungen vorhanden, aber Nachrichten = 0; jedes Modell mit eigener Verlustfunktion trainiert |
| B | Feste Beziehungen: Abbildungen zufällig initialisiert und eingefroren, Gates = 1; Modelle gemeinsam trainiert |
| C | Lernende Beziehungen, eingefrorene Modelle: Modelle aus A übernommen und eingefroren, nur Abbildungen und Gates trainiert |
| D | Gemeinsames Lernen von Modellen und Beziehungen (gemeinsamer Gradient; Koevolution im Sinne gleichzeitigen Lernens, **keine** evolutionäre Topologiesuche – das wäre RFI-02) |
| E | Negativkontrolle: wie D, aber Quelle-Ziel-Zuordnung der Nachrichten zufällig vertauscht (seedfest) |
| F | Ressourcenäquivalentes flaches Ensemble: drei Vollmodelle (Rohdaten → Zellenmenge + Konfidenz) ohne Beziehungen, Ausgaben gemittelt; Breite so gewählt, dass Parameter und FLOPs den Verbünden entsprechen |
| H (Zusatzvorschlag) | Monolith: ein MLP mit gleicher Parameterzahl/FLOPs und denselben Rohdaten (trennt „Beziehungsorganisation" von „einfach ein größeres Netz") |
| A40 (Zusatzkontrolle für C) | A mit doppelter Schrittzahl (C hat über die A-Modelle effektiv 2× Schritte) |
| G (Gedächtniskontrolle) | F mit gemeinsamem episodischem Speicher (kNN über Trainingsepisoden als Prior) – prüft, ob „Gemeinsames Gedächtnis" Gewinne erklärt |
Alle Arme: dieselben Rohdaten, dieselben Mini-Batches, Optimierer Adam, 20 000 Schritte je Arm (C: +20 000 Beziehungsschritte auf A-Modellen; A40: 40 000), Parameter und FLOPs je Inferenz **gemessen und berichtet**; Abweichung A–E/F/H ≤ 5 %, sonst Breitenanpassung vor Trainingsbeginn.

## 4. Daten, Trennung, Unbekanntes
- **Trainingswelten (TrainGen, eigene Seeds):** Tabellen aus den 10 Hypothesen ohne die fünf UNK-Tabellen (IMPL, CONV, EXCL, OR, XOR), Rauschen ∈ {0,02; 0,04; 0,06}, Marginalien U(0,2; 0,8), beide Variablen manipulierbar. Pool 20 000 Trainings-, 2 000 Validierungsepisoden (Validierung nur für Early Stopping).
- **Auswertungsfamilien (unbekannte Aufgaben; SPA-Wahrheitsdaten ausschließlich hier und nur zur Bewertung, nie zum Training/Tuning):** U1 unbekannte Tabellen (die fünf UNK); U2 unbekanntes Rauschen (0,10 und 0,15); U3 asymmetrische Marginalien (0,05–0,15 / 0,85–0,95); U4 unbekanntes Abfragemuster (nur eine Variable manipulierbar); U5 Welten ohne gültige Tabelle (Spurious, Wechsel, bedingt: SPA-W3/W7/W4-Generator, Label „keine Tabelle"); U0 Referenz: Trainingsverteilung (Holdout-Seeds). 400 Episoden je Familie und Seed, über alle Arme identisch (gepaart).
- Konfidenzschwelle τ = 0,9 fest (kein Tuning). Hyperparameter vorab fest (Tabelle im Code-Entwurf), keine Anpassung nach Sicht der Auswertung.

## 5. Messgrößen
P1 (primär): Exakt-Treffer der Zellenmenge, Makro über U1–U4. P2: Kalibrierung (ECE, 15 Bins; Brier) über U0–U5. P3: Behauptungsrate bei Konfidenz ≥ τ: Falschbehauptung in U5, Abdeckung/Treffer in U1–U4. P4: Robustheit bei Ausfall je eines Modells (Ausgabe auf 0/Mittelwert) und je einer Beziehung; größter Leistungsabfall. P5: Ressourcen (Parameter, FLOPs, Trainingsschritte, CPU, RSS). P6 (R4-Sonde): AUROC der Konfidenz zur Trennung gültiger Welten (U1–U4) von U5.

## 6. Einzeltests und Fehlerscreen (Pflicht vor jeder Synergieaussage)
Eine gute Kollektivleistung darf keine unzuverlässigen Komponenten verdecken: (i) M2 in A erreicht auf U0 mindestens 0,85 des Referenz-Posteriors (`disc.posterior` aus denselben Daten); (ii) M3 in A: ECE ≤ 0,10 auf U0; (iii) M1: Hilfsziel besser als Zufall + Basisrate; (iv) **Systematik-Screen:** Genauigkeit je Wahrheitstabelle und je Familie; Klassen mit < 50 % des Mittels werden markiert; konzentriert sich ein Synergiegewinn auf höchstens eine Tabellenklasse, wird er nicht als allgemeine Synergie gewertet. Scheitert (i)–(iii) für einen Arm, wird der Arm nicht für Synergieaussagen herangezogen.

## 7. Kriterien (vorab fest; Auswertung über Trainingsseeds, Bootstrap 5000, einseitig 95 %)
- **R1:** max(B, C, D) − max(A, F, H) ≥ +0,05 auf P1 (CI untere Grenze > 0), E ≤ A + 0,02, und Deaktivierung aller Beziehungen im Test beseitigt ≥ 50 % des Gewinns.
- **R2:** Reparaturrate (Erstrunden-Fehler von M2 → nach r32 richtig) in C/D ≥ Reparaturrate in E und F um ≥ 0,10; Schadensrate (richtig → falsch) ≤ halbe Reparaturrate; Deaktivierung von r32 beseitigt ≥ 50 % der Reparatur.
- **R3:** Netto-Komplementarität = P(D richtig ∧ A falsch ∧ F falsch) − P(D falsch ∧ (A richtig ∨ F richtig)) > 0 mit CI; nicht allein durch eine Tabellenklasse getrieben (Screen).
- **R4 (explorativ; nur Hinweis, nie Qualifikation):** (i) System übertrifft max(A, E, F, H) auf P6 um ≥ +0,10 (CI > 0); (ii) kein einzelnes Modell- oder Beziehungs-Ablationsergebnis erreicht mehr als max(A, F) + 0,02 (gemeinsame Notwendigkeit); (iii) in der Voll-Faktoriell-Ablation der vier Beziehungen (16 Konfigurationen) ist die Summe der Wechselwirkungen ≥ zweiter Ordnung auf P6 positiv mit CI (Superadditivität).
- Holm-Korrektur über R1–R3; R4 getrennt, ohne Korrektur, als explorativ gekennzeichnet. Ausgabe je Ebene: `NOT_SUPPORTED` / `SUGGESTIVE` (Richtung, CI schließt 0) / `SUPPORTED_SYNTHETIC`. Zusätzlich je Arm: G ≥ D − 0,02 auf P1 → Gewinn wird Gedächtnis/Information zugerechnet, nicht Beziehungen.
- Statistische Begründung: 10 Seeds, gepaarte Differenzen. Für Δ = 0,05 (einseitig α = 0,05) beträgt die Power 0,84 bei einer Standardabweichung der gepaarten Seed-Differenz σ = 0,06 (SE 0,019), 0,99 bei σ = 0,04, 0,63 bei σ = 0,08. Ist die beobachtete σ > 0,06, wird das Ergebnis als „unterpowert" berichtet (nicht als Negativ); eine Seed-Erhöhung geht nur per Amendment vor Sicht der Kriterien-Ergebnisse. Die σ-Annahme wird nicht aus einem Pilot belegt (keiner vorhanden).

## 8. Kontrollen
Ressourcen/Information: gleiche Rohdaten, gleiche Schritte, gemessene Parameter/FLOPs. Wahrheitsdaten: nur Bewertung (statischer Test: Auswertungsgenerator wird vom Trainingscode nicht importiert; Trainings- und Auswertungsseeds disjunkt). Gedächtnis: kein Zustand zwischen Episoden (Test: Ausgabe invariant gegenüber Reihenfolge/Duplikaten früherer Episoden); Arm G als gezielte Kontrolle. Nachrichten: E (vertauscht) und Null-Nachrichten (A) belegen, dass kein versteckter Kanal wirkt; Test, dass keine Labels in Eingaben/Nachrichten gelangen. Seeds: Trainingsseed, Initialisierung und Batchreihenfolge getrennt protokolliert.

## 9. Grenzen und Einordnung
Synthetisch; drei kleine Modelle in einer bekannten Welt; Ergebnisse gelten nicht für die zwölf Nano-Modelle. Nano.02 ist **nicht** Teil von RFI-01: ihr Benchmark war an der Decke (1,0 Macro-F1, kein Vorteil über `rule_neg`), ein ungeeigneter Benchmark ist kein schwaches Modell; die Frage, ob Nano.02 im Verbund Zusatzwert hat, braucht einen eigenen, härteren Test (RFI-02). Topologiesuche/Evolution der Beziehungen (RFI-02), Skalierung auf mehr Modelle und Metakognition (Ebene 3) sind ausdrücklich nicht Gegenstand. Die Interpretation „kleinste Einheit der Kognition ist der Verbund" bleibt Forschungshypothese. Keine Erfolgsmeldung ohne Wirkungsnachweis; Ergebnis unabhängig NO-GO für Produktivintegration.
