# Nano.03 – erste Realtext-Sonde (LR-Sum eng, validation, 600 Dokumente) – 2026-12-11
Entwicklungsmessung, kein Gate, keine Qualifikation, nicht von Codex reproduziert. Skript `nano-dev/realtext_nano03_probe.py`, Evidenz `nano-dev/probe_realtext_nano03_20261211.json`. Korpus/Lizenz/Hashes: `NANO03-CORPUS-PASSPORT-20261211.md`. Nur `validation` gelesen; `test` bleibt versiegelt. CourtPressGER wurde NICHT verwendet (Lizenzantwort ausstehend).
Metrik: ROUGE-1-F (Unigramm) der 2 gewaehlten Saetze gegen die menschliche Referenz.
| Arm | ROUGE-1-F |
|---|---|
| Orakel (greedy, k ≤ 2; Obergrenze fuer extraktiv) | 0,450 |
| Lead-2 | 0,230 |
| TextRank (Jaccard) | 0,210 |
| dev-Modell (synthetisch trainiert, mit Position) | 0,179 |
| dev-Modell ohne Position | 0,181 |
## Befunde
1. **Das synthetisch qualifizierte Nano.03-dev-Modell uebertraegt sich nicht auf Realtext:** 0,18 < TextRank 0,21 < Lead-2 0,23. "DEV_QUALIFIED_SYNTHETIC" sagt nichts ueber natuerliche Texte (wie in der Registry bereits als Blocker vermerkt) – hier erstmals gemessen.
2. **Extraktive Luecke gross:** Orakel 0,45 gegenueber 0,23 (Lead-2). Referenzen sind abstraktiv: im Mittel 20,8 % der Referenzwoerter kommen im Dokument nicht vor; Median 23 Woerter bei 22 Dokumentsaetzen.
3. **Lead-Bias geringer als befuerchtet:** nur 15 % der Orakelsaetze sind der erste Satz, 32 % in den ersten drei (Median-Position 5). Das Korpus eignet sich daher als Nicht-Lead-Stratum besser als erwartet; Lead-2 ist trotzdem der staerkste Nicht-Orakel-Baseline.
4. Konsequenz fuer die Prereg Nano.03-Realtext: Gold = Orakel-Extraktion, Gates relativ zu Lead-2/TextRank (Marge) und Anteil an der Orakel-Obergrenze; Training auf echten (validation-)Dokumenten mit Dokument-Split, nicht auf generatorsynthetischen. Neue Prereg vor jedem Lauf; test erst nach Modellfreeze.
## Grenzen
Englisch, VOA-Newswire; ROUGE-1 ist grob (keine Semantik, Referenz abstraktiv); Stichprobe = erste 600 Dokumente der Datei (nicht zufaellig gezogen); keine Konfidenzintervalle berichtet.
