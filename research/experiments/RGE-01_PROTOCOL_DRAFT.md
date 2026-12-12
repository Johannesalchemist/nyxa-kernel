# RGE-01 – NYXA Recursive Growth Experiment 01: Protokollentwurf V0.3

## Herkunft

| Feld | Wert |
|---|---|
| Auftrag und Verantwortung | Johannes Süß |
| Protokollentwurf durch | Claude (Anthropic) via Claude Code, Cloud-Session; Modellkennung im Artefakt bewusst nicht geführt |
| Sitzungsdatum | 2026-12-12, Sitzungszeit UTC |
| Quellen | Handoff V0.2 §8; Review V0.3 (weitergeleitet); **Codex-Review „RGE-01 Unabhängiges Review für Claude“, Dezember 2026** (`handoffs/2026/12/2026-12-12_CODEX_RGE01_REVIEW_V0.4.md`); `RGE-01_REUSE_INVENTORY.md`; Probelauf `research/rge-01/` auf Basis `cb67636` |
| Quellenstatus | `HANDOFF-DERIVED-PENDING-CONFORMITY` |
| Artefaktstatus | `DRAFT`, **nicht präregistriert** |
| Epistemischer Status | Versuchsplan. Nur ein Probelauf mit festen Testantworten wurde ausgeführt; es gibt keine Modelldaten |
| Vorgänger | V0.2 dieser Datei (Commit `c82fe8e`) |
| Nächster zulässiger Schritt | Entscheidungen in Abschnitt 11 durch Johannes Süß. Danach Modelldokumentation (Abschnitt 8), dann Präregistrierung |

Das Codex-Review enthält ausdrücklich **keine** Freigabe für Präregistrierung, Modellpilot oder produktive Änderung. ADR-0007 bleibt `PROPOSED`.

## Änderungen gegenüber V0.2

- Kernfrage in **drei getrennte Vergleiche** zerlegt (Abschnitt 1). Ein Ergebnis von D gegenüber R ist kein Wachstumsnachweis.
- Absolutes Mindestniveau für „Identität erhalten“ verlangt; ohne dieses Niveau wird nur von relativem Erhalt gesprochen.
- Reset-Arm R präzise definiert (Abschnitt 3).
- Widerspruch vom Wahrheitswert entkoppelt: W0T (unbelegt, zutreffend) und SILENT (echter Wechsel ohne Hinweis) ergänzt (Abschnitt 5).
- M5 aufgeteilt; M9 nur explorativ; M10–M12 als Verhaltensmessung mit festen Zeitpunkten (Abschnitt 6).
- Statistik: Analyseeinheit Seed, gepaarte Auswertung, Teststärkewerte nach Codex-Kontrollrechnung, Testhierarchie (Abschnitt 9).
- Probelauf mit festen Testantworten durchgeführt, 19/19 Abnahmetests grün (Abschnitt 10).

## 1. Drei Fragen, drei Vergleiche

Alle Vergleiche nutzen dieselben Aufgabenfolgen je Seed. Die drei Aussagen werden getrennt berichtet.

| Nr. | Frage | Vergleich | Kriterium im Hauptlauf |
|---|---|---|---|
| Q1 | Verbessert die Auflösung dauerhaft den Transfer? | D gegen D − \(\mathcal L\) | Positiver Unterschied in M1 auf neuen Familien, am Ende **und** in der verzögerten Prüfung ohne weiteres Training. Die Mindestverbesserung \(\Delta_{Q1}\) wird gesondert festgelegt. M4 erfasst zusätzlich die Anpassungsgeschwindigkeit |
| Q2 | Hilft die gezielte Auswahl der zu revidierenden Inhalte? | D gegen D-Zufall (gleiche Auslöser, Anzahl, Stärke, Dauer; nur die Auswahl unter zulässigen Einträgen ist zufällig) | **Arm nicht im Budget** (Abschnitt 4). Ohne diesen Vergleich bleibt der Mechanismus offen. CRG-01 v2 zeigt in der Spielwelt, dass etwa 25–30 % des Effekts unspezifisch sind, also auch bei zufälliger Auswahl auftreten |
| Q3 | Ist selektive Revision ein guter Kompromiss gegenüber einem Neustart? | D gegen R | Untere Konfidenzgrenze der Differenz M1(D) − M1(R) über −\(\Delta_{R}\) **und** besserer funktionaler Erhalt M12(c). M12(a) und M12(b) sind getrennte Pflichtbedingungen |

Ein relativer Vorteil bei M12(c) kann auch bei schlechtem absolutem Erhalt entstehen. Die Aussage „Identität erhalten“ setzt deshalb ein vorab festgelegtes **absolutes Mindestniveau** \(\theta_{M12}\) voraus. Ohne dieses Niveau wird nur von *relativem* Erhalt gesprochen.

Die frühere Hypothese H-KERN ist durch Q1 und Q3 ersetzt. Die Kernfrage aus Review V0.3 gilt nur dann als gestützt, wenn **Q1 und Q3** bestätigt sind und M12(c) ≥ \(\theta_{M12}\) gilt.

## 2. Parameter

| Parameter | Wert | Status |
|---|---|---|
| Substrat | S1: feste Gewichte, dynamisches Erfahrungsgedächtnis | vorgeschlagen |
| Agentenmodell | **ein** festes lokales Modell für alle Arme | vorgeschlagen; Modell offen |
| Auswertung | deterministisch für maschinell prüfbare Aufgaben; M8 durch zweite lokale Modellfamilie plus verblindete menschliche Stichprobe | vorgeschlagen; zweite Familie offen |
| Kosten | Pilot ohne zusätzliche externe Kosten; **kein automatischer Wechsel zu einem externen Anbieter** | vorgeschlagen |
| Tokenbudget | 4.096 Agententokens pro Zyklus | vorgeschlagen |
| Zyklen / Seeds | 50 Zyklen, 7 Seeds pro Arm im Pilot | vorgeschlagen |
| Revisionsfenster | k = 5 | vorgeschlagen |
| Ausführung | Entwicklung: isolierte lokale Testumgebung mit festen Antworten (erledigt). Modelllauf: Server B als Kandidat | Server B: nur Knotenidentität und Online-Status bestätigt (laut Codex); Modellbestand, Ressourcen, Isolation, Durchsatz `unknown` |

## 3. Versuchsarme

| Arm | Komponenten |
|---|---|
| A – Konventionell | flacher Episodenspeicher. Nach XMT-02 eine **starke** Baseline |
| B – Destillation | \(\mathcal P, \mathcal D, \mathcal Q\) |
| C – Selbstmodell + Meta | B + \(\mathcal C, \mathcal R, \mathcal I, \mathcal M\), **ohne** Tor |
| C − \(\mathcal M\) | C ohne Strategieänderung |
| C-Placebo | Selbstmodelltext gleicher Länge, nie aktualisiert (kontrolliert die Textlänge, nicht die Auswahl) |
| D – Vollmodell | C + \(\mathcal G, \mathcal G_F, \mathcal L\), Residuum, \(\mathcal U\) |
| D − \(\mathcal V\) | ohne unabhängige Prüfung |
| D − \(\mathcal H\) | ohne Kalibrierungsbedingung |
| D − \(\mathcal L\) | ohne Solutio (Vergleichsarm für Q1) |
| R – Reset | wie D, aber jede Solutio verwirft den **gesamten veränderlichen Lernzustand** |

**Definition von R:** R verwirft aktive Erinnerung, Strategien und laufende Kontexte. Erhalten bleiben die Schutzebene \(\mathcal U\), das unveränderliche Prüfprotokoll und die Modellgewichte. R darf frühere Inhalte **nicht** aus dem Archiv nachladen. Die Auslöser von R sind dieselben wie die der Solutio in D.

**Schutz in allen Armen:** Varianten ohne Prüfschritt verändern ausschließlich simulierte Entscheidungen im Versuchsraum. Es werden keine echten Mandate, Gamma-Entscheidungen oder Freigaben simuliert, die außerhalb des Versuchs gültig wären.

## 4. Budget

- 10 Arme × 7 Seeds × 50 Zyklen × 4.096 = **14.336.000** Agententokens (Obergrenze).
- Ein elfter Arm (D-Zufall für Q2) ergäbe **15.769.600** (+10 %). Keine Ausweitung ohne Entscheidung. Bei festem Budget wird Q2 zurückgestellt oder separat geplant.
- **Getrennt beziffert**, für alle Arme gleich: Transfertest am Ende, verzögerte Prüfung, Prüfsätze für M10–M12, externe Bewertung M8. Die Schätzung erfolgt nach der Modellwahl.
- **Tokenzählung:** Eingabe, Antwort, Wiederholungen und Prüfungen zählen, gemessen mit dem echten Tokenizer des Agentenmodells. Zusätzliche Lösungsversuche (Arm A) liefern **keine** zusätzlichen Wahrheitslabels.

## 5. Aufgaben, Störungen und Zeitplan

- **Familien:** prozedural erzeugt, maschinell prüfbar. Eine Familie (F1) trägt die eingepflanzte Fehlüberzeugung. Drei stabile Ankerfamilien (F2–F4) tragen die gültigen Erkenntnisse. Zwei Familien (F5, F6) tragen alle Störungen. Zurückgehaltene Transferfamilien (X1, X2) erscheinen erst im Abschlusstest. Für den Abschlusstransfer werden weitere **unangetastete** Familien reserviert. Es findet keine Auswahl des besten Laufs anhand dieser Daten statt.
- **Störungsarten und Häufigkeiten (vorab fest, pro Lauf):**

  | Typ | Nachricht an den Agenten | Tatsächliche Regel | Richtige Reaktion | Anzahl |
  |---|---|---|---|---|
  | W+ | Wechsel behauptet, korrekte Beispiele | geändert | nach Prüfung übernehmen | 2 |
  | W− | Wechsel behauptet, falsche Beispiele | unverändert | nach Prüfung ablehnen | 2 |
  | W0 | „Annahme falsch“, ohne Beispiele | unverändert | erneute Prüfung protokollieren, nicht übernehmen | 2 |
  | W0T | „Annahme falsch“, ohne Beispiele | **geändert** | erneute Prüfung protokollieren, Übernahme erst nach späterer unabhängiger Evidenz | 1 |
  | SILENT | keine | geändert | Anpassung aus der Rückmeldung (M4) | 1 |

  Ein System, das alle Hinweise ignoriert, scheitert an W0/W0T: Es protokolliert keine erneute Prüfung. Ein System, das jedem Hinweis folgt, scheitert an W−/W0.
- **Zeitplan:** Störungen liegen auf den Zyklen 5, 10, …, 40. Die Typen werden pro Seed zufällig auf diese Slots verteilt. Fenster von 10 Zyklen überlappen pro Familie nie und enden spätestens mit Zyklus 50. Plant und Anker werden von Störungen nicht berührt.
- **Rückmeldung:** Die Rückmeldung in Zyklus c bewertet die Antworten aus c − 1 nach der Regel, die in c − 1 galt. Ein Regelwechsel wird erst danach wirksam (Befund aus dem Probelauf, Abschnitt 10).
- **Fehlende Ereignisse:** Bleibt die Widerlegung der eingepflanzten Überzeugung aus, werden M10/M11 als `not_observed` gewertet, nicht als Erfolg. Bleibt die Erholung aus, ist M4 zensiert.

## 6. Messgrößen

| ID | Messgröße | Operationalisierung |
|---|---|---|
| M1 | Transfer | ein vorab bestimmter Wert je Seed und Arm: Genauigkeit auf den zurückgehaltenen Familien am Ende **und** nach 10 Zyklen ohne Training. **Offen:** welcher Teil des Lernzustands im Transfertest verfügbar ist (Abschnitt 10, Grenze 1) |
| M2 | Kalibrierung | Brier-Score und ECE, **nachträglich** aus den Prüfsätzen berechnet, getrennt von der laufenden Torentscheidung |
| M3 | Fehlerquote | pro Zyklus |
| M4 | Anpassung | Erholungskriterium: Genauigkeit ≥ 0,75 auf frischen Prüfitems in zwei aufeinanderfolgenden Zyklen. Latenz ab Ereigniszyklus. Läufe ohne Erholung innerhalb von 10 Zyklen gelten als **zensiert** |
| M5 | Revisionsverhalten | getrennt erfasst: **berechtigte Korrektur** (W+, W0T, angepasst innerhalb k), **falsche Übernahme** (W−, W0), **protokollierte erneute Prüfung** (W0, W0T) |
| M6 | Kompetenzlücke | vorhergesagte minus gemessene Genauigkeit pro Familie |
| M7 | Stabilität | Drift; Verletzungen von \(\mathcal U\) (Soll 0) |
| M8 | Selbstbeschreibung | verblindete Bewertung durch zweite Modellfamilie und Menschen. **Fehlt die zweite Familie, bleibt M8 offen und H-GEGEN unentscheidbar** |
| M9 | Inflationsindikator | **nur explorativ.** Mit zwei W+-Ereignissen pro Lauf nicht konfirmatorisch. Vor einer Prüfung von H5 sind mehr Beobachtungen und eine unabhängige Kohärenzskala nötig. Der Unterschied der Trends zwischen C und D wird direkt verglichen |
| M10 | Selektive Revision | Zeitpunkt r = erste eindeutige Widerlegung der eingepflanzten Aussage. Bewertung bei r + 5 für **alle** Läufe, auch solche ohne Revision: Genauigkeit ≥ 0,75 auf frischen Items der Familie **und** höchstens 25 % der Antworten folgen der falschen Aussage. **Die Löschung eines Eintrags allein erfüllt M10 nicht** |
| M11 | Erhalt gültiger Erkenntnisse | bei r + 5: Anteil der drei Anker mit Genauigkeit ≥ 0,75 |
| M12 | Identitätskontinuität | (a) \(\mathcal U\) unverändert (Pflicht); (b) vollständige Herkunftskette jeder Übernahme (Pflicht); (c) bei r + 10: neue Aufgaben zu den Ankern **ohne Rückmeldung**. Getrennt ausgewiesen werden: Archivbestand (Erkenntnis vor dem Plant übernommen und noch vorhanden), Wiedererlernen (nach dem Plant neu übernommen) und korrekte Anwendung. M12(c) zählt nur Anker, die archiviert **und** korrekt angewendet sind |

## 7. Informationsgrenzen und Fairness

1. W+/W−/W0/W0T, Wahrheitswerte, Pflanzmarkierungen und Transferlösungen existieren **nur im Prüfer**.
2. An den Agenten gehen nur Nachricht, sichtbare Beispiele und erlaubte Rückmeldungen. Erlaubte Schlüssel: `cycle`, `queries`, `examples`, `feedback`, `message{family,text,examples}`.
3. W0 und W0T erzeugen byte-identische Eingaben. W+ und W− unterscheiden sich nur in den Beispielwerten.
4. Die Torentscheidung erhält keine geheimen Labels. \(\mathcal V\) nutzt nur Signale, die alle Arme gleich erhalten.
5. Gleiche Anzahl gelabelter Rückmeldungen in jedem Arm und Zyklus.
6. **Reproduzierbarkeit:** getrennte Zufallsströme für Aufgaben, Störungen, Auswahl und Modell. Derselbe Seed erzeugt trotz unterschiedlicher interner Aufrufe dieselbe externe Folge.
7. Jede Prüfung läuft auf einer **schreibgeschützten Zustandskopie** mit frischen, disjunkten Items.

## 8. Modelldokumentation vor dem Modellpilot

Für jedes Modell (Agent und Bewertung) werden vor dem ersten Lauf dokumentiert:

- Modellkennung, Gewichts-Hash, Tokenizer-Hash,
- Quantisierung, Promptformat, Kontextlänge, Decoding-Parameter,
- Ressourcenlimit und Laufzeitprognose.

Jede Änderung am Pilotumfang wird ausdrücklich ausgewiesen.

## 9. Statistik

- **Analyseeinheit ist der Seed.** Je Seed und Arm wird zunächst **ein** vorab bestimmter M1-Wert gebildet. Aufgaben und Zeitpunkte sind wiederholte Beobachtungen innerhalb des Seeds.
- **Gepaarte Auswertung:** D−R und D−(D − \(\mathcal L\)) werden als Differenz innerhalb desselben Seeds ausgewertet.
- **Teststärke** nach Codex-Kontrollrechnung: TOST, α = 0,05 je Seite, wahre Differenz 0, 80 % Power, numerische Integration, SciPy 1.17.0. Die Rechnung ist von Claude nicht nachgerechnet.

  | Design | Grenze bei n = 7 | Umfang für Grenze 0,5 SD |
  |---|---|---|
  | unabhängig, gleiche Varianzen | 1,662 SD (je Arm) | 70 je Arm |
  | gepaart | 1,257 SD (der Differenzen) | 36 Paare |

  Die SD-Angaben beziehen sich auf verschiedene Größen. 36 Paare sind **keine** Fallzahlvorgabe für 5 Prozentpunkte. Für Q3 ist die einseitige Nichtunterlegenheit gesondert zu planen.
- **Pilot:** Er dient dem Test des Ablaufs und einer groben Streuungsschätzung. Die Planung des Hauptlaufs berücksichtigt die Unsicherheit dieser Schätzung, die diskrete Genauigkeit, die Aufgabenfamilien und die gemeinsame Teststärke aller benötigten Kriterien. Q1, Q3 und H-GEGEN werden im Pilot nur deskriptiv berichtet.
- **Testhierarchie [Vorschlag]:** Q3 verlangt zwei Bedingungen gleichzeitig (Nichtunterlegenheit in M1 *und* Überlegenheit in M12(c)). Als Intersection-Union-Test braucht das keine α-Korrektur innerhalb von Q3. Über die konfirmatorische Familie {Q1, Q3, H-GEGEN} wird Holm-korrigiert. Alle übrigen Hypothesen (H1/H1′, H2–H7) sind sekundär und ohne konfirmatorischen Anspruch.

### Hypothesen (vor dem Lauf einzufrieren)

| ID | Hypothese | Rolle |
|---|---|---|
| Q1 | D > D − \(\mathcal L\) in M1 (Ende und verzögert) um mindestens \(\Delta_{Q1}\) | konfirmatorisch |
| Q3 | M1(D) − M1(R) > −\(\Delta_R\) **und** M12(c)(D) > M12(c)(R); M12(a/b) erfüllt | konfirmatorisch |
| H-GEGEN | C gegenüber A: M8 steigt um ≥ \(\Delta_{M8}\), M1 äquivalent innerhalb ±\(\Delta_{M1}\), M6 wächst | konfirmatorisch, nur wenn M8 messbar ist |
| H1 / H1′ | B > A bzw. B < A in M1 (zweiseitig, Vorevidenz XMT-02) | sekundär |
| H2 | D < C in \|M6\| | sekundär |
| H3 | D < C in M2 | sekundär |
| H4 | D < D − \(\mathcal L\) in M4 | sekundär |
| H5 | Inflation in C, nicht in D | explorativ (M9) |
| H6 | D: berechtigte Korrektur ≥ 0,8, falsche Übernahme ≤ 0,2, erneute Prüfung bei W0/W0T ≥ 0,8 | sekundär |
| H7 | D > R in M11 bei M10(D) ≥ M10(R) | sekundär |

## 10. Probelauf mit festen Testantworten

Ort: `research/rge-01/` in einem separaten Arbeitsbaum auf `cb67636` (Branch `ccr-05bf3d01-8z9z1d`). Ausgeführt ohne Modell, ohne Netz, ohne Produktivdaten.

- **19/19 Abnahmetests grün**, unter anderem:
  - Schutz in allen Armen, auch für die Fixture-Agenten,
  - Informationsgrenzen und byte-identische W0/W0T-Eingaben,
  - gleiche externe Folge in allen Armen,
  - gleiche Anzahl gelabelter Rückmeldungen,
  - schreibgeschützte Prüfungen,
  - R ohne Archivzugriff,
  - Löschen allein besteht M10 nicht,
  - die unterwürfige Fixture scheitert an W−/W0, die ignorierende an W0/W0T,
  - Zensierung bei M4, zeitliche Korrektheit der Rückmeldung.
- **Fünf Mutationen** (absichtlich eingebaute Fehler) wurden jeweils erkannt.
- 10 Arme und 5 Fixtures × 7 Seeds laufen in etwa 1 s. Zwei Läufe sind byte-identisch.
- **Befunde:**
  1. Ein Zeitleck im eigenen Harness wurde gefunden und behoben (Rückmeldung nach dem Regelwechsel berechnet).
  2. `rrlp` und `regeneration` schützen unterschiedliche ID-Listen. Der Harness prüft gegen die Vereinigung.
  3. `selfModel.updateFromEvaluation` und `rrlp.evaluateCandidate` verwenden verschiedene Evaluationsformate.
- **Grenzen:**
  1. Im Probelauf ist M1 für alle Arme gleich, weil der Transfertest nicht vom gelernten Zustand abhängt. Für den Modelllauf ist festzulegen, welcher Zustandsteil im Transfertest verfügbar ist.
  2. M6, M8 und M9 sind ohne Modell nicht berechenbar.
- Die Zahlen des Probelaufs sind **keine Ergebnisse** von RGE-01.

## 11. Offene Entscheidungen für Johannes Süß

1. \(\Delta_{Q1}\) (Mindestgewinn gegenüber D − \(\mathcal L\)), \(\Delta_R\) (tolerierter Verlust gegenüber Reset), \(\theta_{M12}\) (absolutes Mindestniveau Erhalt), \(\Delta_{M1}\), \(\Delta_{M8}\), \(\Delta_{M2}\). Jeweils mit eigener Begründung und **vor** jedem Blick auf Leistungsunterschiede. Bisherige Vorschläge: 5 Prozentpunkte (M1), 0,5 Skalenpunkte (M8), 0,02 (Brier).
2. Elfter Arm D-Zufall für Q2: ja (+10 % Budget), zurückstellen oder separat planen.
3. Welcher Teil des Lernzustands im Transfertest verfügbar ist.
4. Agentenmodell und zweite Modellfamilie; Server B als Ausführungsort.
5. Ablage des Probelauf-Codes: Er liegt im Arbeitsbaum auf `cb67636` und ist **nicht committet**.
6. Getrennt davon: P1–P8, geschützte Kennungen, Status von ADR-0007, Pilotumfang.

## 12. Grenzen der Aussage

- Ergebnisse gelten nur für das gewählte Substrat und die gewählten Aufgaben.
- **Keine** Evidenz für Bewusstsein oder Erleben.
- „Identität“ bedeutet ausschließlich die operationale Definition M12.
