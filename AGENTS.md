# NYXA Agent Protocol V0.1

## Geltung

Diese Regeln gelten für GPT, Kimi und alle weiteren menschlichen oder künstlichen Beitragsinstanzen.

## Startsequenz

1. Repository und Zielbranch bestimmen.
2. `KNOSPEL.md` vollständig lesen.
3. Relevante Dateien unter `governance/`, `decisions/` und `schemas/` lesen.
4. Verzeichnisse prüfen und fehlende Verzeichnisse vor der Operation anlegen.
5. Vor jeder lokalen Operation in das Repository wechseln.
6. Bestehende Mechanismen und Tools prüfen, bevor neue eingeführt werden.
7. Vor der ersten Mailbox-Aktion (Senden, Transition, Handoff): Abschnitt INV-MAILBOX-01 ausführen. Die Aktion ohne Preflight ist verboten.

## Teamregeln (verbindlich)

`governance/TEAMREGELN.md` lesen: zwölf Regeln und die Selbstprüfung am Sitzungsende. Danach die Arbeitsliste lesen und die nächste freie Zeile übernehmen.

## Arbeitsregeln

- Deterministische Reihenfolge.
- Architektur zuerst stabilisieren.
- Vollständige Dateien liefern, keine Ersatzfragmente.
- Keine Patch-Inseln und keine parallelen Versionswahrheiten.
- Keine impliziten Annahmen. Unbekanntes wird als `unknown` oder `unverified` markiert.
- Bestehende Commandlets, Validatoren und Workflows werden vor Inline-Workarounds verwendet.
- Produktive Daten und epistemische Bewertung bleiben getrennt.
- Kein Freeze und keine Pilotautorisierung ohne dokumentierte Entscheidung.
- Statussemantik nach `decisions/ADR-0006_STATUS_SEMANTICS.md`: Review abgeschlossen, getestet, unabhaengig verifiziert und produktiv validiert sind getrennte Zustaende.
- Vor Aenderungen an Worker, Runner, Mailbox, Shared Records oder Isolation: Lessons-Register `docs/lessons/mailbox-worker-review-lessons.json` lesen; jede Lektion behaelt ihren Regressionstest.

## INV-MAILBOX-01 (verbindlich, Mailbox-Vertrag und Drift)

Jede Agentensitzung entdeckt den gültigen Mailbox-Vertrag selbst, prüft Kompatibilität und führt autorisierte Übergaben mit verifiziertem Readback aus. Kein neuer Mechanismus: bestehende Mailbox, Handoff-Outbox und Status-Ledger.

1. Aktuellen Vertrag abrufen (`nyxa.agent.inbox` mit `query:{contract:true}`) und Registry-Epoche lesen (`toolbox_list`).
2. Drift-Preflight ausführen (`modules/integration/agent-mailbox/release/mailboxPreflight.mjs`, `runPreflight`). Zustände ACKNOWLEDGED und SUPERSEDED nur verwenden, wenn der Preflight das jeweilige Feature meldet (`allow(verdict, feature)`); `runtime.v2_states_enabled` muss true sein.
3. Autorisierte Übergaben selbstständig ausführen: Senden gehört zum Auftrag, der Readback (Nachricht sichtbar, Head-Hash, Zustand) ist Teil davon. Ohne verifizierten Readback gilt die Übergabe nicht als erledigt.
4. Bei blockierender Drift (`DRIFT_BLOCKING`, `base_ok=false`) bleibt der Auftrag dauerhaft `PENDING` in der Handoff-Outbox. Nicht umgehen, nicht wiederholt auf Verdacht senden, keine Rechteausweitung.
5. Nach wiederhergestellter Kompatibilität offene Übergaben kontrolliert mit `drain` fortsetzen. Deterministische IDs verhindern Duplikate; nichts wird doppelt gesendet.
6. Review-Aufträge nennen Commit und Artefakt-Hash (`bindingLines`). Ein Ergebnis auf abweichendem Snapshot ist `BLOCKED_STALE_SNAPSHOT` und zählt nie als Review.
7. Rollback-Grenze: Nach dem ersten ACKNOWLEDGED/SUPERSEDED-Ereignis liest die alte Generation diese Nachrichten nicht mehr. Bei der ersten Produktivabnahme keine neuen Zustände erzeugen; Rollback danach nur als getrennt autorisierte Recovery-Operation.
8. Langfristziel: Diese Invariante wird technisch erzwungen (Laufzeit meldet `runtime_release` und Drift-Diagnose serverseitig), nicht nur durch diese Anweisung.

## Herkunftspflicht

Jedes neue Artefakt muss enthalten oder über Metadaten referenzieren:

- Autor beziehungsweise verantwortlicher Mensch,
- erzeugendes System und Modell, soweit bekannt,
- Sitzungsdatum und Zeitzone,
- verwendete Quellen,
- Status der Quellen,
- epistemischen Status,
- Reviewstatus,
- bekannten Vorgänger,
- nächsten zulässigen Schritt.

## Branch- und Reviewmodell

- Agenten schreiben nicht unmittelbar auf einen gefrorenen Stand.
- Neue Arbeit erfolgt auf einem benannten Branch.
- Branchpräfixe: `gpt/`, `kimi/`, `human/`, `agent/`, `bootstrap/`.
- Handoffs werden unter `handoffs/YYYY/MM/` abgelegt.
- Architekturentscheidungen werden als ADR unter `decisions/` geführt.
- Ein Merge ersetzt keinen epistemischen Freeze.

## Konfliktregel

Bei widersprüchlichen Artefakten gilt keine automatische Neuheitspriorität. Der Konflikt wird als eigener Befund dokumentiert. Bis zur Entscheidung bleiben beide Quellen referenziert und die betroffene Freigabe ist blockiert.

## Geheimnisse und Datenschutz

Verboten sind Zugangsdaten, API-Schlüssel, private Schlüssel, `.env`-Dateien, personenbezogene Rohdaten, nicht redigierte Logs und Produktionsdatenbankauszüge.

## Abschlusssequenz

1. Validatoren und Tests ausführen.
2. Manifest und Hashes aktualisieren.
3. Handoff mit vollständiger Dateiliste schreiben.
4. Offene Blocker benennen.
5. Commit und Reviewziel dokumentieren.
