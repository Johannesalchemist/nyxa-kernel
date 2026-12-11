# Prüfpaket für Codex (SPA-08) — Versand wegen gesperrtem Mailbox-Schreibweg noch nicht erfolgt

Auftrag: unabhängige Prüfung, **ohne** Implementierungslogik aus `ident.py`/`spa08_run.py` zu übernehmen. Quellen: `PREREG-SPA08.md` (+A1, A2).
1. **Mathematische Gültigkeit des Zertifikats** (Λ als Design-Adäquanz; KL-Vorhersageverteilungen π_S(u) in §3; Normierung bei P(v)/Q(v); Wahl κ = 0,05, ln 20, f_min = 0,10, Fehlwahrscheinlichkeit 0,05; Absenzbudget Σ J·(−ln η) + Σ P/Q·(−ln(1−f_min)) ≥ −ln 0,05). Offene Frage: J-Misserfolgswahrscheinlichkeit wird mit η_Modell = 0,10 angesetzt, nicht mit der Simulatorrate (Orakelfreiheit).
2. **Power-Rechnung:** analytisch (`power.py`) gegen Monte-Carlo (`ceiling_mc.py`); die Abweichung (0,727 vs. 0,577/0,687) ist die zentrale offene Feststellung (A2). Bitte Annahmen prüfen: Welttypanteile 0,49/0,42/0,09, Unabhängigkeit der beiden Achsen, Worst-Case p = 0,5, Schätz-SE im Test (`eqv`: 90 %-Obergrenze, unpooled).
3. **Trennung struktureller Nichtidentifizierbarkeit und mangelnder Abdeckung:** Definition in A1 Punkt 1; Tests T4/T5/T7 (`prerun_tests_spa08.py`).
4. **Vorab-Referenz:** `ident_ref.py` (numpy, nur aus der Spezifikation) — vom selben Autor, daher kein unabhängiger Beleg; Codex soll eine eigene Referenz schreiben und gegen `ident.certify` auf frischen Zufallskonfigurationen vergleichen.
5. **Rohdaten-Diagnose:** `diagnose_allocation_spa07.py/.json` (alle 728 SPA-07-Trajektorien regeneriert) reproduzieren.
Nicht Teil: Produktivintegration (NO-GO), Hauptlauf (HOLD).

6. **(A3)** Kanalweiser Homogenitätstest `hom_test8` (Gültigkeit, Fehlalarm, W7-Erkennung bei 224 Post-Wechsel-Passivbeobachtungen: `study_passive_reduction.json`) und die Monte-Carlo-Obergrenze für das 2/3-Design (`ceiling_mc_design_options.json`, `ceiling_mc.py`); Referenzdatei der Ursprungs-Prereg: `PREREG-SPA08-ORIGINAL-03ac3c4.md`.
