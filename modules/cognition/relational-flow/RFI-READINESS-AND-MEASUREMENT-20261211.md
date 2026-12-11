# RFI: Review-Bereitschaft RFI-01, getrennte Messung, Wiederverwendung (2026-12-11)

Status: Vorbereitung. **RFI-01 Implementierung HOLD, Hauptlauf HOLD, Produktion NO-GO. RFI-05 bleibt Architekturhypothese.** Nichts hier ist ein Lauf; ein einziges lokales Skript (`rfi05-reuse/relationshipObjectFit.test.mjs`, 6/6) prüft nur Eignung der Datenhaltung.

## 1. RFI-01 bereit für die unabhängige Designprüfung
Prüfgegenstand: `rfi01/PREREG-RFI01.md` (inkl. Amendment A1) + Fragen 1–9 in `rfi01/CODEX-DESIGN-REVIEW-RFI01.md`. Versand an Codex über die Mailbox ist nur mit gebundenem Commit/Artefakt-Hash zulässig (INV-MAILBOX-01); ein Snapshot-Passkey ist dafür nötig und wird **nicht** ohne Auftrag angefragt.
Eigene Vorprüfung (Selbstkritik, vor Codex; Selbsturteil, nicht unabhängig):
| # | Punkt | Befund |
|---|---|---|
| a | R4-Kriterium (iii) Wechselwirkungen ≥ 2. Ordnung in 2⁴-Ablation | Bei 10 Seeds und 16 Konfigurationen ist die Varianz der Summe hoch; Power für (iii) ist nicht berechnet (nur für R1). **Offen:** Power-Rechnung ergänzen. |
| b | Vorab-Erwartung (Information ≠ Verarbeitung) | In A1 präzisiert; Kontrollen H/F/A40/G/E decken Verarbeitung/Kapazität/Gedächtnis ab, **nicht** „Lernbarkeit durch Hilfsziel" (M1-Hilfsziel existiert nur im Verbund). Kontrollvorschlag: Arm A mit demselben Hilfsziel. |
| c | A40-Rechenbudget | Fair, wenn Schrittzahl vor Training aus gemessenen Kosten festgelegt wird (A1 Punkt 3); Messung der CPU-Zeit ist umgebungsabhängig → FLOPs analytisch als primär, CPU-Zeit sekundär. |
| d | τ = 0,9 fest | Kalibrierung von M3 kann schlecht sein; P3 wird dann von der Kalibrierung bestimmt, nicht von der Beziehung. Vorschlag: P3 zusätzlich bei fester Abdeckung berichten. |
| e | Seed-Unabhängigkeit | 10 Trainingsseeds, aber ein Auswertungsgenerator vom selben Autor wie Training: Selbstähnlichkeit (wie Nano.04); Codex soll Auswertungsfamilien U1–U5 unabhängig vollständig oder teilweise neu erzeugen. |
Diese fünf Punkte gehen als „Autoren-Zweifel" mit in die Prüfung; sie ändern die Prä-Registrierung nicht (nur per Amendment nach Codex-Befund).

## 2. Individuelle Modellleistung und relationale Leistungsfähigkeit getrennt
Prinzip: Ein Systemgewinn wird **nie** direkt der Beziehung zugeschrieben, sondern über eine Zerlegungsleiter, deren Stufen jeweils durch einen Arm kontrolliert sind (alle Arme aus RFI-01, keine neuen):
| Stufe | Frage | Differenz | Kontrolle |
|---|---|---|---|
| I (individuell) | Wie gut ist jedes Modell allein auf seiner **eigenen** Aufgabe (M1: Hilfsziel; M2: Zellenmenge; M3: ECE)? | absolute Werte je Modell in A | Fehlerscreen §6 (Pflicht) |
| E (Ensemble) | Gewinn durch bloße Mehrzahl | F − max(A) | F: flaches Ensemble, gleiche Ressourcen |
| K (Kapazität) | Gewinn durch „größeres Netz" | H − F | H: Monolith |
| M (Gedächtnis/Information) | Gewinn durch geteilten episodischen Speicher | G − F | G |
| R (relational) | **Verbleibender** Gewinn der Organisation | D − max(F, H, G, A40) | E (Zuordnung vertauscht), Ablation je Beziehung |
| R-Anteil | Wie viel entfällt auf Nachrichten statt auf Training | Deaktivierungsverlust (D mit Nachrichten=0) / Gesamtgewinn | Deaktivierung im Test |
Berichtsregel: Individuelle Metriken (Stufe I) und relationale Metriken (R, R-Anteil, Reparatur-/Schadensrate, Netto-Komplementarität) stehen in getrennten Tabellen; eine Verbundaussage ist ungültig, solange Stufe I nicht bestanden ist (Fehlerscreen). Relationale Fähigkeit wird zusätzlich **modellunabhängig** definiert: Ersatz eines Modells durch ein unabhängig trainiertes (RFI-05 Frage 2) misst, ob der Gewinn an der Beziehung oder am konkreten Modell hängt.
Für die Nano-Slots gilt dieselbe Trennung im späteren RFI-02: Slot-Benchmark allein (Stufe I, z. B. Nano.02 v3) vs. Verbundleistung (z. B. Nano.02 + LS-Struktur). Nano.02 v3 liefert die Stufe-I-Referenz: Konstruktionsholdout F 0,72 gepoolt, Orakel 1,0; relationaler Mehrwert wäre erst an diesen Lücken zu messen.

## 3. Wiederverwendung vorhandener Gedächtnis- und Lernkomponenten (Eignung, Tests, Lücken)
Methode: Quelltext und Tests gelesen/ausgeführt (rrlp 6/6, strategy-library 8/8, loop 28/28, continuity 14/14, regeneration 29 Tests, 0 Fehler; neu: `rfi05-reuse` 6/6). Eignung bezieht sich auf die **Datenhaltung**, nicht auf Wirksamkeit.
| Komponente | Trägt | Lücke für RFI-05 |
|---|---|---|
| `loop/store.mjs` (append-only, hash-verkettet, kinds `relation`/`episode`/`candidate`…) | Persistenz, Integrität, Provenienz, Redaktion sensibler Inhalte | kein Schema für Teilnehmerliste/Versionsbindung (FIT-5); kinds-Liste ist geschlossen |
| `rrlp.relate` (versionierte typisierte Kante, `supersedes`, `transfers_to`, Evidenzpflicht) | Beziehung als eigene Identität mit Versionen und Kontext (FIT-1/2/3) | Kante ist binär; n-äre Beziehung nur per Konvention im `context` |
| RRLP `propose/evaluateCandidate/adoptionStatus` | Promotion nur mit unabhängigem Evaluator, Gamma, Owner (FIT-4) | Layer L6 (LightNet) ist `conceptual` und bricht ab |
| `continuity` (Capture/Consolidate, governter Kandidatenspeicher) | Erfahrung über Sitzungen, Redaktion, Quarantäne untrusted | `TESTED-IN-ISOLATION`, nicht aktiviert (M10); kein Beziehungs-Typ |
| `regeneration` (Relevanz-Overlays) | reversibles Abschwächen/Wiederherstellen von Wissen | getestet nur in synthetischen CRG-Szenarien (Stufe 2 offen) |
| `strategy-library` (PSL: Graph, Kontraindikationen, `selectOrAbstain`, Evidence History) | Muster „welche Strategie/Beziehung wann" (Supra-Meta-Wissensschicht) | Arme A–F und zwölf Kategorien nicht rekonstruiert; keine Modelltransfer-Läufe |
| `loop/selfModel.mjs` | Modellgedächtnis (Fähigkeiten/Grenzen) | Runtime-Selbstmodell fast leer (Quelle ADR-0004 R1) |
Ergebnis: **Kein neuer Speicher nötig, solange die Konvention (`context.participants`, `context.transferable`) per Validator erzwungen wird** — ein Validator-Vorschlag, kein Bau: `validateRelationshipObject` über `relate`, der n-äre Teilnehmer und Übertragbarkeitsstatus verlangt. Das bleibt HOLD (keine Implementierung ohne Entscheid). Pflichtkontrolle episodisch vs. Beziehung (FIT-6) muss das Experiment liefern; der Store kann sie nicht unterscheiden.
