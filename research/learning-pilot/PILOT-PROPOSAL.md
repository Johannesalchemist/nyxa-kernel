# Lernzyklus-Pilot – Bestandsaufnahme und Vorschlag (Entwurf, nicht freigegeben)

Provenienz: Claude, 2026-12-03, Auftrag „Handoff: nachgewiesener Lernzyklus“ (Johannes Süss). Status: VORSCHLAG. P0-HOLD bleibt bestehen.

## Live-Befund Server B (read-only, 2026-12-03 ~14:00Z)
- Runtime `dist` referenziert `memory/candidateStore.js`, `dreamTrigger.js`, `epistemic/*`. Kein Treffer für `modules/cognition/loop` (prediction/selfModel/taxonomy) und `strategy-evolution` → Lernschleife ist **nicht produktiv angebunden** (getestet nur im Repo/Codex-Snapshot).
- Keine laufende systemd-Unit für loop/learning/strategy.

## Vorgeschlagener Pilot-Workflow: Human-Gate-Bundle-Einreichung
- Wiederkehrend, risikoarm (Einreichung führt nichts aus), Ergebnis unabhängig vom Agenten beobachtbar: Executor-Receipt (root) bzw. 4-Felder-Projektion `nyxa.admin.receipt.status`.
- Ziel: Anteil eingereichter Bundles, die vor Ablauf freigegeben werden UND `APPLIED/PASSED` erreichen, ohne Nachreichung.
- Zulässige Aktionen des Lernpfads: nur Vorhersage schreiben, Kandidat vorschlagen. Keine Änderung an Executor, Gate, Rechten.
- Menschliche Entscheidungsstelle: Johannes (Passkey; Freigabe jedes Strategie-Kandidaten).

## Ausgangswert (vorläufig, ab 2026-11-01)
- 57 Einreichungen (stage journal), 47 ausgeführt: 46 APPLIED/PASSED, 1 ROLLED_BACK/FAILED; ~10 nicht ausgeführt (abgelaufen/abgelehnt, z. B. 28ee574e heute).
- Vor Pilot noch nötig: Klassifikation der 10 nicht ausgeführten nach Ursache (Ablauf, Ablehnung, Ersetzung).

## Offene Entscheidungen (Johannes)
1. Pilot bestätigen oder Alternative benennen.
2. Erfolgskriterien/Schwellen für Verbesserung/Verschlechterung/unentschieden.
3. Wo Vorhersagen manipulationssicher abgelegt werden (Vorschlag: Mailbox-Nachricht mit Server-Zeitstempel + Hash vor Einreichung).
4. Verhältnis zum HOLD (Zeitanker, authentifizierte Rollen, Mailbox-Hashes) – Shadow-Phase ohne produktive Aktivierung zulässig?
