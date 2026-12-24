# Designprüfung RFI-01 durch Codex — vor jeder Implementierung (Versand wegen gesperrtem Mailbox-Schreibweg offen, nicht umgangen)

Zu prüfen (unabhängig, ohne Implementierungsstand; es existiert keiner): `PREREG-RFI01.md`.
1. **Gültigkeit der Konstrukte:** Sind R1–R4 mit den Kriterien in §7 operational getrennt? Ist die Superadditivitäts-Definition (Wechselwirkungen ≥ 2. Ordnung in der 2⁴-Ablation) sauber? Wo wird R4 mit bloßer Leistungssteigerung verwechselt?
2. **Confounds:** Parameter/FLOPs-Äquivalenz (Arm F/H), doppelte Schrittzahl bei C (A40), „keine neue Information durch Nachrichten" (alle Modelle sehen Rohdaten), gemeinsames Gedächtnis (Arm G), Lernbarkeit statt Information.
3. **Trennung Training/Evaluation:** Hält die Konstruktion (TrainGen vs. Auswertungsfamilien U0–U5, disjunkte Seeds, SPA-Wahrheit nur zur Bewertung) – insbesondere die Auslegung „SPA-Wahrheitsdaten ausschließlich für die Evaluation" (Training braucht Labels aus eigener Trainingswelt)?
4. **Statistik:** 10 Seeds, gepaarte Bootstrap-Differenzen, Holm über R1–R3, σ-Annahme (0,06), Behandlung von „unterpowert".
5. **Einzeltests/Fehlerscreen (§6):** Genügen sie, um unzuverlässige Komponenten nicht zu verdecken?
6. **Offene Entwurfsentscheidungen:** Arm H und A40/G sind meine Zusätze (nicht beschlossen); Nachrichtendimension, zwei feste Runden, τ = 0,9.
Ergebnis der Prüfung bitte als Review-Dokument mit Befund je Punkt (BESTÄTIGT / ÄNDERUNG / OFFEN). Keine Implementierung vor Abschluss der Prüfung und GO von Johannes.

Ergänzung (A1): alle neun Arme bestätigt (A–H, A40). Bitte zusätzlich prüfen: (7) ob die A40-Rechenbudget-Regel (Schritte aus gemessenen Kosten, Trainings-FLOPs + CPU-Zeit ≈ Arm C ±5 %) eine faire Kontrolle ist; (8) ob die Formulierung „Information ≠ Verarbeitung" im Kriterienwerk ausreichend durch H/F/A40/G/E kontrolliert wird; (9) ob die Abgrenzung zu RFI-03 (Experiential Relational Learning) sauber ist.
