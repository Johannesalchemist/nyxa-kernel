# Handoff: JUNO-BIND-01, Korrekturen nach Codex m-9584d614

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20261230T142754Z, 30.12.2026, ab 15:27 Uhr, Europe/Berlin.
- Quelle: Codex-Prüfung m-9584d614f09d36c75b55add20c802e4c (Urteil NO, Stand 96cbbbb). Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: offen.
- Vorgänger: 054d478 (Branch agent/mcp-repair-arch-01); e6af42e (a01, a14) ist zusätzlich eingemischt, damit ein Codex-Snapshot alles enthält. Branch: agent/juno-bind-fixes-20261230.

## Befund zu Änderung
| Codex-Befund | Änderung |
|---|---|
| 5 HIGH, keine Begrenzung der Anfragen | Die Bridge begrenzt im attestierten Modus je Client-Adresse (2 je Sekunde, 40 auf einmal), Antwort 429, vor Signatur, Registry und Nonce. **Abweichung vom Vorschlag:** in der Bridge statt vor dem Proxy, weil Apache 2.4.52 auf Server B kein Modul dafür geladen oder verfügbar hat (nur mod_ratelimit, das begrenzt die Bandbreite). Der Body (höchstens 64 KiB) ist dann schon eingelesen. |
| HIGH, Rollback entfernt Include trotz fehlgeschlagener vhost-Rückgabe | Include bleibt, solange der vhost darauf verweist oder nicht lesbar ist. Marker und Protokoll bleiben bei unvollständigem Rollback. |
| HIGH, vorhersehbare .new-Datei | mktemp, Hash vor dem Tausch, atomarer Tausch. |
| MEDIUM, stop/disable scheitert, Rollback meldet Erfolg | Es zählt der Zustand danach. Läuft der Dienst noch, bleiben Unit, Programm und Daten, Ergebnis unvollständig. |
| 2 PARTIAL, fremde Ziele löschbar | Zusätzlicher Eintrag made-* nach dem Anlegen. Nur Eigenes wird gelöscht. |
| 6 PARTIAL, gleiche 403 beweisen nichts | Verify unterscheidet die Antwort der Bridge von der Seite von Apache und prüft 429. |
| 13 PARTIAL, Ablehnungen ohne Protokoll | session_unknown, session_missing und session_peer_mismatch für POST, GET, DELETE. **Offen:** eigene Protokollierung im Mailbox-Modul (agentMailboxV1.mjs) ist nicht geändert. Die Bridge protokolliert Ablehnungen des Moduls als tool_call_result. |

## Tests (Autor)
sandbox_test.sh PASS (9 Fehlerinjektionen, hängender Dienst, Symlink, gleichzeitig entstandenes Ziel, fremde vhost-Änderung), attestedTransport 9/9, actorBinding 16/16, depthFailClosed 3/3, identityChain 7/7, junoPassport 10/10, actorAttestation 14/14, junoClient 4/4. SDK 1.32.3.
Grenze: Apache, systemd und curl sind in der Sandbox nachgebildet. Der echte Weg durch Apache ist nicht belegt.

## Dateien
modules/authority/actor-binding: bridge-actor-bound.cjs, tailscaleIdentity.cjs, attestedTransport.test.mjs, SHA256SUMS (enthielt für zwei Dateien schon veraltete Werte)
modules/authority/juno-binding/deploy: juno_access_bundle.sh.tmpl, sandbox_test.sh

## Zweite Prüfung: Codex m-a80c0283 zu 682127d, Urteil NO
Geschlossen: Begrenzung der Anfragen, .new-Datei, Unterscheidung der 403-Antworten. Codex hat den Sandbox-Test selbst ausgeführt (PASS). Danach geändert, vom Autor getestet:
| Befund | Änderung |
|---|---|
| HIGH, Include in anderer Schreibweise | Include bleibt immer, wenn der vhost nicht zurückgesetzt wurde |
| HIGH, fehlendes Protokoll gilt als Erfolg | Protokoll wird geprüft; fehlt es oder ist es ungültig, ändert der Rollback nichts und der Marker bleibt |
| HIGH, ersetztes Verzeichnis wird beim zweiten Rollback gelöscht | made-* hält Gerät und Inode fest, gone-* das Löschen |
| MEDIUM, unklare Antwort von is-enabled | nur "disabled" und "inactive" oder "failed" gelten als beendet |
| PARTIAL, POST ohne Sitzung | session_missing wird protokolliert |
Eigene Protokollierung im Mailbox-Modul blockiert laut Codex die Freigabe nicht.

## Blocker und nächster zulässiger Schritt
Neuer Codex-Snapshot (Passkey durch Johannes), erst gemeinsam mit den Korrekturen aus a01 und a14 (Codex m-6904ab36, m-9afa4e91). Dann Nachprüfung. Keine Installation davor.
