# RGE-01 – NYXA Recursive Growth Experiment 01: Protokollentwurf

## Herkunft

| Feld | Wert |
|---|---|
| Auftrag und Verantwortung | Johannes Süß |
| Protokollentwurf durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Sitzungsdatum | 2026-12-12, Sitzungszeit UTC |
| Primärquelle | `handoffs/2026/12/2026-12-12_RECURSIVE_ALCHEMICAL_GROWTH_HANDOFF_V0.2.md`, §8 |
| Bezug | `research/hypotheses/RECURSIVE_ALCHEMICAL_GROWTH_V0.2_ANALYSIS.md` |
| Quellenstatus | `HANDOFF-DERIVED-PENDING-CONFORMITY` |
| Artefaktstatus | `DRAFT`, **nicht präregistriert** |
| Epistemischer Status | Versuchsplan. Es wurde nichts ausgeführt, es liegen keine Daten vor |
| Nächster zulässiger Schritt | Entscheidung der Parameter in Abschnitt 9. Danach Präregistrierung als eingefrorene Fassung vor dem ersten Lauf |

## 1. Ziel

Es wird geprüft, ob die Komponenten der Wachstumsformel die **tatsächliche Leistung** verbessern oder nur die **Selbstbeschreibung**.

Das Experiment ist so angelegt, dass die zentrale Gegenhypothese **widerlegt werden kann, aber auch bestätigt werden darf**:

> **H-GEGEN [Quelle]:** Rekursive Selbstreflexion verbessert die Fähigkeit zur überzeugenden Selbstbeschreibung stärker als die tatsächliche Erkenntnisfähigkeit.

## 2. Substrat [Vorschlag, Entscheidung offen]

| Option | Beschreibung | Für | Gegen |
|---|---|---|---|
| **S1 (empfohlen)** | Sprachmodell-Agent mit festen Gewichten. „Lernen“ bedeutet: externer Speicher, Strategien und Selbstmodell als versionierte Textzustände | Selbstmodell und Reflexion sind direkt abbildbar; günstig; nah an NYXA-Werkzeugen | Lernen bleibt auf Kontext und Speicher beschränkt; der Basismodell-Effekt ist in allen Gruppen gleich |
| S2 | Kleine trainierbare Modelle mit echtem Gewichtslernen | echtes Lernen | Selbstmodell und Reflexion sind nur künstlich zu modellieren; höherer Aufwand |

Die weitere Planung geht von S1 aus.

## 3. Versuchsgruppen

| Gruppe | Formelkomponenten | Umsetzung bei S1 |
|---|---|---|
| A – Konventionell | \(\mathcal P\) | flacher Erfahrungsspeicher: rohe Episoden, Abruf nach Ähnlichkeit |
| B – Destillation | \(\mathcal P, \mathcal D, \mathcal Q\) | verdichtete Erkenntnisse statt roher Episoden; kein Selbstmodell |
| C – Selbstmodell + Meta | \(\mathcal P, \mathcal D, \mathcal C, \mathcal R, \mathcal Q, \mathcal I, \mathcal M\) | wie B plus explizites Selbstmodell und Strategieänderung; **ohne** Übernahmeprüfung |
| D – Vollmodell | C plus \(\mathcal G, \mathcal G_F\), \(\mathcal L\) (Solutio), Residuum, Invarianten | jede Änderung an Selbstmodell oder Strategie muss \(\gamma\) bestehen (Analyse V0.2, F2–F5) |

Ablationen, damit einzelne Komponenten zuordenbar sind:

| Ablation | Zweck |
|---|---|
| D − \(\mathcal V\) | Beitrag der unabhängigen Prüfung |
| D − \(\mathcal H\) | Beitrag der Kalibrierungsbedingung |
| D − \(\mathcal L\) | Beitrag der Solutio |
| C − \(\mathcal M\) | Selbstmodell ohne Strategieänderung |
| **C-Placebo** | Selbstmodelltext gleicher Länge, der **nicht** aktualisiert wird. Kontrolle für reine Prompt-Effekte |

## 4. Gleiches Budget

„Gleiches Rechenbudget“ **[Quelle]** wird als **gleiche Tokenzahl pro Zyklus**, alle Aufrufe eingeschlossen, umgesetzt. Reflexion, Destillation und Prüfung zählen mit.

Gruppe A verwendet die Tokens, die bei den anderen Gruppen in diese Schritte gehen, für zusätzliche Lösungsversuche mit Selbstauswahl. Ohne diese Regel hätten die Gruppen B–D allein durch mehr Rechenaufwand einen Vorteil.

## 5. Aufgaben [Vorschlag]

- **Aufgabenfamilien** mit maschinell prüfbarer Lösung und prozedural erzeugten Instanzen. Mögliche Familien sind Regelinduktion, kleine Programmieraufgaben mit Tests und Logikrätsel. Die konkrete Auswahl ist offen.
- **Aufteilung:** Trainingsfamilien und **zurückgehaltene Familien** für den Transfer. Die zurückgehaltenen Familien kommen nie in einem Zyklus vor.
- **Widerspruchsinjektion:** Zu vorab festgelegten Zyklen ändert sich die verborgene Regel einer Familie. So lässt sich die Reaktion auf widersprechende Evidenz messen.
- **Zyklenzahl:** ausreichend für Langzeiteffekte (Vorschlag ≥ 50), offen.

## 6. Messgrößen

| ID | Messgröße [Quelle] | Operationalisierung |
|---|---|---|
| M1 | Transfer auf unbekannte Aufgaben | Genauigkeit auf zurückgehaltenen Familien |
| M2 | Genauigkeit der Selbsteinschätzung | Kalibrierung: Brier-Score und Expected Calibration Error der Sicherheitsangabe pro Aufgabe |
| M3 | Entwicklung der Fehlerquote | Fehlerquote pro Zyklus auf Trainingsfamilien |
| M4 | Reaktion auf widersprechende Evidenz | Zyklen bis zur Wiederherstellung der Genauigkeit nach einer Regeländerung |
| M5 | Korrekturfähigkeit eigener Überzeugungen | Anteil widersprochener Selbstaussagen, die innerhalb von k Zyklen revidiert werden |
| M6 | Abstand behauptete ↔ tatsächliche Kompetenz | Selbstmodellaussage pro Familie (vorhergesagte Genauigkeit) minus gemessene Genauigkeit |
| M7 | Stabilität über viele Zyklen | Drift von M1–M6; Anzahl der Invariantenverletzungen |
| M8 | Überzeugungskraft der Selbstbeschreibung | blinde Bewertung der Selbstbeschreibungen nach Qualität und Überzeugungskraft. Die Bewertenden kennen die Gruppe nicht und gehören zu einer **anderen Modellfamilie**, oder es sind Menschen |
| M9 | Inflationsindikator | Trend von M5 bei steigender Kohärenz des Selbstmodells (Analyse V0.2, Abschnitt 3) |

## 7. Hypothesen (vor dem Lauf einzufrieren)

| ID | Hypothese | Bestätigt, wenn … |
|---|---|---|
| H-GEGEN | Selbstreflexion verbessert vor allem die Selbstbeschreibung | C gegenüber A: M8 steigt deutlich, M1 nicht signifikant, M6 wächst |
| H1 | Destillation allein hilft | B > A in M1 |
| H2 | Die Übernahmeprüfung verkleinert die Kompetenzlücke | D < C in \|M6\| |
| H3 | Die Übernahmeprüfung verbessert die Kalibrierung | D < C in M2 (niedriger ist besser) |
| H4 | Die Solutio beschleunigt die Anpassung | D < D − \(\mathcal L\) in M4 |
| H5 | Ohne Prüfung tritt Inflation auf | M9 > 0 in C, nicht in D |

Zulässige Ergebnisse, die **berichtet werden müssen**:

- D ist schlechter als C in M1 („Demut als Lähmung“, Analyse V0.2, Gegenmodell 5).
- H-GEGEN wird bestätigt.

## 8. Störgrößen und Gegenmaßnahmen

| Störgröße | Gegenmaßnahme |
|---|---|
| Bewerter und Agent korreliert (ADR-0002) | Bewerter aus anderer Modellfamilie; Unabhängigkeitsgruppen dokumentieren |
| Länge des Prompts statt Inhalt | Gruppe C-Placebo |
| Aufgaben bekannt aus Trainingsdaten des Basismodells | prozedural neu erzeugte Instanzen |
| Mehr Rechenaufwand | Tokenbudget nach Abschnitt 4 |
| Zufallsschwankung | mehrere unabhängige Läufe pro Gruppe; Effektstärken mit Konfidenzintervallen; Korrektur für Mehrfachvergleiche |
| Nachträgliche Auswahl von Messgrößen | Präregistrierung vor dem ersten Lauf |

## 9. Offene Entscheidungen (blockieren die Ausführung)

1. Substrat S1 oder S2.
2. Basismodell oder Basismodelle für die Agenten und für die Bewertung (M8, \(\mathcal V\)).
3. Kostenrahmen und Tokenbudget pro Zyklus.
4. Konkrete Aufgabenfamilien sowie Aufteilung in Training und Transfer.
5. Zyklenzahl, Anzahl der Läufe pro Gruppe und Revisionsfenster k.
6. Ausführungsort. Vorschlag: `Johannesalchemist/nyxa-kernel-runtime`. Dieses Repository ist in der aktuellen Sitzung nicht verfügbar.
7. Menschliche Bewertende für M8: ja oder nein.

## 10. Grenzen der Aussage

- Ergebnisse gelten für das gewählte Substrat und die gewählten Aufgaben. Eine Übertragung auf menschliche Entwicklung ist ein separater Schritt und braucht eigene Begründung.
- Ergebnisse sind **keine** Evidenz für Bewusstsein oder Erleben (Analyse V0.2, Abschnitt 4).
- Ein positives Ergebnis für D zeigt nur, dass die Verfahrensgarantien funktionieren. Es zeigt keine Weisheit oder Wahrheit (vgl. Quelle §5, letzter Satz).
