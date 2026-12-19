# SPA-01 – Semantic Primitive Acquisition (Vorbereitung, Prä-Registrierung; **kein Lauf, kein Ergebnis**)

Status: Forschungshypothese, nicht belegt. SIL-02 bleibt unverändert gesichert (`ee6b8ef`); Strategiegedächtnis eingefroren; Dedup-Weiterentwicklung (REVISE) hängt an diesem Experiment, weil dort die unbekannten Negations-/Konnektorformen (0 % auf probe) das Problem waren.
Hinweis: Die genannten Commits sind noch nicht unabhängig verifiziert (Codex-Prüfung offen).

## Hypothese
H1: Ein Modell, das Sätze auf eine kleine, zusammensetzbare Relationsstruktur (Entität, Rolle Agens/Patiens, Relation, Negation, später Kausalität/Temporalität) abbildet, **generalisiert auf unbekannte Verben, Konstruktionen und Kombinationen** besser als Modelle auf Wortmerkmalen.
H0: Kein Vorsprung gegenüber der stärksten Baseline; Gewinne stammen aus Lexikon, Wortreihenfolge-Shortcut oder Autorenkontamination.

## Stufenplan (strikt sequenziell; nächste Stufe nur nach bestandener vorheriger)
- S1 Rollen + Negation: {A jagt B, B wird von A gejagt, B jagt A, A jagt B nicht, Passiv+Negation, Relativsatz, Dativ/Präpositionalform}, DE+EN.
- S2 Kausalität (Richtung) und Temporalität (vorher/nachher/Jahr) als Relationen.
- S3 Zusammensetzung: Kombinationen, die im Training nie vorkamen (z. B. Passiv×Negation×Kausal).
- Erst danach (nicht in SPA-01): Strategiegedächtnis auf der gelernten Repräsentation.

## Aufgabe und Metriken (S1)
Primär: (a) **Äquivalenzerkennung**: Paare (Aktiv/Passiv, gleiche Struktur) vs. (Rollentausch, Negation) – Makro-F1; (b) **Strukturgenauigkeit**: exakte Übereinstimmung (Agens, Patiens, Relation, Polarität) pro Satz.
Sekundär: Subtyp-Genauigkeit, Sprachtransfer (DE→EN, EN→DE), Stichprobeneffizienz (Lernkurve), Kalibrierung.

## Baselines (eingefroren vor dem Lauf)
B1 Bag-of-words-Kosinus (muss bei Rollentausch scheitern – Kontrolle), B2 Wortreihenfolge-Bigramm-LR (Reihenfolge-Shortcut), B3 Regel-Parser mit Lexika (Autorenwissen, kontaminiert, obere Referenz für bekannte Formen), B4 gelernter Sequenz-Tagger (Rollenlabels je Token, numpy), B5 SPA-Kandidat: Tagger + symbolischer Zusammensetzer mit gelernten Relationsslots. Vorhandene LS-Komponenten (`ls_parser.py`, `ls_neural.py`, frozen e32911f) werden wiederverwendet, nicht neu erfunden.

## Daten und Splits
Synthetisch DE/EN, Passport-Klasse nyxa_synthetic (training/eval ALLOW). Familien analog SIL-02: train/val (Lernen), dev (Verschiebung), **hold** (autoreninformiert), **probe** (unkontaminiert: neue Verben, neue Negationsformen wie „nie/keineswegs/failed to“, neue Konstruktionen, neue Entitäten, andere Satzlängen). Zusätzlich **kompositionaler Holdout**: Kombinationen, die in keiner Trainingszeile vorkommen. Entitäten-, Verb- und Satz-Disjunktheit per assert. Echte Texte (Wikipedia, CC BY-SA 4.0 per Passport) erst als Zusatzprüfung nach S1, nur über offizielle Dumps; HTTP 429 respektieren.
Unabhängige Annotation durch Codex für ≥ 200 Holdout-Items vor der Auswertung (Mailbox-Blocker: bis dahin nur Vorbereitung).

## Statistik und Kriterien (vorab fest)
≥ 7 Seeds; Bootstrap-KI 95 % über Items; gepaarte Differenzen. Qualifikation S1: SPA-Kandidat B5 ≥ +0,10 Strukturgenauigkeit über der stärksten Baseline auf **probe + kompositionalem Holdout**, KI-Untergrenze > 0; B1 bei Rollentausch ≤ Zufall (Kontrolle gültig); Label-Shuffle ≈ Zufall; kein Einbruch auf bekannten Formen (> 0,03). Ohne Erfüllung: negatives Ergebnis, Schwellen werden nach Einsicht nicht gesenkt.
Abbruch: wenn B3 (Regel) auf probe ≥ B5 − 0,02 und B5 keine Lernkurve zeigt → HOLD „Lernen bringt keinen Mehrwert über Regeln“.
Identifizierbarkeits-Vorprüfung: B1 und B2 müssen vor dem Training auf den Strukturaufgaben unterscheidbar scheitern; sonst Aufgabe neu fassen.

## Harness und Governance
Wie SIL-02 (`harness.py`: Heartbeat, atomare Einheiten, Resume, Timeout, Ressourcenmessung). CPU, keine Kosten, keine Produktion, keine Rechteeskalation, Mailbox-Gate nicht umgehen.

## Nächste Schritte (vorbereitet, noch nicht ausgeführt)
1. Generator `spa_gen.py` (Strukturlabels + Familien), 2. Baselines B1–B3, 3. Identifizierbarkeits-Vorprüfung, 4. B4/B5 nach Freigabe der Vorprüfung, 5. Codex-Paket.

## Amendment A1 (vor jedem Training; Messung ergänzt, Erfolgskriterien unverändert)
Vier Transferarten werden **getrennt** gemessen und nie gemittelt berichtet:
1. **Lexikalisch**: unbekannte Verben und Nomen, bekannte Konstruktionen (Menge `lex`).
2. **Syntaktisch**: unbekannte Konstruktionen (EN Cleft, DE OVS, Negationsform „never/nie“ = Menge `syn`; unkontaminiert: EN get-Passiv, invertierte Negation, „by no means“, DE von-vorangestelltes Passiv, „keineswegs“, „Nie jagt …“ = Menge `syn_probe`), bekanntes Lexikon.
3. **Kompositional**: bekannte Elemente, nie gemeinsam gesehene Kombination (Passiv × Negation = Menge `comp`; Training enthält Aktiv, Passiv, Negation-Aktiv, aber nie Negation-Passiv).
4. **Semantisch**: Erkennung derselben Struktur über Sprache (DE↔EN) und Konstruktion hinweg; Paar-Äquivalenz-F1 plus Genauigkeit für Rollentausch und Negation als Gegenfälle, je auf lex, syn, comp, probe.
`probe` (Kriterium laut Prä-Registrierung) = neue Verben + neue Nomen + neue Konstruktionen/Negationsformen gleichzeitig. Primärkriterium unverändert: B5 ≥ +0,10 Strukturgenauigkeit über stärkster Baseline auf probe **und** comp (Mittel der beiden Mengen), KI-Untergrenze > 0. Zusätzlich je Transferart ein eigenes Verdikt (Vorsprung ja/nein mit KI); ein guter Durchschnitt darf ein negatives Einzelverdikt nicht verdecken.
Hilfsmittel für **alle** Arme gleich: ein morphologisches Wörterbuch (`LEX`: Wortform → Nomenkonzept bzw. Verbkonzept, DE+EN), damit Strukturen sprachübergreifend vergleichbar sind. Gelernt wird nur die Rollen-/Negationszuordnung. Grenze: Lexikalischer Transfer ist damit nur Transfer der Rollenzuordnung auf unbekannte Wortformen, nicht Erwerb von Wortbedeutungen.
Arme: B1 Bag-of-concepts-Kosinus, B2 Reihenfolge-Tagger (Entitätsrang, Funktionswörter), B3 Regel-Parser (Autorenwissen für train+hold-Konstruktionen, nicht probe), B4 Tagger auf Wortmerkmalen (argmax je Token), B4c = B4 + symbolischer Zusammensetzer (genau ein Agens, ein Patiens), B5 = Tagger auf **Abstraktion** (Inhaltswörter → Klassensymbole) + Zusammensetzer. B4c trennt den Effekt des Zusammensetzers vom Effekt der Abstraktion.
Identifizierbarkeits-Vorprüfung (vor B4/B5-Training): B1 erkennt Rollentausch/Negation ≤ 0,10 (Kontrolle gültig); B2 Strukturgenauigkeit auf Trainingsverteilung ≤ 0,75; sonst Aufgabe neu fassen. Zufallsbaum des Seeds: deterministische Hashes (crc32), keine Python-`hash()`.
