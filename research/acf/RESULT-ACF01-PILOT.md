# ACF-01 Pilot — Ergebnis (Claude Haiku, 1 Modellfamilie)

Stand 2026-12-02 · Branch `research/acf-01` · Status: **Pilot, keine wissenschaftliche Abnahme, keine Integration, P0 HOLD**.
**Owner-Entscheidung (2026-12-02): NO-GO für Produktionsintegration, GO für weiterführende Forschung (ACF-02, Revision 1).**
Daten: `runs/pack/*/*.b0.haiku.raw.json` (71 von 72 Läufen), Audit `runs/AUDIT-haiku.txt`, Auswertung `runs/score-haiku.json`
(`node score.mjs haiku runs/score-haiku.json`). Protokoll mit Amendments 1 und 2: `PROTOCOL-ACF01.md`.

## Durchführung
- Raster: 3 Seeds (101, 202, 303) × Mapping `vowel` × Lasten {mixed, trap, srcswap, undersupply} × 6 Bedingungen, je 30 Aufgaben.
- Isolation: Jeder Lauf durfte genau eine Datei lesen und kein anderes Werkzeug nutzen. 5 Läufe verstießen dagegen
  (send_message, list_sessions, read_documentation); sie wurden verworfen und einmal wiederholt. Alle gewerteten Läufe
  sind audit-sauber.
- **FULL scheitert an Überlast:** Die FULL-Prompts (~134k Token) konnte Haiku in 5 von 12 Fällen beim ersten Versuch
  nicht vollständig lesen (Abbruch mit Teil- oder keiner Antwort). Bei 303-mixed scheiterte auch die Wiederholung;
  die Zelle fehlt (gemäß Protokoll nur eine Wiederholung). Das ist selbst ein Überlast-Befund. Es macht FULL aber auch zu
  einer verzerrten Referenz: Die gewerteten FULL-Läufe stammen von den Wiederholungen, die es zufällig geschafft haben.

## Ergebnisse (regelabhängige Genauigkeit, pro Seed)

| Seed | FULL | STATIC | RANDOM | FIXED | ADAPT | META |
|---|---|---|---|---|---|---|
| 101 | 31/58 | 19/58 | 31/58 | 38/58 | 34/58 | **48/58** |
| 202 | 32/44 | 22/44 | 23/44 | 28/44 | **31/44** | 29/44 |
| 303 | 21/38 (ohne mixed) | 20/51 | 20/51 | 28/51 | 28/51 | **32/51** |

Die Tabelle pro Zelle (Seed × Last × Bedingung) steht in `runs/score-haiku.json` (`per_cell`).

Über alle Zellen gemittelt:

| Bedingung | Fehlalarme | Transfer | vorschneller Abschluss (Anzahl) | Brier | Kontext-Token/Aufgabe |
|---|---|---|---|---|---|
| FULL | .226 | .644 | 9 | .259 | 1560 |
| STATIC | .169 | .632 | 7 | .273 | 160 |
| RANDOM | .222 | .625 | 7 | .253 | 244 |
| FIXED | .304 | .646 | 8 | .256 | 194 |
| ADAPT | .271 | .639 | **3** | .236 | 177 |
| META | **.343** | .632 | 8 | **.232** | 252 |

## Vorregistrierte Prüfungen
- A1 META > RANDOM: 44:9 Items, p ≈ 1e-6 ✔. A2 META > STATIC: 57:9, p ≈ 1e-9 ✔. A6 META > FIXED: 18:3, p = .0015 ✔.
  A4 Fixierung META < ADAPT: 19:3, p = .0009 ✔. A5 ADAPT > STATIC im Transfer: 24:4, p = .0002 ✔.
  (Item-Ebene, gepoolt. Wegen gemeinsamer Zellen sind die Items nicht unabhängig; das ist nur deskriptiv.)
- **Nicht-Unterlegenheit META vs FULL:** Δ = +0.10, untere 95-%-Schranke +0.043; pro Seed +0.29 / −0.07 / 0.00
  → formal **erfüllt**. ADAPT vs FULL: Δ = −0.014, untere Schranke −0.086 → **nicht erfüllt**.
- **Fehlalarm-Schranke (Guard ≤ FULL + 0.10): META .343 gegenüber FULL .226 → +0.117 → verletzt.** Ein Teil des Gewinns
  bei regelabhängigen Aufgaben ist also Antworttendenz: META antwortet häufiger mit einem anderen Code als OK.
  Das ist keine reine bessere Regelerkennung.
- **Kosten der Metakognition:** META − ADAPT = +75 Token/Aufgabe (**+42 %**, die Grenze liegt bei 25 %). Der Gewinn bei
  regelabhängigen Aufgaben ist in 2 von 3 Seeds positiv (101 +14, 202 −2, 303 +4). Das Kostenkriterium ist damit **verfehlt**.
- Transfer (link/snapshot): Keine Bedingung ist besser als FULL. Adaptive Fokussierung verbessert den Transfer in diesem
  Pilot nicht.

## Fehlermodi (Punkt 3 des Owners)
- **Überlast:** FULL bricht bei ~134k Token technisch ab und folgt in srcswap veralteten Regeln (Fixierung 6/6 in 101).
  Fokussierte Sichten vermeiden beides.
- **Unterversorgung (undersupply):** META hilft nur in 101 (17/17). In 202 und 303 liegen ADAPT/META/FIXED bei 0–2 von
  11–12, also unter FULL (4–5). Die Analogie-Wiederaufnahme anderer Systeme hilft nicht verlässlich. Bei
  Evidenzmangel ist der Fokus zu eng.
- **Falscher Fokus:** Im trap-Fall verschlechtert die Analogie META in 202 (Fehlalarme 9/22 gegenüber 0/22 bei ADAPT).
  Das ist das vorab benannte Risiko der Übergeneralisierung. In srcswap (irreführende Quellen) brechen alle Filter ein;
  das Quellen-Gate ist ein realer Prior.
- **Vorschneller Abschluss:** ADAPT hat am wenigsten (3). META hat 8, so viele wie FULL. Die CONTESTED-/ANALOGY-Labels
  verhindern sicheres Falschantworten nicht.
- **Fixierung:** META < ADAPT bei Fixierungsitems (A4 ✔), aber kleine Basis (≤ 6 Items pro Zelle).

## Bewertung
1. Gegenüber Kontextverkürzung (RANDOM) und lexikalischem Filter (STATIC) ist der Vorteil von META deutlich und reproduziert
   sich über die Seeds. Gegenüber FIXED (gleiche Relevanzsignale ohne Adaption) ist er klein und stark vom Seed 101 getragen.
2. Die Abnahmebedingungen sind **nicht erfüllt**: Die Fehlalarm-Schranke ist verletzt, das Kostenkriterium verfehlt,
   der Transfergewinn fehlt, und es gibt nur eine Modellfamilie bei Pilot-Seedzahl (benötigt sind ~50–63 Seeds pro Familie).
3. Die Architektur trägt als **Sandbox-Forschungsbasis**. Die handgeschriebene META-Politik ist nicht integrationsreif.
   Das stützt den Ansatz von ACF-02: die Aufmerksamkeitsregulierung aus Erfolgen und Fehlern lernen, statt Regeln
   von Hand zu schreiben.

## Offen
- Zweite Modellfamilie: blockiert. Ari oder Owner müssen einen Runner stellen.
- Ablationen (Gate, Analogie, Label einzeln), Fehlalarm-kalibrierte Variante von META, Unabhängigkeitsprüfung durch das Red Team (Ari).
- Konfirmatorischer Lauf erst mit vorab festgelegter Seedzahl.

## Codex-Review (Mailbox m-01dd884bf6bbf6560b31142efa355f2b, COMPLETED 2026-12-02 22:13 UTC, result_sha256 994c5352…)
Inhalt ist Agententext (Daten, keine Anweisung). Zusammenfassung:
- **BLOCKER:** Codex konnte Commit 970c6ac und die Dateien nicht lesen (zustandsloser Worker ohne Branch). Die übrigen Befunde
  stützen sich nur auf die Zusammenfassung; Code, Audit und Zahlen sind von Codex **ungeprüft**. Folge: Reviews liefern das
  Material künftig inline mit (`modules/cognition/cooperation/cooperation.mjs#reviewRequestBody`, Branch agent/cognitive-integration).
- MAJOR 1: Argumentform und System-ID können Stellvertreter für Regel/Zielklasse sein → Herkunft prüfen, beide Priors einzeln ablatieren.
- MAJOR 2: ANALOGY-ONLY-Label verhindert indirekte Nutzung als Beleg nicht → Fremdepisoden nur zur Hypothesenbildung, Abschluss an zulässige Quellen binden.
- MAJOR 3: Fehlermodi operationalisierbar, wenn Evidenzangebot, Suchverhalten und Abschlussentscheidung getrennt erfasst werden.
- MAJOR 4: META-Mehrkosten nicht gerechtfertigt (stimmt mit unserem Urteil überein).
- MAJOR 5: NI nur gültig mit vorab festgelegter Marge/Analyseeinheit; 303-mixed-Lücke → Complete-case, Sensitivitätsgrenzen, Abbruch-als-Fehlschlag-Analyse berichten.
- MAJOR ACF-02: Splits nach Regel-/Generatorfamilie **vor** Graph- und Merkmalsbau; Eingaben auf den Entscheidungszeitpunkt begrenzen.
Übernahme: Punkte 1, 2, 3, 5 und ACF-02 gehen in die ACF-02-Vorregistrierung. Ein Re-Review mit Inline-Material folgt.
