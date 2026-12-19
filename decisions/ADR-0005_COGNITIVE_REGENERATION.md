# ADR-0005 – Cognitive Regeneration & Governed FreeHand (PROPOSED)

Datum 2026-12-08 · Autor Claude Code · Status PROPOSED (Sandbox/Shadow) · Freigabe Johannes

## Entscheidung
1. Regeneration läuft als reversible, kontextgebundene, zeitbegrenzte **Relevanz-Overlays** (`relevance_overlay`) im bestehenden WP3a-Store.
   - Gedächtniseinträge, Relationen und Basisgewichte werden nie verändert oder gelöscht.
   - `restore` und der Ablauf eines Overlays stellen das Ausgangsgewicht wieder her.
2. Geschützte IDs (Identitätskern, Autorität, Mandat, Policy, Gamma, Governance, Axiome) sind nicht absenkbar. Overlay-Faktoren sind ≤ 1, eine Verstärkung über Overlays ist also unmöglich.
3. **Detektoren:** Fixierung, Kontamination und Überlast; deterministisch, Schwellen explizit.
4. **Meta-Learning:** Beta-Posterior je Strategie. Gelernte Präferenzen werden nur als RRLP-L4-Kandidaten vorgelegt (unabhängige Prüfung + γ), nie selbst übernommen.
5. **Governed FreeHand:** offener Denkmodus ohne Werkzeuge, ohne Schreibzugriff und ohne Rechte.
   - Er liefert nur Evidenz.
   - Er editiert nur seine eigene Kontextsicht.
   - Ein Meter begrenzt Schritte, Kontext und Kosten.
6. **Keine produktive Aktivierung.** Die erste Datenlage spricht nicht für die 20-%-Regel und nicht für FreeHand als Standard (`research/crg-01/RESULTS.md`).

## Verworfen
- FreeHands Bash-Harness: Ausführung ohne Sandbox widerspricht „Governance ahead of Capability“.
- Löschen oder Vergessen von Erinnerungen.
- Eine eigene Thinking-2.0-Parallelarchitektur; Thinking 2.0 ist im Repo nicht vorhanden und bleibt eine offene Abhängigkeit.
