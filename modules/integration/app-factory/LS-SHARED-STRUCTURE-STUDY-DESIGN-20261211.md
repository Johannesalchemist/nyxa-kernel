# Gemeinsame semantische Struktur – Studiendesign (Vorbereitung, 2026-12-11; keine Implementierung, kein RFI)

**Frage:** Koennen unterschiedliche Nano-Modelle von derselben expliziten semantischen Struktur (LS v0.2 AST: `prop`, `not{scope,degree,time}`, `quant`, `said`, `and|but|also`, Unsicherheit/Abstention) profitieren?
## Drei Dinge methodisch trennen
| Ebene | Definition | Messung |
|---|---|---|
| **Individuelles Modell** | Empfaenger E (02/06/07) arbeitet allein auf Rohtext | Baseline E |
| **Gemeinsame Repraesentation** | E erhaelt zusaetzlich/ersatzweise die LS-Struktur desselben Textes (feste, deterministische Merkmalsuebergabe; kein Lernen von Beziehungen, keine Nachrichten zwischen Modellen) | Arme unten; Gewinn = Fahigkeit durch Struktur |
| **Relationale Zusammenarbeit** | Modelle tauschen gelernte Nachrichten, Beziehungen als Lerngegenstand (RFI-01/02) | **nicht Gegenstand; HOLD** |
Nur die mittlere Ebene wird vorbereitet. Ein Gewinn dort sagt nichts ueber relationale Synergie.
## Arme je Empfaenger E ∈ {02, 06, 07}
1. E allein. 2. E + **Oracle-Struktur** (Gold-AST, korrekt per Konstruktion; **obere Schranke**, entscheidet vorab, ob Struktur ueberhaupt helfen *kann*). 3. E + **LS-Parser-Struktur** (reale, fehlerbehaftete Struktur; Abstention = Merkmal "fehlt"). 4. E + **vertauschte Struktur** (AST eines anderen Satzes gleicher Verteilung; Negativkontrolle). 5. E + **kapazitaetsgleiche Zusatzmerkmale ohne Struktur** (gleiche Dimension, Zufallsprojektion des Rohtexts). 
Gewinnaussage nur wenn: Oracle > E allein (Struktur *kann* helfen) **und** LS-Parser > Kontrollen 4 und 5 (gepaarte Seeds, Intervalle), auf **unabhaengigen** Holdouts mit Konstruktionsfamilien (neue Konstruktionen, Autor ≠ Konstrukteur, vgl. A2-Verfahren). Reihenfolge: Oracle-Arm zuerst (billig).
## Vorbereitete Schritte (CPU, autorisiert)
- Gold-AST-Erzeuger: die Generatoren (`nano02_v5_gen.py`, `slots_dev2.py`) kennen die Konstruktionen; Gold-AST je Satz = deterministisch aus Generatorparametern (nicht aus dem Parser) und gegen `ls_contract.validate` geprueft.
- Merkmalsuebergabe: AST → feste Merkmalsliste (Operatoren pro Tiefe, Scope-Typ, Polaritaet des Praedikats im Scope, Abstention-Flag); kein gelerntes Mapping ausser dem Empfaenger.
- Konventionsabgleich: LS (letzter Teilsatz bei Konzession) vs. Benchmark (Hauptsatz): als explizite Abbildung dokumentieren, nicht still anpassen.
- **Bekannte Limits (belegt):** LS-Lexikon klein, `clause`-Scope/Zeit/Kontext nicht im Parser erzeugt, Unsicherheit unkalibriert; LS-Sonde: Abdeckung 0 bei Kontext und ungesehener Lexik.
## Freigaben
Autorisierte CPU-Entwicklung ja (Gold-AST/Oracle-Vorbereitung). Ausfuehrung der Arme 2–5 erst nach Prereg-Commit + unabhaengigem Holdout. Keine RFI-Implementierung; HOLD/NO-GO unveraendert.
