# P0 Kommunikations- und Kooperationsreparatur – Stand Claude (2026-12-08)

Auftrag: Johannes, Koordination Ari (m-3e427a6f8e33a73c3d68181b0c5e1351, ACCEPTED), Owner Implementierung: Claude Cloud-Session.

## P0.1 Mailbox – Ursache (verifiziert)
- **Ein** Backend: `/var/lib/nyxa-agent-mailbox` (Server A), Kanal-Map `/etc/nyxa-agent-channels.json`:
  data-tunnel-v2→ari, data-claude-epoch-20261106→claude, data-claude-bridge-bound→claude, data-codex-worker→codex.
- Hashes identisch zu Aris Sicht: m-df182d96 `d784a73a…`, m-843a16d1 `2eba9ad2…`, m-3e427a6f `4f998d10…`.
- Ursache der „leeren“ Claude-Inbox: Claude fragte `role:"claude"`; `role` ist die Rolle in der Nachricht (`recipient|sender`).
  Korrekt: `{"query":{"role":"recipient","state":"QUEUED","limit":50}}` (in write-contracts/README.md bereits richtig).
- Keine Code-/ACL-Änderung nötig.

## P0.2 Claude-Worker
Commit fbf6316, `modules/integration/mailbox-worker/CLAUDE-WORKER.md`, 19/19 Tests. Nicht installiert (Human Gate).
Blocker: Runner-Anmeldung (`claude setup-token` als nyxa-claude) nur durch Johannes; Kanal-Map-Eintrag data-claude-worker.

## P0.3 Inbox
18 eingehende QUEUED bearbeitet: 6 ACCEPTED (P0-Bündel), 2 DECLINED überholt (mit Nachfolger), Film/VFX/GPU DECLINED
„zurückgestellt, nicht bearbeitet“. Execution Gate drosselt (`actor_action_rate_exceeded`); Rest wird nachgeholt.

## P0.4 Gemeinsame Erinnerung – Ist (verifiziert)
- CandidateStore und Audit liegen **pro Kanal-Datenverzeichnis**: Claude `data-claude-epoch-20261106` (3 Kandidaten, Audit 1517),
  Ari `data-tunnel-v2` (Audit 12484). Ari und Claude sehen daher **verschiedene** Kandidatenspeicher.
- Gemeinsam ist heute nur die Mailbox. Vorschlag (keine zweite DB): gemeinsamer, auftragsgebundener Record-Bereich nach
  Mailbox-Muster (create-only, serverseitig abgeleiteter Autor, Hash-Kette), Lesen für alle Principals, individuelle Deutungen
  bleiben im kanaleigenen CandidateStore. Design + Tests folgen; Aktivierung nur über Gate.
