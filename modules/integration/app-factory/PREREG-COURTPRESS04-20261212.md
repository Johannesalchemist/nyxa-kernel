# Prereg CourtPressGER-04 – extraktive Pressemitteilungs-Zusammenfassung (2026-12-12)
Status: **RESEARCH_ONLY_UNCLEARED**. Datenlizenz ungeklärt (siehe `COURTPRESSGER-PASSPORT-20261212.md`); vorläufige, nicht-kommerzielle Forschungsnutzung auf Weisung von Johannes, keine Weitergabe. Es wird **keine Qualifikation** vergeben und nichts in Standard-Artefakte/Registry-Qualifikationen übernommen. Gewichte nur unter `nano-artifacts-courtpressger/` (Kennzeichnung `LICENSE_UNCLEARED_RESEARCH_ONLY`). Alle Befunde sind Entwicklungsnachweise, nicht von Codex reproduziert. Dieses Dokument und der Code werden VOR dem ersten Preprocessing/Training committet.

## Aufgabe und Daten
- Quelle: `rusheeliyer/german-courts` (6 Bundesgerichte; Paare Urteil `judgement` → Pressemitteilung `summary`), offizielle Splits train 4794 / val 747 / test 1051 (vor Dedup). SHA-256 aus `SHA256SUMS` und Passport; Rohdaten außerhalb Git.
- Referenz = Pressemitteilung ohne Kopfzeilen (Zeilen mit `Ausgabejahr`, `Erscheinungsdatum`, `Nr.`/`Pressemitteilung Nr`, leere Zeilen). Quelle = Urteil, Satzsegmentierung per Regel (Abkürzungsliste), Sätze 5–100 Wörter, reine Überschriftenzeilen entfernt.
- Extraktion von k = 5 Sätzen (Referenz ~300–650 Wörter). Orakel = greedy ROUGE-1-F gegen die Referenz (Obergrenze, nutzt Referenz). ROUGE-1/2/L in-house (lowercase `\w+`, ohne Stemming).
- **Test-Split bleibt bis zum Modellfreeze versiegelt**: nur automatisch gehasht/dedupliziert, nie inspiziert oder zur Modellwahl benutzt. Nur Statistik-Ausgaben, keine Texte/Beispiele in Logs, Git oder Mailbox.

## Daten-Qualität (vor Training)
Dedup: exakte Urteils-/Referenz-Hashes und id-Duplikate; Beinahe-Duplikate über 8-Wort-Shingles (Stichprobe mod 8), Jaccard ≥ 0,5. Entfernt werden Duplikate aus val/test gegen train und test gegen val (train bleibt). Restüberlappung und gerichtsweise Verteilung dokumentieren. Train-Stichprobe für Training: 1500 Dokumente (seed 7, stratifiziert nach Gericht proportional).

## Arme (alle k = 5)
Lead-5, Random-5 (seed 1), TextRank-5 (Jaccard-Graph, 30 Iterationen, d = 0,85), PosOnly (LR auf Position/Länge), CPBase (LR, Merkmale: Position rel./abs., Länge, Zahl, §, Negationshinweis, Zentroid-Ähnlichkeit, Überlappung mit Tenor/Anfang, Ergebnis-Cues), CPSem (CPBase + Lingua-Semantica-Merkmale: Parse-Flag, `not`, Unsicherheit, `quant`), Oracle. LR numpy/Adam, l2 ∈ {1e-3, 1e-2, 1e-1} auf Validation-ROUGE-1 gewählt, Seeds 41–43.
LS-ROLE-01: Definition ist im Repo nicht auffindbar; hier nur LS-Parse-Abdeckung auf deutschen Gerichtssätzen und der Beitrag der LS-Merkmale (CPSem − CPBase) gemessen. Weitere Auslegung erst nach Klärung durch Ari/Johannes.

## Metriken
ROUGE-1/2/L (CPSem, Orakel, Lead), Inhaltsabdeckung (Referenz-Inhaltswörter), Redundanz (mittlere paarweise Jaccard der Auswahl), Positionsabhängigkeit (mittlere rel. Position, Anteil Sätze im ersten Viertel), Negationserhalt (Cues `nicht, kein*, ohne, nie, weder` in Referenz → in Auswahl), Zahlen-/§-Erhalt, je Gericht. Bootstrap 95 %-KI (2000, über Dokumente, seed 5), gepaarte Differenzen.

## Gates (eingefroren, vor Training)
- G1: bestes gelerntes Modell > Lead-5 in ROUGE-1, gepaarte Differenz mit KI-Untergrenze > 0.
- G2: > TextRank-5 (KI-Untergrenze > 0).
- G3: > PosOnly (KI-Untergrenze > 0), d. h. nicht nur Positionswissen.
- G4: pro Gericht mit n ≥ 40 im Test: Differenz zu Lead-5 ≥ −0,01.
- G5: Negationserhalt ≥ Lead-5.
- G6: Test–Dev-Konsistenz: Vorzeichen der Differenz zu Lead-5 identisch.
- G7: Ressourcen: Inferenz ≤ 50 ms/Dokument, Modell ≤ 1 MB.
Es werden nur Gate-Ergebnisse berichtet, keine Qualifikation.

## Forschungsfragen
RQ1 Trägt ein gelerntes Modell über Lead-5/PosOnly hinaus? RQ2 Tragen LS-Merkmale unabhängig bei, und wie hoch ist die LS-Abdeckung auf deutschen Rechtssätzen? RQ3 Wie weit liegt alles unter dem Orakel? Fakt/Inferenz/Hypothese getrennt berichten.

## Ablauf
`prep` (Dedup, Splits, Oracle-Labels, Merkmale-Cache) → `dev` (Training, l2-Wahl, Validation-Report, Freeze-Manifest mit Modell-Hashes) → Commit → `test` (einmalig, verweigert Wiederholung). Danach Registry-neutrale Dokumentation, Commit, Push, Mailbox-Übergabe mit Readback.
