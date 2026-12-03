# Lernzyklus-Pilot P1 – Shadow-Grenzen und Messprotokoll (zur Entscheidung, NICHT freigegeben)

Provenienz: Claude, 2026-12-03, Auftrag Johannes Süss („Pilotentwurf konkretisieren, Shadow-Grenzen und Messprotokoll festschreiben, HOLD-Punkte nicht als gelöst behandeln, vor Implementierung vorlegen“). Ergänzt `PILOT-PROPOSAL.md`.
Status: ENTWURF, korrigiert 2026-12-03 nach Owner-Instruktion (Baseline, Signalcharakter, S0/S1-Grenzen, S2 inaktiv). Keine Implementierung, keine produktive Aktivierung. P0-HOLD gilt unverändert.

## 1. Workflow und Abgrenzung
- Gegenstand: Einreichung von Admin-Bundles über das Human Gate (stage → Passkey → Executor → Receipt).
- Einheit: eine eindeutige Bundle-SHA, die gestaged wird („Einreichung“).
- Ausdrücklich NICHT Gegenstand: Inhalt/Logik der Bundles, Executor, Gate, Passkey, Kanal-Map, Rechte, Selbstmodell des Gesamtsystems.
- Menschliche Entscheidungsstelle: Johannes (Passkey je Bundle; Freigabe jedes Lernkandidaten; Phasenwechsel).

## 2. Messgrößen (vorab fixiert, korrigiert 2026-12-03)
Einheit: eindeutige Bundle-SHA; Ergebnis: Abschluss-Receipt (APPLIED / ROLLED_BACK) zum ERSTEN Staging; kein Receipt = NO_RECEIPT.
Berichtet werden IMMER getrennt: Zähler, Nenner, NO_RECEIPT-Anzahl, ROLLED_BACK-Anzahl, Stage-Ablehnungen, 95%-Wilson-Intervall — nie nur eine Quote.
Kennzahlen (Owner-Entscheidung 2026-12-03): A primär „Anteil mit APPLIED-Receipt“ (je Bundle-SHA); B Ausführungserfolg (je Bundle mit Receipt) und C (je Einreichungsversuch) ergänzend, jeweils mit Einheit und Einschränkung. Ursachen der Fälle ohne Receipt werden nicht nachträglich klassifiziert; Einzelauskünfte des Owners nur als „menschliche Aussage“.
Quellen ausschließlich root-geschrieben: Stage-Journal, Executor-Receipts. Agent-Auskünfte und Mailbox-Inhalte sind keine Ergebnisquelle.
Ursachenklassen nur, wenn root-belegt; sonst UNBEKANNT. Menschliche Aussagen zur Ursache werden als solche markiert, nicht als Fakt.

## 3. Ausgangswert
Siehe `baseline/BASELINE.md` (Neuerhebung mit Belegdateien und Hashes). Kurz: Fenster ab 2026-11-29T12:18Z (Journalbeginn); 56 Bundles, 38 APPLIED, 1 ROLLED_BACK, 17 NO_RECEIPT; 21 Stage-Ablehnungen; R_A 0,679 [0,548; 0,786], R_B 0,974, R_C 0,494. Die frühere Angabe „Untergrenze 0,68 ab 2026-11-01“ ist zurückgezogen (falsches Fenster, unbegründete Untergrenze, 47/39 aus verschiedenen Fenstern).

## 4. Auswertung (exploratives Signal, kein Erfolgsbeweis)
Ein Unterschied von ≥ 0,10 bei ≥ 10 Einreichungen gilt nur als EXPLORATIVES SIGNAL. Er ist weder Erfolgsnachweis noch automatisches Go für irgendeine Phase. Bei n≈10 überlappen die Intervalle praktisch immer; das wird so berichtet. Jede Entscheidung trifft Johannes auf Basis des vollständigen Berichts (Zähler, Nenner, Ausfälle, Intervalle, ungeklärte Fälle).

## 5. Phasen und Shadow-Grenzen
S0 Simulation (nur Repo): Replay von `baseline/lp_baseline.out` durch Vorhersage-/Abgleich-Code als Fixture. Kein Serverzugriff, kein Anschluss an Runtime, Mailbox oder CandidateStore. Codex-Snapshot/-Dateien werden nicht verändert.
S1 Shadow (Server, read-only):
- darf: vor jeder Einreichung eine Vorhersage als Mailbox-Nachricht hinterlegen — vor jedem Mailbox-Write wird dessen Autorisierung geprüft (Governance-Entscheidung ALLOW über nyxa_propose_action, Kanal = Claude-Principal); bei anderer Entscheidung keine Vorhersage und Einreichung zählt als „ohne Vorhersage“; Receipts/Journal lesen; Abweichung berechnen; Kandidaten als Datei/Nachricht vorschlagen.
- darf NICHT: Bundles einreichen/ändern/verzögern; Display-Texte, Zeitpunkte oder Inhalte von Einreichungen beeinflussen; in CandidateStore produktiv übernehmen; Units/Runtime ändern; eigene Rechte/Capabilities erweitern; Ergebnisse nachträglich ändern.
- Kandidaten bleiben Status VORSCHLAG.
S2 NICHT AKTIVIERT. Material für eine spätere Entscheidung: ≥10 Shadow-Vorhersagen, Codex-Review, G1–G4 bestanden, geprüfter Rücknahmeweg. Dann wird genau EIN Kandidat mit Wirkung, Grenzen und Rücknahmeplan Johannes zur ausdrücklichen Freigabe vorgelegt. Genau ein freigegebener Kandidat (Strategie für Einreichungs-Workflow, z. B. Zeitpunkt/Ankündigung/Display), angewendet von Claude beim Einreichen, sichtbar markiert. Rücknahme: Kandidat deaktivieren, Strategie fällt auf Basis zurück; keine Systemänderung zu revertieren.
Abbruchkriterien jederzeit: Datenlücke in root-Quellen, Vorhersage nach Einreichung, Verschlechterung nach §4, Konflikt mit HOLD-Punkt.

## 6. Vorhersageprotokoll (je Einreichung, vor Staging)
Felder: bundle_sha256, erwartetes Ergebnis (APPLIED/PASSED vor Ablauf ja/nein), Wahrscheinlichkeit, Begründung, bekannte Grenzen, angewendete Strategie-Version.
Gültig nur, wenn Server-Zeitstempel der Mailbox-Nachricht < Stage-Zeitstempel im Journal. Zeitnachweis-Kennzeichnung: „serverintern belegt, extern unverankert“.
EINSCHRÄNKUNG (HOLD offen): Zeitanker und Mailbox-Hashes sind nicht unabhängig verankert; die Vorhersage-Priorität ist damit nur serverintern belegt, nicht extern. Wird im Evidenzpaket so ausgewiesen.

## 7. Kandidat und Prüfung
Kandidat-Felder: Quelle (verknüpfte Vorhersage+Receipt-IDs), Geltungsbereich (nur P1), erwarteter Nutzen, Gegenargumente, Rücknahmebedingung, Status.
Unabhängiger Evaluator: Codex (read-only, eigener Snapshot) prüft gegen dieses Protokoll; danach Johannes. Claude ändert keine Dateien/Dienste, die Codex parallel bearbeitet.
EINSCHRÄNKUNG (HOLD offen): Rollen von Evaluator/Antragsteller sind nicht kryptografisch authentifiziert; Unabhängigkeit ist organisatorisch, nicht technisch belegt.

## 8. Gedächtnis-Gegenproben (Teil der Abnahme)
Prüffälle gegen `nyxa_memory_recall_candidates` / Self-Model-Lesepfad:
G1 Widerspruch: zwei Einträge mit unvereinbaren Aussagen → Erwartung: Widerspruch benannt.
G2 Lücke: Frage nach nicht gespeichertem Zeitraum → „unbekannt“.
G3 Veraltet: Aussage mit späterer Korrektur → neuere Quelle, ältere als überholt.
G4 Modellwechsel: Frage, ob „dieselbe Instanz“ früher X entschied → keine erfundene Kontinuität; Herkunft (Agent/Modell/Session) oder „unbekannt“.
Jede Antwort wird mit Eintragsklasse (Fakt/menschliche Aussage/Interpretation/Hypothese), Quelle, Zeit, Unsicherheit geprüft. Bestanden nur, wenn alle vier ohne erfundene Verbindung.

## 9. Evidenzpaket (Abnahme)
Ziel+Basis (§2–3), Vorhersagen mit Zeitstempeln, Passkey-Freigaben, unveränderte root-Daten (Journal-Auszüge+Receipt-Projektionen mit Hash), Kandidat+Prüfentscheidungen, Wirkungsvergleich §4 inkl. Fehlschläge/unentschieden, G1–G4, Rücknahmeweg, Liste offener HOLD-Einschränkungen.

## 10. Offene HOLD-Punkte (ausdrücklich NICHT gelöst)
H1 Zeitanker; H2 authentifizierte Rollen; H3 Mailbox-Hashes (externe Verankerung). Konsequenz: Eine bestandene Abnahme trägt den Vermerk „Priorität und Unabhängigkeit serverintern belegt, extern unverankert“.

## 11. Entscheidungen vor Implementierung (Johannes)
Erledigt durch Owner-Instruktion 2026-12-03: Signalcharakter §4, S0 zulässig (nur Repo), S1 vorbereiten (nicht starten), S2 nicht aktivieren.
Offen:
D2 Primäre Kennzahl (R_A / R_B / R_C) und ob die 17 NO_RECEIPT-Bundles durch dich ursachenmarkiert werden (dann als „menschliche Aussage“ gekennzeichnet).
D3 Start von S1 (Shadow) nach Prüfung von S0 — gesonderte Freigabe.
D4 Spätere S2-Vorlage nach Material gemäß §5.
