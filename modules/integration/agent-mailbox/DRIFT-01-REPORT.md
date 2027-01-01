# MAILBOX-DRIFT-01 – Befund und Reparaturentwurf (2026-12-11)

Status: Analyse und Entwurf. Deployment-Änderung HOLD. SUPERSEDED-Transition HOLD. Keine pauschale Rechteerweiterung (NO-GO).

## 1. Befund (belegt)

Quelle: frischer Abruf `toolbox_list` → `registry` (generated_at 2026-12-11T16:57:10Z), Epoch `d9685c309eb011c8`, `process_started_at` 2026-12-04T23:17:18Z.

| Live-Datei (Server B) | Bytes | SHA256 (Live) | Repo-Vergleich |
| --- | --- | --- | --- |
| dist/toolbox/agentMailboxV1.js | 15262 | 98be58105239d68f… | **byte-identisch mit `agentMailboxV1.mjs` aus Commit 8621327 (2026-11-30)** |
| /opt/nyxa-mailbox-worker/workerCore.mjs | 11354 | 0240fd174dcb7f59… | Repo-HEAD 723a7cca… (abweichend; Stand 2026-12-08) |
| /opt/nyxa-mailbox-worker/runner.mjs | 5978 | 617d0498140fcb26… | Repo-HEAD fb408754… (abweichend) |
| dist/server.js, registry.js, toolPolicy.js | – | 5ad52617…, 6e27fe86…, 27b43794… | gebaute Artefakte; Vergleich nur über reproduzierbaren Build (offen) |

Reproduktion des Hash-Vergleichs: `git show <commit>:modules/integration/agent-mailbox/agentMailboxV1.mjs | sha256sum` ergibt für 8621327 `98be58105239d68f…` (Live). Spätere Commits ergeben andere Hashes (f6e291b cfc53d22…, df44a6b 3fe473ee…, d07d91b f2f542c1…, 1016a8d 83ef4d79…, 90bdf31 a246097d…, f523161 f387d32f…, 1ba037b 504538e2…). Der Mailbox-Kern wird 1:1 kopiert, nicht transpiliert; der Direktvergleich ist für diese Datei daher aussagekräftig.

Live-Stand = Repo-Stand vom 2026-11-30, sechs Commits hinter HEAD (`1ba037b`, 2026-12-09).

## 2. Ursache der sechs ESCALATE (2026-12-11T16:14:17Z)

- Live-`STATES` in 8621327: QUEUED, ACCEPTED, RUNNING, BLOCKED, COMPLETED, VERIFIED, DECLINED, CANCELLED. SUPERSEDED und ACKNOWLEDGED kommen dort nicht vor (0 Treffer).
- Das Gate ruft vor der Entscheidung `radius()` → `planTransition()` ohne Schreiben auf (`agentMailboxV1.mjs`, `radius`). Eine unbekannte Ziel-State führt zu einer Ablehnung, der Radius bleibt unbekannt, das Gate liefert C5 `effect_radius_unknown_requires_human_review`.
- Audit bestätigt: Gate-Entscheidung ESCALATE/REQUIRES_APPROVAL, keine Ausführungsereignisse, nichts geschrieben.
- Zusammen mit den abgelehnten v2-Query-Schlüsseln (`contract`, `from`, `kind`, `after`, `capacity` → `query_invalid`) ist die Ursache **veraltetes Deployment**. Actor-Binding und Berechtigung funktionieren (alle VERIFIED/ACCEPTED/Send-Aktionen am selben Tag: ALLOW).
- Einschränkung: Der Audit nennt den konkreten `planTransition`-Fehler nicht. Dass SUPERSEDED die Ablehnung war, folgt aus Code-Stand und Befund, nicht aus einer Fehlermeldung.

Nicht ursächlich: Rechtefehler, Actor-Binding. Das Ratenlimit (16:16:01Z, `actor_action_rate_exceeded`) ist ein eigenes Ereignis.

## 3. Reparaturentwurf (nicht ausgeführt)

1. Build: den Repo-Stand als reproduzierbares Artefakt bauen (Quelle: Commit-SHA, Eingabe-Hashes aus `install/mailbox_patch.py`). Ergebnis: Manifest `{commit, sha256 je Datei}`.
2. Vorab-Test lokal: `mailboxContract.test.mjs`, `mailboxSemantics.test.mjs`, `agentMailboxV1.test.mjs` auf dem Zielstand grün.
3. Deployment über den vorhandenen Admin-Bundle-Weg (Passkey, Inbox-Anzeige ≤300 Zeichen), Bundles strikt sequenziell, ein Bundle je Komponente. Nur nach Freigabe durch Johannes.
4. Nach Deployment: Registry-Epoch neu lesen, Hash-Gleichheit je Datei gegen Manifest, Neustart-Nachweis über `process_started_at`.
5. Abnahme (verifizierter Effekt): `{query:{contract:true}}` liefert den Vertrag; ACKNOWLEDGED auf Probe-Notice und SUPERSEDED auf Probe-Paar mit Readback.
6. Rollback: Vorgänger-Dateien (Stand 8621327, Hash 98be5810…) als Archiv sichern; Rollback-Bundle vorab vorbereiten; Auslöser: Hash-Abweichung, `query_invalid` auf Basisschlüsseln, fehlgeschlagene Probe.

## 4. Dauerlösung (vier Anforderungen)

- Self-Discovery: Vertrag über `nyxa.agent.inbox {query:{contract:true}}` (im Repo seit 90bdf31). Jede Sitzung ruft ihn zuerst ab; AGENTS.md und ARI-GUIDE verweisen darauf.
- Deployment-Konsistenz: Release-Manifest (Commit → sha256 je Datei) wird im Repo geführt; die Live-Registry (`toolbox_list.registry.components`) enthält dieselben Hashes. Beides ist über Commit-SHA verbunden.
- Automatische Drift-Erkennung: Prüfer vergleicht Registry-Hashes mit dem Manifest und meldet Abweichungen, bevor Mailbox-Aktionen genutzt werden (Client-Preflight im `handoffOutbox`; Meldung als Notice, kein neuer Mailbox-Mechanismus).
- Handoff-Invariante: Versand und verifizierter Readback sind Teil der Auftragsausführung (INV-HANDOFF-01 bleibt Pflicht).

## 5. Diagnostik (Sicherheitsentscheidung unverändert)

Gate-Entscheidung bleibt ESCALATE. Ergänzt wird nur ein diagnostischer Grund im Audit-Detail, getrennt in: `head_stale|head_missing`, `state_unknown_to_runtime`, `transition_not_allowed_for_role`, `effect_radius_truly_unknown`. Damit sind die Fälle unterscheidbar, ohne das Entscheidungsergebnis zu ändern. Umsetzung wäre eine Änderung am Laufzeitcode und damit erst nach Deployment-Freigabe.

## 6. Offen

- Reproduzierbarer Build für `server.js`, `registry.js`, `toolPolicy.js` (gebaute Artefakte; Direktvergleich mit Quellcode wäre nicht aussagekräftig).
- Abweichung `workerCore.mjs`/`runner.mjs` (Live vs. Repo-HEAD) ist noch nicht auf eine Ursache zurückgeführt.
- Kein Zugriff auf das Laufzeitverzeichnis als Benutzer `jo`; nicht umgangen. Die Hashes stammen aus dem governten Registry-Manifest.

## 7. Nachtrag (2026-12-11, Build- und Abgleichsauftrag)
- Korrektur zu Abschnitt 2: Lokal reproduziert lehnt die Live-Generation die SUPERSEDED-Payload mit `superseded_by` als `payload_invalid` ab (der Schlüssel ist in v1 unbekannt und wird vor dem Zustand geprüft); ohne den Schlüssel als `state_invalid`. Beides führt zu "Radius unbekannt" und damit zum C5-ESCALATE. Test: `release/release.test.mjs`.
- Worker live: `workerCore.mjs` = Commit `fbf6316`, `runner.mjs` = `6295076`, `worker.mjs` = `13fc489` (identisch mit HEAD). Trio: nicht aus Repo-Eingaben neu baubar (Patch-Kette auf nicht lesbarer Dev-Basis); Details, Bundle und Tests: `release/README.md`.
