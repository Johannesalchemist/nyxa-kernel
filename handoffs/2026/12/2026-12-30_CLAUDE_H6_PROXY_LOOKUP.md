# Handoff: Wächter H6 (a01), Korrektur nach Codex m-5c0e6bba

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20261230T202746Z, 30.12.2026, ab 21:27 Uhr, Europe/Berlin.
- Quelle: Codex-Prüfung m-5c0e6bba952e856693bcfc1486e61b3a zu 1bbf008 (Urteil NO-GO). Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: offen.
- Vorgänger: 1bbf008. Branch: agent/h6-proxy-lookup-20261230.

## Befund zu Änderung
| Codex-Befund | Änderung |
|---|---|
| OPEN HIGH: `proxy_group_ok()` nimmt nach dem Anlegen die Antwort 2 (nicht vorhanden) an, obwohl die Gruppenliste ein fremdes Mitglied zeigt | `identities_ok()` setzt `MUST=1`. Dann gilt Antwort 2 als gescheiterte Abfrage. Nur vor dem Anlegen bleibt sie zulässig |
| gleiche Lücke in `account_ok()`, von Claude dabei gefunden | dieselbe Sperre |

Die beiden anderen Befunde (Manifest, Abschlussmarke) hat Codex geschlossen.

## Tests (Autor)
installH6v3.test.mjs 10 von 10. Der neue Fall scheitert gegen den alten Code. Grenze: getent, id und passwd sind nachgebildet, echtes NSS und systemd sind nicht geprüft.

## Dateien
- modules/integration/mailbox-worker/install/build_claude_worker_h6v3_bundle.py
- modules/integration/mailbox-worker/installH6v3.test.mjs
- handoffs/2026/12/2026-12-30_CLAUDE_H6_PROXY_LOOKUP.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Blocker und nächster zulässiger Schritt
Offen bleiben die Befunde aus m-3bb3e804 (a14: A, B, D NO-GO) und m-0c74b307 (a17: NO). Danach ein gemeinsamer Codex-Snapshot (Passkey durch Johannes) und Nachprüfung. Keine Installation davor.
