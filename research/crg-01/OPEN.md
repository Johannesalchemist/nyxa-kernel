# CRG-01 offene Punkte
1. **Mandat:** ce140ff8 ist abgelaufen. Ein neues Mandat kann nur Aris Kanal beantragen (`window: extended`, 7 Tage). Ari ist informiert (`m-6e90536a`); danach folgt Johannes' Passkey unter https://auth.future24.eu.
2. **Abnahme unter ce140ff8 nie abgeschlossen:** Der Canary stand am 08.12. auf dem Ausgangswert.
3. **Aris synthetische CRG-Ergebnisse** fehlen; Red Team A ist deshalb offen.
4. **Fehlende Anker:** Thinking 2.0 und NRN sind nicht im Repo; die Anbindung läuft über RRLP L3/L4, `cee.evidencePassport` und den WP3a-Store. Keine Rekonstruktion.
5. **Stufe 2:** echte kleine lokale Modelle auf Server B (CPU, Ollama vorhanden, ungeprüft), mit präregistrierten Aufgaben, Arm A′ (Placebo), Variante B2 und Untergrenze je Item. Runpod bleibt aus.
6. **Supra-Meta/LightNet:** Ausgetauscht werden sollen nur validierte Präferenzen (Evidence Passport mit unabhängigem Evaluator, ≥ 3 Seeds), freiwillig, ohne Konsenszwang. Bisher nur Konzept; ein Austauschformat ist offen.
7. **Unabhängige Prüfung** durch Codex (Design, Code, Governance).

## Update 2026-12-08 (v2)
- Thinking 2.0 and NRN: still **open architecture dependencies**. Their sources are not in the repo and are not
  reconstructed from memory. CRG integrates only through the existing interfaces (regeneration.mjs → RRLP L4 candidate).
- G meta-learner: fix the tie-break and exploration (randomised tie-break, forced exploration of the first k triggers). Needs
  scenarios with more triggers per run before G can be assessed.
- False relevance and adversarial: the trigger (reward drop / fixation) does not fire there at all. A detector for false
  relevance is a separate open item; dampening without a trigger is not measured.
- Stage 2 (real small models, CPU on B, no Runpod): prepared, not started. Needs approval: model choice (e.g. 0.5–1.5 B
  GGUF via llama.cpp), the 9 scenarios as prompt tasks, arms A/C/E/F/P, dampening as context re-weighting. A paid GPU is
  not needed.
