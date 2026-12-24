# S0-Ergebnis (Simulation, nur Repo) — 2026-12-03

Provenienz: Claude, nach Owner-Entscheidung 2026-12-03 („A primär, B/C ergänzend; zuerst Doppel-Einreichung und Nenner C prüfen; dann S0 nur im Repo; S1 gesondert; S2 inaktiv; HOLD bleibt“).
Kennzeichnung: SIMULATION. Kein Serverzugriff, keine Mailbox, kein CandidateStore, keine Runtime. Kein Produktivnachweis.

## Vorab-Prüfungen (baseline_count.py sha 86e7dc27…, Ausgabe sha 35e28e12…)
- Doppel-Einreichung 09799cd8: Requests 3a2d7162 (t=1795955503) und 4e09a4df (t=1795962064); einziges Receipt t=1795956326 liegt ZWISCHEN beiden → per Zeitregel der ersten Einreichung zugeordnet; zweite Einreichung ohne Receipt. Einschränkung: Zeitregel, keine ID-Zuordnung (Receipts ohne request_id). Keine Receipts mit mehrdeutiger Zuordnung (L = []).
- Nenner C korrigiert: Einheit = Einreichungsversuch (57 Stage-Requests mit Bundle + 21 Stage-Ablehnungen ohne Bundle = 78), Zähler = Versuche mit zugeordnetem APPLIED-Receipt = 38 → 0,487 [0,379; 0,596]. Frühere 38/77 mischte Bundles und Versuche — zurückgezogen.

## Kennzahlen (Fenster ab 2026-11-29T12:18Z)
- A (primär) „Anteil mit APPLIED-Receipt“, Einheit eindeutige Bundle-SHA, Receipt zur ersten Einreichung: 38/56 = 0,679 [0,548; 0,786]; ROLLED_BACK 1; ohne Receipt 17 (Ursache nicht root-belegt, kann bewusste Nichtfreigabe sein). NICHT „Anteil erfolgreicher Änderungsvorhaben“.
- B (ergänzend) Ausführungserfolg, Einheit Bundle mit Abschluss-Receipt: 38/39 = 0,974 [0,868; 0,995].
- C (ergänzend) Einheit Einreichungsversuch: 38/78 = 0,487 [0,379; 0,596].

## S0-Lauf (`s0/s0.mjs`, Tests `s0.test.mjs` 4/4)
Pfad: Vorhersage (Beta(1,1), nur vor dem Vorhersagezeitpunkt aufgelöste Ergebnisse) → Hash-Kette der Vorhersagen → Ergebnis aus Fixture → Abweichung.
- n = 56, APPLIED 38. Brier Modell 0,2432 gegenüber naiv 0,5 → 0,2500. Praktisch kein Unterschied.
- 18 Abweichungen (|p − y| > 0,5) = genau alle 18 Nicht-APPLIED-Fälle (17 ohne Receipt, 1 ROLLED_BACK). Der Prädiktor kennt nur die Grundrate; er kann Ausfälle nicht unterscheiden.
- Letzte Vorhersage (87abe1fe): p = 0,731, sd 0,061, Basis 50 aufgelöste Fälle.

## Abweichungen / Einschränkungen
- Kein diskriminierendes Signal. Erwartbar: die root-Daten enthalten keine Merkmale vor der Einreichung (nur Zeit, Hash, Dateiname). Ein Lernkandidat ließe sich aus S0 nicht begründen; es wird keiner vorgeschlagen.
- Annahme: „ohne Receipt“ gilt nach 24 h als aufgelöst (Gate-Ablauf ist nicht root-protokolliert).
- Hash-Kette ist simulierte Versiegelung, kein Zeitanker (H1–H3 bleiben HOLD).
- Folgerung für S1 (zur Entscheidung, nicht umgesetzt): Shadow-Vorhersagen brauchen vor der Einreichung erfassbare Merkmale (z. B. Einreichungszeit relativ zu deiner Verfügbarkeit, Ankündigung im Chat ja/nein, Bundle-Typ). Ohne sie misst S1 nur die Grundrate.
