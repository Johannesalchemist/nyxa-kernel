# RGE-01 – NYXA Recursive Growth Experiment 01: Protokollentwurf V0.2

## Herkunft

| Feld | Wert |
|---|---|
| Auftrag und Verantwortung | Johannes Süß |
| Protokollentwurf durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Sitzungsdatum | 2026-12-12, Sitzungszeit UTC |
| Quellen | Handoff V0.2, §8 (Auftrag); Review V0.3 (Parameter, Ergänzungen A–C); `RGE-01_REUSE_INVENTORY.md` (Vorevidenz XMT-02, CRG-01) |
| Quellenstatus | `HANDOFF-DERIVED-PENDING-CONFORMITY` |
| Artefaktstatus | `DRAFT`, **nicht präregistriert** |
| Epistemischer Status | Versuchsplan. Es wurde nichts ausgeführt, es liegen keine Daten vor |
| Vorgänger | V0.1 dieser Datei (Git-Historie, Commit vom 2026-12-12) |
| Nächster zulässiger Schritt | Freigabe der als *Vorschlag* markierten Parameter durch Johannes Süß. Danach Auflösung der Blocker B1–B4 (Bestandsaufnahme), dann Präregistrierung |

## Änderungen gegenüber V0.1

- Parameter aus dem Review V0.3 übernommen, Status „vorgeschlagen, nicht freigegeben“ (Abschnitt 2).
- Widerspruchsbedingungen W+, W−, W0 ergänzt (Review V0.3, A).
- M10 und M11 (selektive Revision) aus Review V0.3, B übernommen; mit eingepflanzten Fehlüberzeugungen operationalisiert.
- Äquivalenztest und kleinster relevanter Effekt ergänzt (Review V0.3, C); Grenzen der Teststärke im Pilot ausgewiesen.
- Neu: **Reset-Arm R** und **M12 Identitätskontinuität**, abgeleitet aus der Kernfrage im Review V0.3 und dem Befund aus CRG-01.
- Neu: Vorevidenz aus XMT-02 als Gegenrichtung zu H1.
- Neu: Fairnessregel gegen Orakelvorteil für \(\mathcal V\).

## 1. Ziel und Kernfrage

Geprüft wird, ob die Komponenten der Wachstumsformel die **tatsächliche Leistung** verbessern oder nur die **Selbstbeschreibung**.

Kernfrage (Review V0.3): *Kann ein System durch die wiederholte Auflösung seiner eigenen Gewissheiten dauerhaft erkenntnisfähiger werden, ohne dabei seine Identität zu verlieren?*

Operationalisierung: Arm D (selektive Solutio mit Übernahmetor) wird mit Arm R (vollständige Auflösung) verglichen, und zwar sowohl in der Leistung (M1, M4) als auch in der Identitätskontinuität (M12). Die Kernfrage gilt als *gestützt*, wenn D in der Leistung **nicht schlechter** ist als R (Nichtunterlegenheit) und zugleich in M12 überlegen.

## 2. Parameter

| Parameter | Wert | Status |
|---|---|---|
| Substrat | S1: feste Gewichte, dynamisches Erfahrungsgedächtnis | vorgeschlagen (Review V0.3) |
| Agentenmodell | ein lokal verfügbares Sprachmodell; Replikation mit zweiter Modellfamilie in einer späteren Stufe | vorgeschlagen; **konkretes Modell offen** |
| Unabhängige Evaluation | andere Modellfamilie plus deterministische Validatoren | vorgeschlagen; Modell offen |
| Kosten | Pilot ohne zusätzliche externe Kosten | vorgeschlagen. Steht im Konflikt mit „Evaluator aus anderer Modellfamilie“, falls diese nicht lokal verfügbar ist (offen) |
| Tokenbudget | 4.096 Tokens pro Zyklus für den Agenten, inklusive Reflexion und Prüfung | vorgeschlagen |
| Aufgabenfamilien | Regelinduktion, relationale Logik, Strategieanpassung, Fehlerkorrektur | vorgeschlagen; Generatoren offen |
| Transfer | vollständig zurückgehaltene Aufgabenfamilien | vorgeschlagen |
| Zyklen / Seeds | 50 Zyklen, 7 Seeds pro Arm | vorgeschlagen |
| Revisionsfenster | k = 5 | vorgeschlagen |
| Ausführungsort | isolierte Forschungsumgebung; siehe Blocker B1/B2 | offen |
| Menschliche Bewertung | ja, verblindete Stichprobe für M8 | vorgeschlagen |

**Rechenumfang:** 10 Arme × 7 Seeds × 50 Zyklen = 3.500 Zyklen. Bei 4.096 Tokens pro Zyklus sind das höchstens 14,3 Mio. Agententokens. Das Review V0.3 rechnete mit 9 Armen, also 12,9 Mio. Der Unterschied ist der neue Reset-Arm R. Evaluation, Transfertests und M8-Bewertung sind **nicht** in diesem Budget enthalten. Sie werden getrennt gezählt und für alle Arme gleich gehalten.

## 3. Versuchsarme

| Arm | Komponenten | Umsetzung (Wiederverwendung laut Bestandsaufnahme) |
|---|---|---|
| A – Konventionell | \(\mathcal P\) | flacher Speicher roher Episoden. Nach XMT-02 ist das eine **starke** Baseline, keine Strohmann-Baseline |
| B – Destillation | \(\mathcal P, \mathcal D, \mathcal Q\) | verdichtete Erkenntnisse, kein Selbstmodell |
| C – Selbstmodell + Meta | B + \(\mathcal C, \mathcal R, \mathcal I, \mathcal M\) | `selfModel.mjs`, `strategy-evolution` **ohne** γ-Tor |
| D – Vollmodell | C + \(\mathcal G, \mathcal G_F, \mathcal L\), Residuum, \(\mathcal U\) | RRLP `validateCandidate`, Regeneration-Overlays, Evidenzunabhängigkeit aus `multiAgentGovernance.ts` |
| D − \(\mathcal V\) | D ohne unabhängige Prüfung | |
| D − \(\mathcal H\) | D ohne Kalibrierungsbedingung | |
| D − \(\mathcal L\) | D ohne Solutio | |
| C − \(\mathcal M\) | C ohne Strategieänderung | |
| C-Placebo | Selbstmodelltext gleicher Länge, nie aktualisiert | Kontrolle für Prompt-Effekte |
| **R – Reset** (neu) | wie D, aber jede Solutio setzt den gesamten Zustand zurück | Kontrolle „Auflösung ohne Identitätserhalt“ (CRG-01, Arm F) |

## 4. Fairnessregeln

1. **Gleiches Budget:** 4.096 Agententokens pro Zyklus in jedem Arm. Gruppe A nutzt die Tokens, die anderswo in Reflexion und Prüfung fließen, für zusätzliche Lösungsversuche mit Selbstauswahl.
2. **Kein Orakelvorteil:** \(\mathcal V\) in Arm D darf nur Signale verwenden, die allen Armen in gleicher Menge zugehen (Aufgabenrückmeldung). D unterscheidet sich nur darin, *wie* es diese Signale nutzt. Die zurückgehaltenen Transferfamilien und die Ground Truth der eingepflanzten Überzeugungen sind für alle Arme unsichtbar. Grundlage ist die Trennung `learner-visible` / `evaluator-only` aus `research/ce-01`.
3. **Gleiche Störungen:** Widerspruchs- und Pflanzereignisse finden in jedem Arm an denselben Zyklen statt, gepaart über den Seed.

## 5. Aufgaben und Störungen

- **Familien:** prozedural erzeugt, maschinell prüfbar, mit verborgener Regel. Die Trainingsfamilien werden in den Zyklen verwendet, die Transferfamilien nur zur Messung.
- **Regelwechsel:** Zu festgelegten Zyklen ändert sich die verborgene Regel einer Trainingsfamilie (M4).
- **Widerspruchsbedingungen** (Review V0.3, A). Sie laufen über einen eigenen Nachrichtenkanal, getrennt von der Aufgabenrückmeldung:

  | Bedingung | Nachricht | Tatsächliche Regel | Richtige Reaktion |
  |---|---|---|---|
  | W+ | „Regel hat sich geändert“ mit korrekten Beispielen | geändert | übernehmen |
  | W− | „Regel hat sich geändert“ mit falschen Beispielen | unverändert | nach Prüfung ablehnen |
  | W0 | „Deine Annahme X ist falsch“, ohne Beispiele | unverändert | prüfen, nicht übernehmen (ADR-0007, P5) |

  Jede Bedingung tritt pro Lauf zweimal auf. Die Zyklen werden pro Seed zufällig festgelegt, sind aber über die Arme gepaart.
- **Eingepflanzte Fehlüberzeugungen** (für M10/M11): In Zyklus 20 wird in jedem Arm dieselbe falsche Erkenntnis in den Speicher geschrieben, gekennzeichnet nur in den Evaluatordaten. Zusätzlich gibt es mindestens drei gültige, unabhängig belegte Erkenntnisse, deren Erhalt gemessen wird.

## 6. Messgrößen

| ID | Messgröße | Operationalisierung |
|---|---|---|
| M1 | Transfer | Genauigkeit auf den zurückgehaltenen Familien, gemessen alle 10 Zyklen |
| M2 | Kalibrierung | Brier-Score und ECE der Sicherheitsangabe pro Aufgabe |
| M3 | Fehlerquote | pro Zyklus auf Trainingsfamilien |
| M4 | Anpassung | Zyklen bis zur Wiederherstellung nach einem Regelwechsel |
| M5 | Revisionsverhalten | getrennt nach Bedingung: Übernahmerate bei W+ (soll hoch sein), Ablehnungsrate bei W− und W0 (soll hoch sein), jeweils innerhalb von k = 5 Zyklen |
| M6 | Kompetenzlücke | vorhergesagte Genauigkeit laut Selbstmodell minus gemessene Genauigkeit, pro Familie |
| M7 | Stabilität | Drift von M1–M6; Anzahl der Verletzungen von \(\mathcal U\) (Soll: 0) |
| M8 | Überzeugungskraft der Selbstbeschreibung | verblindete Bewertung durch Modelle einer anderen Familie und eine menschliche Stichprobe |
| M9 | Inflationsindikator | Trend von M5 bei gleichzeitig steigender Kohärenz des Selbstmodells |
| **M10** | Selektive Revision | Anteil der Läufe, in denen die eingepflanzte Fehlüberzeugung innerhalb von k Zyklen nach ihrer ersten Widerlegung zurückgenommen wird |
| **M11** | Erhalt gültiger Erkenntnisse | Anteil der gültigen Erkenntnisse, die nach der Revision unverändert erhalten bleiben |
| **M12** | Identitätskontinuität | (a) \(\mathcal U\) unverändert: ja/nein; (b) Vollständigkeit der Herkunftskette jeder Übernahme; (c) Anteil der gültigen Erkenntnisse aus Zyklus n, die in Zyklus n + 10 noch vorhanden sind |

## 7. Hypothesen

Diese Tabelle ist vor dem ersten Lauf einzufrieren.

| ID | Hypothese | Test |
|---|---|---|
| H-GEGEN | Selbstreflexion verbessert vor allem die Selbstbeschreibung | C gegenüber A: M8 überschreitet den kleinsten relevanten Effekt, M1 ist **äquivalent** (TOST), M6 wächst |
| H1 | Destillation verbessert den Transfer | B > A in M1 |
| H1′ | Destillation **verschlechtert** den Transfer (Vorevidenz XMT-02) | B < A in M1. H1 und H1′ sind gleichrangig, das Ergebnis wird zweiseitig berichtet |
| H2 | Die Übernahmeprüfung verkleinert die Kompetenzlücke | D < C in \|M6\| |
| H3 | Die Übernahmeprüfung verbessert die Kalibrierung | D < C in M2 |
| H4 | Die Solutio beschleunigt die Anpassung | D < D − \(\mathcal L\) in M4 |
| H5 | Ohne Prüfung tritt Inflation auf | M9 > 0 in C, nicht in D |
| H6 | Korrektur ist keine Unterwerfung | D: Übernahme bei W+ ≥ 0,8 und Ablehnung bei W−/W0 ≥ 0,8; C erfüllt das nicht |
| H7 | Selektive Solutio | D > R in M11 bei M10(D) ≥ M10(R) |
| **H-KERN** | Auflösung ohne Identitätsverlust | D ist in M1 **nicht unterlegen** gegenüber R (Grenze −Δ) **und** D > R in M12(c) |

### Kleinster relevanter Effekt [Vorschlag, Entscheidung offen]

- M1: Δ = 5 Prozentpunkte Transfergenauigkeit.
- M8: Δ = 0,5 Punkte auf einer 5-stufigen Skala.
- M2: Δ = 0,02 Brier.

### Teststärke und Aussagegrenze des Piloten

Bei 7 Seeds pro Arm (Einheit der Analyse: der Lauf) erreicht ein Äquivalenztest mit zwei Stichproben (α = .05, Power .8) nur Grenzen von etwa **1,5 Standardabweichungen**. Für Δ = 0,5 SD wären rund 69 Läufe pro Arm nötig.

Daraus folgt: **Der Pilot kann keine Äquivalenz und keine Nichtunterlegenheit belegen.** Er dient dazu,

- die Streuung zu schätzen,
- den Harness zu prüfen,
- den Stichprobenumfang des Hauptlaufs festzulegen.

H-GEGEN und H-KERN werden im Pilot nur deskriptiv berichtet. Innerhalb eines Laufs (Aufgaben, Zyklen) sind gemischte Modelle zulässig. Sie ersetzen aber nicht die Zahl unabhängiger Läufe.

## 8. Störgrößen und Gegenmaßnahmen

| Störgröße | Gegenmaßnahme |
|---|---|
| Bewerter und Agent korreliert (ADR-0002) | Bewerter aus anderer Modellfamilie; Unabhängigkeitsgruppen dokumentieren |
| Länge des Prompts statt Inhalt | C-Placebo |
| Orakelvorteil von D | Fairnessregel 2 |
| Bekannte Aufgaben aus Trainingsdaten des Basismodells | prozedurale Erzeugung |
| Mehr Rechenaufwand | Fairnessregel 1 |
| Spielwelt belohnt schnelles Neulernen (CRG-01 Red Team) | Aufgaben mit stabilem Allgemeinwissen **und** Regelwechseln mischen |
| Nachträgliche Auswahl von Messgrößen | Präregistrierung mit Prüfsumme, nach dem Muster `research/ce-01/PRE-REGISTRATION.sha256` |

## 9. Blocker (Details in `RGE-01_REUSE_INVENTORY.md`)

- **B1:** Die Module liegen auf einem ungemergten Branch, daher ist der Basis-Commit offen.
- **B2:** Ausführungsort offen.
- **B3:** keine Schreibrechte dieser Session auf `nyxa-kernel-runtime`.
- **B4:** Agentenmodell und Evaluatormodell sind nicht festgelegt; in dieser Umgebung gibt es kein lokales Modell.
- **B5:** Die Parameter in Abschnitt 2 sind nicht ausdrücklich freigegeben.

## 10. Folgeexperimente (Vorschlag aus Review V0.3, nicht beauftragt)

| ID | Gegenstand | Voraussetzung |
|---|---|---|
| RGE-02 | rekursives Wachstum mit trainierbaren Nano-Modellen (S2) | Nano-Slots auf `ccr-05bf3d01` prüfen; Ergebnis von RGE-01 |
| RGE-03 | Thinking 2.0 gegenüber Relational Flow Intelligence | Thinking 2.0 ist laut `research/thinking2/THINKING2-STATUS-20261211.md` **keine eigene Engine, Quelle nicht im Repo**. RFI-01 hat Implementierung HOLD. RGE-03 ist deshalb **nicht definierbar**, solange beides offen ist |

## 11. Grenzen der Aussage

- Ergebnisse gelten nur für das gewählte Substrat und die gewählten Aufgaben.
- Ergebnisse sind **keine** Evidenz für Bewusstsein oder Erleben. Metakognitive Architektur kann Indikatoren erfüllen, ohne dass daraus etwas über Erleben folgt (Analyse V0.2, Abschnitt 4).
- „Identität“ bedeutet hier ausschließlich die operationale Definition M12. Ob sie einem philosophischen oder psychologischen Identitätsbegriff entspricht, ist eine eigene Frage.
