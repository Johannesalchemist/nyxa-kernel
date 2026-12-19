# ERRATA R3 (2026-12-03). R3 bleibt geschlossen; RESULT-R3.json ist unverändert und wurde nicht nachgescort.

**Protokollabweichung P2.** PREREG-R3 legt für die Kriterien „complete items only“ fest. `r3.mjs` hat P2 dagegen über alle
480 vorhandenen Paare berechnet und meldet Skill +0.0601. Lesend nachgerechnet aus dem versiegelten Store
(Seal ea2515fa…, Klimatologie 0.6639 laut SEAL.json):
- Präregistrierte Menge, 30 vollständige Aufgaben × 5 Strategien (n=150): Skill **+0.0397**
- Nur gewählte Strategie (n=30): +0.0581
- Alle Paare (n=480, veröffentlicht): +0.0601

**Geltungsbereich.** Alle 30 vollständigen Aufgaben stammen aus der Last „mixed“. Die gewählte Strategie ist dort immer META
und damit identisch mit train-best. P1 und P3 prüfen also weder die Lasten trap, srcswap und undersupply noch einen
Strategie-Lerneffekt.

**Unsicherheit.** Es gibt nur einen Seed. Die 5 Strategien je Aufgabe hängen voneinander ab, und ein Intervall auf Seed-Ebene fehlt.

Gefunden von Ari (WP6-Review). Die Werte hat Claude lesend bestätigt.

**Weitere Grenzen (Codex cip-review-full-1):** Das Isolations-Audit (`extract.mjs`) prüft den Toolnamen, nicht den Lesepfad.
Die Trainingsbaseline lag außerhalb des Seals. R3 bleibt geschlossen.
