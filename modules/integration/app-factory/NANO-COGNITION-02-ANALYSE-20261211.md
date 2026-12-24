# NANO-COGNITION-02 – Gemeinsame Fehlerursachen, relationale Forschungsfrage (2026-12-11)

Grundlage ausschliesslich die vorhandenen Evidenzen (alle synthetisch, vom selben Autor, nicht von Codex reproduziert): `NANO02-V4-RESULT-20261211.md`, `NANO-SLOTS-DEV-RESULT-20261211.md`, `nano-dev/evidence_*`, `nano-dev/shortcut_audit_20261211.json`, LS-Pilot (`lingua-semantica/LS-CONTRACT.md`). Beobachtung und Hypothese sind getrennt markiert; Ursachen sind Hypothesen, solange kein Kontrollexperiment sie trennt.

## 1. Fehlermuster je Slot und Defizitklasse
| Slot | Beobachtetes Versagen (Beleg) | lexikalisch | syntaktisch | semantisch (Komposition/Negation) | relational | kontextuell |
|---|---|---|---|---|---|---|
| 02 Sentiment | F6 ungesehene Lexik ~0,43 (Zufall); N1/N2 an F1/F2 0,33–0,96; R: F3 Kontext 0,0; F4a/b ungesehene Cues 0,0 (R) | **ja** (F6) | ja (F1 für Neural) | ja (F2 für N1) | – | **ja** (F3, R-Arm) |
| 06 Safety | Modell: Obfuskations-Recall 0→0,83, aber FPR auf Beinahe-Treffern 0,38–0,67 | ja (Leet/Spacing/Fremdsprache) | – | **ja** („do not ignore…" wird nicht von „ignore…" unterschieden) | – | ja (Erwähnen vs. Verwenden) |
| 07 Routing | irreführende Schlüsselwörter: jede beantwortete Route falsch; Paraphrasen ohne Tabellenwort: Abdeckung ~11 % | **ja** (Tabelle nur Oberflächenwörter) | – | ja (Mehrfachintent, Negation: „no more rain…") | – | ja („plays hard to get") |
| 08 NER | ungesehene Namen gut (0,96–0,98), ungesehene Vorlagen 0,61–0,82 instabil; Kleinschreibung 0,22 | ja (Kleinschreibung, Namen+Vorlagen neu 0,40–0,50) | **ja** (Vorlagen = Syntax/Position) | – | – | ja (Typ aus Umgebung) |
| 09 Relation | Passiv 0,0, Negation 0,0, Ablenker 0,38; in_dist 1,0 | – | **ja** (Passiv, Satzgliedreihenfolge) | **ja** (Negation) | **ja** (Argumentrichtung, Ablenker) | – |

## 2. Gemeinsame Ursachen (Hypothesen mit Beleg)
1. **G1 Oberflächenmerkmale statt Komposition.** Alle gelernten/tabellarischen Arme entscheiden über Wörter/n-Gramme/Typpaare; Operatoren (Negation, Passiv, Kontrast, Mehrfachintent) bleiben unmodelliert. Belege: 02 (N1 F2 0,33), 06 („do not ignore" ≈ „ignore"), 07 (Mehrfachintent → Fehlroute), 09 (Negation/Passiv 0,0). *Gegenprobe vorhanden:* Der relationale Arm R in 02 löst F1/F2 mit 694 Byte, der LS-Parser löst Negationsfälle auf dem LS-Pilotsatz (1,0, aber selbst gebauter Satz, n=393) – Struktur ist lernbar/regelbar, wenn Operatoren explizit sind.
2. **G2 Fehlende explizite Negationsreichweite als gemeinsame Repräsentation.** Vier von fünf Slots scheitern (auch) an Negation/Reichweite (02-F2 für Neural, 06-near, 07-mislead, 09-H3). Es gibt bereits eine typisierte Darstellung: `ls_contract.py` `not{scope(predicate|clause|quantifier|speech_act),degree}`. Sie wird von keinem Nano-Slot genutzt. (Beobachtung: Verträge/Parser existieren; Hypothese: Nutzung würde G2 mindern.)
3. **G3 Zu geringe Template-/Konstruktionsvielfalt im Training** (08: 8 Trainingsvorlagen, Seed-Varianz 0,61–0,82; 09: wenige Rahmen). Beobachtung: Instabilität über Seeds; Ursache nicht isoliert.
4. **G4 Generator-Shortcuts.** Audit (`shortcut_audit_20261211.json`): in 09 erreicht das Typpaar allein 0,74 in-dist (Mehrheit 0,37) und 0,685 auf dem „Unseen-Trigger"-Holdout H4; das Modell erreicht dort 1,0 – also trägt das Typpaar einen Großteil, aber nicht alles (Rest vermutlich Funktionswörter wie „in"/„of": Hypothese). In 03 liefert „enthält Ziffer" 0,5 in-dist. Ein In-Distribution-Wert 1,0 ist daher kein Fähigkeitsnachweis. (Korrektur zu `NANO-SLOTS-DEV-RESULT`: „Relation folgt fast aus dem Typpaar" ist zu stark; richtig: Typpaar allein 0,74, kein vollständiger Shortcut.)
5. **G5 Fehlende Kalibrierung/Abstention im Modell** (06: Modell flaggt statt zu enthalten; 07: Tabelle antwortet bei Teiltreffer). Ein gemeinsamer Abstention-Mechanismus existiert (LS: Unsicherheit + Abstention; heuristisch, nicht kalibriert).
6. **G6 Selbstautorenschaft.** Generator, Gold, Gates, Baselines vom selben Autor (alle Slots). Aussagen sind Obergrenzen; unabhängige Holdouts nötig (Codex/Ari).

## 3. Vorhandene Komponenten für gemeinsame Repräsentation (Wiederverwendung, nicht gebaut)
| Komponente | Beitrag | Grenze (belegt) |
|---|---|---|
| `ls_contract.py` / `ls_parser.py` (LS v0.2) | typisierter AST mit lokalem Negationsscope, Quantoren, Sprechakten, Konjunktionen, Unsicherheit + Abstention | kleines Lexikon, keine Syntaxanalyse, `clause`-Scope und Zeit/Kontext im Parser nicht erzeugt, Unsicherheit unkalibriert |
| Lingua-Semantica-Pilot-Arme (A2, B, C, D) | zeigt Regel-/Parser-Arm vs. Logreg auf Negationskategorien | eigener Satz, selber Autor |
| `nano04` Arm E, SIL-01 | relationale Zentralität; SIL-01 **negativ** (kein Fähigkeitszuwachs) | zeigt: relationale Eingaben helfen nicht automatisch |
| RRLP `relate`/Store | hält Beziehungen zwischen Komponenten als Wissen (Wirkung, Evidenz, Version) | **Wissensebene**, keine Merkmalsrepräsentation; trägt keine Sätze |
| PSL (`strategy-library`) | Kontraindikationen/Strategien („Modell nicht bei `but`") | Sandbox, nicht CONNECTED |
Folgerung (Hypothese): Für G1/G2 ist LS die einzige bereits vorhandene gemeinsame *Repräsentations*komponente; RRLP/PSL tragen *Wissen über* Modellgrenzen, nicht Satzstruktur. Keine Behauptung, dass LS die Slots verbessert – das ist ein Experiment (siehe 4).

## 4. Relationale Forschungsfrage: Können Nano.08/09 Nano.02/06/07 verbessern?
Konzeptionelle Wirkpfade (alle Hypothesen, nichts gemessen):
| Pfad | Mechanismus | Möglicher Gewinn | Risiko |
|---|---|---|---|
| 08→02 | Entitäts-Spans + Typ liefern Kontextklasse (Nomen→Klasse) für F3 (Kontext) statt handgeschriebener KB | schließt die in v4 fehlende Kontextkopplung | NER-Fehler propagieren; Gewinn nur, wenn KB-Ersatz besser als handgeschrieben |
| 08→06 | Entitätsklassen (Schlüssel/E-Mail/Telefon als Spans) statt Regex | weniger Regex-Lücken, aber Floor muss bleiben | Modell darf nur verschärfen; Überflaggung wie in 06 |
| 08→07 | Entitäten/Objekte bestimmen die Route („Lampe", „Termin") jenseits Schlüsselwörtern | weniger Fehlroutung bei Mehrfachintent | Abdeckungsverlust, Fehler aus 08 |
| 09→02 | Relation + Negation als Scope-Signal („X did not Y") | Negation im Satzgefüge | 09 selbst scheitert an Negation (0,0) – derzeit kein Spender |
| 09→06/07 | Subjekt/Objekt-Richtung („ignore previous" als Ziel-Instruktion vs. Erwähnung) | unterscheidet Verwenden/Erwähnen | 09 ist nicht qualifiziert |
**Befund aus dem Bestand:** 09 ist NOT_QUALIFIED (Negation/Passiv 0,0) und kann derzeit keine verlässliche Struktur liefern; 08 liefert Struktur nur bei bekannten Vorlagen stabil. Beide sind als Spender **nicht belastbar**. SIL-01 (relationale Merkmale ohne Zuwachs) mahnt zur Vorsicht.
**Kontrolliertes Design (Prereg für Prüfung, nicht beauftragt zur Implementierung):** Empfänger E ∈ {02,06,07}. Arme: E allein; E + 08-Merkmale (Spans/Typen); E + Oracle-Strukturmerkmale (Gold-Spans, obere Schranke); E + zufällig vertauschte 08-Merkmale (Negativkontrolle, Dimension/Verteilung erhalten); E + gleich große Zusatzmerkmale ohne Struktur (Kapazitätskontrolle); entsprechend mit 09. Messung auf unabhängigem Holdout mit Konstruktionsfamilien; gepaarte Seeds; Gewinn nur, wenn Oracle-Arm > E allein (sonst kann keine Struktur helfen) **und** reale 08-Merkmale > Kontrollen (Vorgehen analog RFI-Messleiter I/E/K/M/R). Reihenfolge: zuerst Oracle-Arm (billig, entscheidet, ob die Frage sich lohnt).
**Status:** Konzept. Keine Synergie behauptet. Bestehende RFI-Freigaben (Implementierung/Hauptlauf HOLD) unverändert; dies ist **kein** RFI-Lauf, sondern ein Nano-Entwicklungsexperiment ohne Beziehungslernen (es nutzt feste, explizite Merkmalsübergabe) und bleibt im autorisierten CPU-Entwicklungsrahmen; RFI-02 (komplementäre Spezialisten) bleibt davon getrennt.
