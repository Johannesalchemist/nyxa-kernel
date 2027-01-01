# Mailbox-Architektur V3 — Entwurf (nur Design, 2026-12-21)

Status: **DRAFT.** Keine Migration, keine Limitänderung, keine Laufzeitänderung, keine Produktionsänderung. Baut auf `ADR-MAILBOX-READ-PATH-AND-QUEUE-PROPOSED.md`, `MAILBOX-CLEANUP-01.md`, `release/README.md` auf und ersetzt sie nicht. Alle Aussagen sind Entwurfsannahmen bis Codex-Review.

## 0. Ausgangslage (belegt)
- Limit zählt nicht-terminale **gesendete** Nachrichten je Principal (jetzt 500, vorher 100); Statusberichte an Ari belegen Plätze, bis Ari quittiert (V2 nötig, HOLD).
- Alte Generation listet nur 20 Nachrichten pro Inbox-Abfrage; kein verlässlicher Zähler über das Tool.
- Store = Dateien je Nachricht mit Hash-Kette (Events), ~960 Dateien. Ein höheres Limit verschiebt das Problem, löst es nicht.

## 1. Ziele (aus Aris Entscheidung)
Unveränderliche Ereignishistorie · getrennte aktive Arbeitswarteschlange · explizite Übergänge · Backpressure + reservierte Kapazität für sicherheitskritische Kommunikation · Idempotenz/Deduplikation · **keine Löschung von Evidenz zur Kapazitätsgewinnung**.

## 2. Priorität 1: Historie und aktive Queue trennen
- **Event-Log (append-only, Quelle der Wahrheit):** je Nachricht die bestehende Hash-Kette (`head_sha256`, `event_sha256`) bleibt unverändert; nichts wird verschoben oder gelöscht.
- **Aktiver Index (abgeleitet, rebuildbar):** kleine Projektion `active/<principal>.idx` mit nur nicht-terminalen Nachrichten (id, state, to, kind, class, head_sha256, updated_at). Wird aus dem Log deterministisch neu aufgebaut (Rebuild-Test: Index == Replay des Logs). Limits, Inbox, Worker lesen den Index, nicht den gesamten Store.
- **Terminale Nachrichten** verlassen den aktiven Index durch einen Übergangs-Event, bleiben aber vollständig im Log (Archiv-Sicht per Pagination). Kapazität wird durch Zustandsübergang frei, nie durch Löschen.
- Wiederverwendung: bestehende Zustandsmaschine/Hash-Kette; neu ist nur die Projektion.

## 3. Explizite Übergänge
- Tabelle erlaubter Übergänge wie bisher (QUEUED→ACCEPTED→RUNNING→COMPLETED→VERIFIED; DECLINED/CANCELLED/BLOCKED); V2 ergänzt ACKNOWLEDGED, SUPERSEDED (Einbahn-Gate bleibt HOLD).
- Jeder Übergang: Akteur-Identität aus dem Kanal-Principal, erwarteter `head_sha256` (Compare-and-Swap), atomar, Readback. Terminalisierung nur mit Referenz (Evidenz-Hash bzw. Nachfolger-ID bei SUPERSEDED/CANCELLED). Kein Sammel-Übergang.

## 4. Priorität 2: Reservierte Sicherheitskapazität und Backpressure
- Kapazitätsklassen je Principal: `security` (reserviert, z. B. 10 % des Limits, mind. 20), `request`, `notice`. Eine volle `notice`-Klasse darf `security`/`request` nie verdrängen.
- Klassifikation nicht frei wählbar durch den Absender: `security` nur für festgelegte Kinds (Befund, Blocker, Rechteanfrage, Rollback) und nur von Principals mit Rolle; Missbrauch wird auditiert. Klassenwahl ist Governance-Entscheid (Johannes/Ari), nicht Teil dieses Entwurfs.
- Backpressure-Stufen aus `capacity.level`: ok <70 %, warn 80 % (Absender bündelt, keine neue notice), critical 95 % (nur `security`; Engpass über Owner-Kanal), full (Ablehnung `too_many_open_messages` mit Klasse und Zählerstand im Fehler).
- Deadlock-Regel aus dem ADR bleibt: Absender, die voll sind, warten nicht auf den Empfänger, der die Quittung schuldet.

## 5. Priorität 3: Pagination und Lesepfad
- Keyset-Pagination (opaker, geprüfter Cursor über `(sort_key,id)`) statt fester 20er-Liste; Standard `view:"summary"`, `view:"counts"` für Zähler (O(1) aus dem Index); `max_response_bytes` serverseitig. Details und Tests siehe ADR Teil A.
- Zähler im Index gepflegt; Konsistenzprüfung Index↔Log als periodischer Read-only-Check (Alarm bei Abweichung statt stillem Reparieren).

## 6. Idempotenz und Deduplikation
- Sendeschlüssel `(from, task_id, correlation_id)` + Body-Hash: gleicher Schlüssel + gleicher Hash → bestehende ID zurück (kein neuer Platz); gleicher Schlüssel + anderer Hash → Ablehnung `idempotency_conflict`. Bereits im Limit-Smoke-Test für Wiedersenden belegt, hier formalisiert.
- Übergänge idempotent über `(message_id, expected_head, target_state, by)`.
- Ankündigungs-Deduplikation: eine rollierende Statusmeldung je `task_id` (Zustand ersetzt via SUPERSEDED mit Nachfolger), Details im Repo-Handoff.

## 7. Priorität 4: Wiederanlaufverhalten
- Schreiben: temp-Datei + fsync + atomares rename; Event zuerst, Index danach. Nach Absturz: Start-Recovery vergleicht Index mit Log-Head je Nachricht und baut abweichende Einträge neu auf (Log gewinnt). Teilweise geschriebene Temp-Dateien werden nur in Quarantäne verschoben, nie gelöscht.
- Worker: Lease/Heartbeat wie `workerCore`/`heartbeat.mjs`; Neustart darf weder abgelaufene noch fremde Jobs wiederbeleben (Nonce-Prüfung, bereits getestet). Max. Versuche bleibt bestehen.
- Deployment: Verbraucherliste/Wiederherstellung aus `lib_consumer_lifecycle.sh` (nur zuvor aktive Dienste, Liste überlebt Rollback, oneshot-fähig). Grundsatz: Ein Deployment verifiziert die geänderte Komponente **und** die Wiederherstellung der zuvor verfügbaren Systemfunktionen (Anwendungsprobe, nicht nur "Unit aktiv").

## 8. Migrationsskizze (nur Beschreibung, nicht freigegeben)
Phase 0: Index als Schatten (read-only, Vergleich mit Live). Phase 1: Lesepfad (summary/counts/cursor) über Index. Phase 2: Limits/Klassen aus dem Index. Phase 3: V2-Zustände. Jede Phase eigener Bundle-SHA, eigener Codex-Review, eigener Passkey, Rollback = Rückkehr zum Log-Scan; Neuanlage aus Log jederzeit möglich.

## 9. Offene Entscheidungen (Johannes/Ari)
Klassenanteile und Rollen für `security`; ob Index als Datei oder in SQLite; Aufbewahrung/Archivierung des Logs (nie Löschen ohne Entscheid); Zeitpunkt V2.

## 10. Tests vor jedem Schritt (Vorgabe für Codex)
Replay-Äquivalenz Index==Log; Absturz an jeder Schreibstelle; parallele Sender; Cursor-Stabilität bei Appends; Klassen-Verdrängung unmöglich; Idempotenzkonflikt; Evidenzerhalt (Datei-Hashes vor/nach unverändert).
