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

## Amendment A1 (vor jedem Selektor-Lauf; nach Einsicht in die Gate-Prüfung der Erstkonzeption)
Gate-Prüfung der ursprünglichen Konzeption (dev, 900 Paare, Seed 1): feste Strategien S1 0,60 / S2 0,40 / **S3 1,00 / S4 1,00**, Oracle 1,00 → Lücke 0,00. Der Selektor hätte nichts zu gewinnen: **Gate verfehlt, Ergebnis der Erstkonzeption = HOLD (nicht identifizierbar)**. Evidenz: `evidence_gate_original.json`.
Auftragsgemäß wird der Lernstrom so umgestaltet, dass verschiedene Bedingungen verschiedene optimale Strategien verlangen (offen als Designeingriff dokumentiert, nicht als Entdeckung): neue Bedingung **synonym** = Paraphrase durch lexikalisches Synonym (bekanntes Verbpaar train↔val, gleiche Satzform) in bekannten Domänen. Ein lexikalisch gelerntes Verfahren (S2) kann das Paar lernen, relationale Slot-Features (S3/S4) lesen es als Ergänzung. Synonym-Anteil an Paraphrasen in bekannten Domänen: 0,5 (Lernströme, Training und Holdout gleich), in unbekannten Domänen 0 (dort keine Synonymtabelle).
Gate bleibt: Oracle − beste feste ≥ 0,05 auf dem Lernstrom (dev+P2), sonst Abbruch. Alle übrigen Kriterien unverändert; Holdout-Zusammensetzung vor Selektor-Ergebnissen fest: hold+probe × (unbekannte Domänen 50 %, bekannte Domänen 50 %), Synonymanteil wie oben.
Hinweis: Gewinn des Selektors beruht dann auf einer vom Autor eingebauten Bedingungsabhängigkeit; er belegt Mechanismus-Funktion (Bedingung erkennen), keine allgemeine Denkfähigkeit.
A1b: Ergänzung "anderes Prädikat" behält mit 70 % dieselbe Zahl und (falls möglich) dieselbe Einheit; dann trennt nur die Verbidentität Synonym-Paraphrase und Prädikat-Ergänzung (echte semantische Mehrdeutigkeit, lexikalisches Wissen nötig).
A2 (vor Selektor-Lauf): Nach A1 beträgt die Oracle-Lücke auf Lern- und Holdout-Zusammensetzung nur ≈ 0,055–0,075 (dev learn-Domänen 0,055; Holdout gemischt ≈ 0,03–0,07, da S3 in unbekannten Domänen nahezu perfekt ist). **Kriterium (1) (+0,10 über stärkste feste Strategie) ist damit rechnerisch nicht erreichbar.** Die Schwelle wird NICHT abgesenkt und das Design NICHT nachgeschärft, um sie erreichbar zu machen. Konsequenz: höchstens REVISE. Zusätzlich berichtet: "Anteil der Oracle-Lücke geschlossen" = (lernend − stärkste feste)/(Oracle − stärkste feste). Gate (≥ 0,05) wird auf dev+P2-Strom geprüft.
Trainingsmenge je Seed: train 1600 + val 800 Paare (syn 0,5, bekannte Domänen).
