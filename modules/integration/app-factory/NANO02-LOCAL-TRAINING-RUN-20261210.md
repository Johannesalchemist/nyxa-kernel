# Nano.02 lokaler CPU-Lauf (Claude, Container, 2026-12-10) — Dev/Shadow, kein Server B, keine Kosten

Umgebung: Linux 4 Kerne, 16 GB RAM, Python 3.13, nur Standardbibliothek (kein sklearn), Code-Stand `c9dcba4`. Daten: synthetisch (Generator+Seed). Kein GPU, kein Netz.

| Lauf | Skript (sha256-Praefix) | Wall | CPU | Peak-RSS | Ausgabe-sha256 |
|---|---|---|---|---|---|
| v2 (logreg, hybrid, Regeln, Seeds 1-5) | nano02_v2.py 3d0e7e24b7f9b3dc | 7,0 s | 6,9 s | 17,2 MB | af1a18a7d996d4147a25c7fbee1465125ba833572e07862f8acf3f54cc2de751 |
| v1 eval (Seeds 1-5) | nano02_eval.py c3638f7da9dd6775 | 4,5 s | 11,4 s | 17,2 MB | e1a2ed081a4bbc369e93fc01d4af4bf896e945f40e2f295addb1472aa55ab427 |

Rohausgaben: `nano02/evidence_v2_local_20261210.json`, `nano02/evidence_eval_local_20261210.json`. Modellartefakte werden nicht persistiert (Gewichte nur im Prozess); damit gibt es noch kein Artefakt mit Hash fuer eine Auslieferung.

## Ergebnis (Blind-Macro-F1, Seeds 1-5)
- logreg 1,0 / 1,0 / 1,0 / 1,0 / 1,0 (Val 0,993-1,0); hybrid 1,0 je Seed; einfache Regel 0,798 / 0,808 / 0,817 / 0,808 / 0,836; rule_neg 1,0 je Seed.
- `never`/`nie`-Saetze (blind_never, Accuracy): logreg 0,0, hybrid 0,0 — **die Modelle loesen das schwierigste Muster auch nicht**.
- Damit bestaetigt der Lauf Codex' Teil-B-Zahlen fuer die Regeln und reproduziert die Modellwerte meiner frueheren Laeufe (Bestaetigung durch Codex steht aus).

## Bewertung
- Kein Modellvorteil ueber rule_neg: Benchmark an der Decke, +0,05 ist nicht zeigbar. **Kein Produktiv-GO, kein Qualitaetsnachweis fuer ein Modell.**
- Naechster sinnvoller Schritt ist ein schwererer, unabhaengig erzeugter Test (mehr Templates, `never`/`nie`, Mehrdeutigkeit), nicht mehr Training auf demselben Benchmark.

## Messkriterien fuer die uebrigen Slots (Entwurf; Daten nur synthetisch/zulaessig, Holdout mit neuen Templates, Baseline = Regelwerk)
| Slot | Baseline | Metrik | Schwelle fuer "Modell besser" |
|---|---|---|---|
| 01 intent | Schluesselwort-Tabelle | Macro-F1 | >= +0,05 auf Blind und CI ueberlappt nicht |
| 03 summary | extraktiv (Satzranking) | ROUGE-L + manuelle Stichprobe | nicht lokal CPU-pilotierbar, Modell noetig |
| 04 keywords | TF-IDF/RAKE | F1 gegen Referenz | deterministisch, kein Modell |
| 05 language | Zeichen-N-Gramm | Accuracy je Sprache, kurze Texte | deterministisch, Modell nur bei Verlust |
| 06 safety | Regelwerk | Recall flag/block bei fester FP-Rate | Modell darf nur strenger machen |
| 07 routing | Regeltabelle | Accuracy | deterministisch |
| 08 entities | Regex+Listen | Span-F1 | Modell nur fuer Freitext |
| 09 relations | Muster/Graph | Kanten-F1 | offen (haengt am Gedaechtnis) |
| 10 memory-recall | governter Abruf | — | kein Nano-Slot |
| 11 planning, 12 reflection | — | — | groesser als Nano, eigener Entscheid |
Pilot-Reihenfolge (CPU, klein): 05, 04, 01, 08, 06. Jeder Pilot bringt Seeds, Laufzeit/RAM, Hashes und Codex-Gegenpruefung vor jeder Aussage.
