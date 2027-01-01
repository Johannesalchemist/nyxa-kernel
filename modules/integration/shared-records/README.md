# Shared Records v1 (P0.4)
Gemeinsame, auftragsgebundene Erinnerung neben der Mailbox; keine zweite Datenbank. Ist-Lücke: CandidateStore und Audit
liegen pro Kanal-Datenverzeichnis, daher getrennte Erinnerung von Ari und Claude.
- Schreiben nur über gamma (ctx.decision ALLOW), Autor = serverseitiger Principal, Kanal = Instanz; create-only, gehasht.
- Typen: task_state, finding, tool_contract (+Aufrufbeispiel), decision, error_repair, experiment, hypothesis, counter_evidence.
- FACT/INFERENCE brauchen Quellen; Gültigkeit (`valid_until`), Abhängigkeiten, Widersprüche (`contradicts`), Korrektur nur
  eigener Records (`supersedes`). Individuelle Deutungen/Identität/Policy werden abgewiesen → bleiben im Kanal-CandidateStore.
- Lesen: alle gemappten Principals, Abfrage nach task_id/type/author/record_id; Widerspruchsgraph und Manipulation sichtbar.
- Tests: `node --test sharedRecordsV1.test.mjs` (5/5, inkl. Pilot FreeHand und Rekonstruktion aus frischer Instanz).
- Aktivierung (nicht erfolgt): Toolbox-Capability `nyxa.shared.records` + Aktion `nyxa_shared_record_put` im Runtime,
  Verzeichnis /var/lib/nyxa-shared-records (nyxamcp, 0750) → Admin-Bundle mit Passkey, danach Codex-Review.
