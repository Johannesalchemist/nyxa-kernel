# SIL-02 Prä-Registrierung (vor dem ersten Lauf festgelegt, Commit vor Code-Ausführung)

Vorgänger: SIL-01 (`ab69663`, negativ, bleibt unverändert). Alles CPU, numpy, keine GPU, keine Kosten, keine Produktion.

## Daten (synthetisch, DE+EN, Passport nyxa_synthetic_kp_v2-Klasse: training/eval/publication ALLOW)
Paar-Aufgabe "Relation zweier Aussagen", 5 Klassen: identisch | paraphrase | ergänzung | widerspruch | distraktor.
Untertypen: Widerspruch = Negation, Zahlenänderung, kausale Umkehrung. Ergänzung = anderes Jahr (zeitlicher Bezug; **Konvention: anderes Jahr = eigene Information, darf nicht verschmolzen werden**), anderes Prädikat. Distraktor = irrelevante Aussage.
Wortwahl-Familien: train, val (Lernen), dev (Lernphasen mit Verschiebung), **hold, probe (finaler Holdout, nie im Lernen/Tuning)**. Entitäten, Verben, Satzformen, Negations-/Kausalformen und Distraktortypen sind je Familie verschieden; Domänen: Lernen = Fertigung+Landwirtschaft, Holdout zusätzlich Energie+Bildung (unbekannt).
Bekannte Autorenkontamination: Stoppwortliste, Negations- und Konnektorlexikon des relationalen Verfahrens kennen die Formen von train/val/dev/hold. **probe** nutzt gezielt Formen außerhalb dieser Listen (Negation "failed to"/"versäumt", Konnektor "owing to"/"infolge", Füllwörter) und ist deshalb die unkontaminierte Prüfung. Hold = autoreninformiert (obere Schranke), probe = ehrlicher Test.

## SIL-02A (Deduplizierung)
Strategien (Paarklassifikation): S1 Jaccard-Regel (nie Widerspruch), S2 lexikalisches LR (Hash der Differenz-Tokens), S3 relationales LR (wortwahl-unabhängige Slot-Features), S4 relationale Regel (ohne Training).
Primär: Makro-F1 (5 Klassen) auf Holdout (hold+probe, unbekannte Domänen), und **Rate schädlicher Verschmelzung** (Widerspruch/Ergänzung als identisch/paraphrase vorhergesagt). Sekundär: Dokument-Dedup (Faktenerhalt, Entfernungsrate, Wiederholungs-Inflation), Subtyp-Raten (Negation/Zahl/Kausal/Zeit).
Ziel: bestes relationales S3/S4 ≥ +0,10 Makro-F1 über der stärksten Baseline S1/S2 auf Holdout, und schädliche Verschmelzung ≥ 0,10 niedriger als S1.

## SIL-02B/D (Strategiegedächtnis, Continual)
Selektor wählt je Item eine von S1–S4 aus **vorab beobachtbaren** Merkmalen (Sprache, Jaccard-Bin, Verschiebung = OOV-Anteil gegenüber Trainingsvokabular, Negationshinweis, Zahl vorhanden, Länge). Nicht: Familie, Label, Untertyp.
Vergleiche: stärkste feste Strategie (gewählt auf Lernströmen), zufällig, eingefrorenes Gedächtnis (nur Phase 0), tabellarischer kontextueller Bandit, relationales Strategiegedächtnis (kNN über Erfahrungen mit Provenienz, Gültigkeitsbereich/Zerfall, Fehlerklasse, Unsicherheit, Kosten), Oracle (nur Obergrenze).
Gleiche Budgets: alle lernenden Selektoren sehen pro Schritt nur das Ergebnis der gewählten Strategie (Bandit-Feedback), gleiche Explorationsrate ε=0,10, gleiche Schrittzahl.
Phasen: P0 train+val (bekannte Domänen) → P1 dev (neue Wortwahl) → P2 dev + unbekannte Domänen/Distraktortypen → P3 zurück zu train/val (Vergessenstest). Danach einmaliger Holdout-Test mit **eingefrorenem Zustand** (kein Update auf Holdout).
**Identifizierbarkeits-Gate (vor Training):** Oracle − beste feste Strategie ≥ 0,05 auf dem Lernstrom (dev+P2), sonst Abbruch: Ergebnis HOLD "Unterscheidung nicht identifizierbar".
Primärmetrik: Genauigkeit 5-Klassen unter Selektion auf dem Holdout (hold+probe gemischt 1:1, unbekannte Domänen, beide Sprachen). Sekundär: Vergessen (Genauigkeit auf train/val-Test nach P3 minus nach P0), Transfergewinn (Holdout lernend minus eingefroren), Anpassungsgeschwindigkeit (Schritte bis gleitender Genauigkeit ≥ 0,9× Endwert nach Phasenwechsel), Kalibrierung (ECE, Brier der vorhergesagten Erfolgswahrscheinlichkeit), kumulative Kosten (gemessene µs je Strategie).
Ablationen des relationalen Gedächtnisses: ohne Fehlerklasse, ohne Zerfall/Gültigkeit, ohne kNN (=Bandit), mit gemischten Belohnungen (Shuffle-Kontrolle), mit Zufallsmerkmalen.
Kontrollen: Familien-/Entitäts-/Satz-Disjunktheit per assert, Shortcut-Kontrolle (Klassifikator nur aus Länge/Zeichenstatistik), Label-Shuffle.

## Statistik
Seeds 1–7 (≥5). Je Seed: Train 2400 Paare, Holdout je hold/probe 600 Paare (unbekannte Domänen) + 600 (bekannte Domänen); Lernstrom je Phase 900 Items. 95%-Bootstrap-KI (2000 Resamples) über gepoolte Items je Seed, gepaarte Differenzen (gleiche Items für alle Selektoren).

## Qualifikation (fest, keine nachträgliche Absenkung)
QUALIFIED nur wenn alle erfüllt: (1) lernendes relationales Gedächtnis − stärkste feste Strategie ≥ +0,10 auf Holdout, KI-Untergrenze > 0; (2) lernend − eingefroren > 0 mit KI-Untergrenze > 0; (3) Vergessen ≤ 0,03; (4) Ablation zeigt, dass Gewinn aus dem Gedächtnis stammt (Shuffle-/Zufallsmerkmal-Kontrolle ohne Gewinn); (5) Gate bestanden.
REVISE: Teilkriterien erfüllt, Mechanismus plausibel. HOLD: Gate verfehlt oder Hauptkriterien klar verfehlt. Kein Ergebnis darf als Fähigkeitszuwachs gemeldet werden, solange Kriterium 1 und 2 nicht erfüllt sind.

## Harness
Heartbeat alle 20 s mit RSS, inkrementelle Evidenz je Seed/Einheit (JSONL), Checkpoints und Wiederaufnahme, Timeout je Seed, atomare Abschlussberichte.
## Offene Punkte (vorab)
Wikipedia-Realtext: HTTP 429 respektieren; nur autorisierte Wege (offizielle Dumps) – keine Umgehung. Transfer auf Keyphrase-Aufgabe ist **nicht** Teil dieses Laufs (nur Relationsaufgabe als verwandte Aufgabe außerhalb der Keyphrase-Extraktion).
