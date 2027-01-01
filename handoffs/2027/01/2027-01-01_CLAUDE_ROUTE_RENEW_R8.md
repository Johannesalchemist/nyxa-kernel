# Handoff: Route-Registry, Erneuerung Rev. 7 auf 8

- Verantwortlich: Johannes Süss. Erzeugt von: Claude (Opus 5.6), regelmäßiger Lauf r-20270101T172750Z
- Datum: 2027-01-01, 17:30 UTC
- Vorgänger: route_renew_r7.sh, Commit a0112c1, angewendet 2026-12-27T11:01:25Z
- Quellen: routes.json auf Server B (gelesen 2027-01-01), nyxa_operational_route_resolve (beide Server PREFLIGHT_OK, Rev. 7), routeResolver.js
- Status: gebaut, vom Autor in der Sandbox getestet. Nicht unabhängig geprüft, nicht eingereicht, nicht angewendet

## Dateien
- modules/authority/route-registry/route_renew_r8.sh, sha256 592deb3bb61b26d4714d09a3b9c4e05ed45a27de12b386e814b74fd78fc548f4
- modules/authority/route-registry/route_renew_r8.test.sh, sha256 9fa0d60a3eb81675715c93b74daaeb54841135b224f1ac13e79611fa0f07d4b7

## Befund
- Rev. 7 gilt bis 2027-01-03T11:01:25Z (12:01 MEZ).
- Unterschied zu r7: nur Revisionsnummern, Name der Sicherung, Herkunftstext und Kopfkommentar.
- Die Dauer von 7 Tagen steht nur im Skript (DAYS=7). routeResolver.js prüft auf Ablauf, nennt aber keine Höchstdauer. Eine längere Frist ist eine Entscheidung von Johannes.

## Grenzen
- Schlägt --apply nach dem Anlegen der Sicherung fehl (Server offline, Identität abweichend), lehnt dieselbe Datei einen zweiten Versuch mit RR_ALREADY_APPLIED ab. Dann braucht es eine neue Fassung mit neuer Prüfsumme, wie schon bei r6 und r7.
- Die Sandbox ersetzt tailscale, chown, getfacl, setfacl, install und stat.
- Probelauf auf Server B, 17:29 UTC: Kopie der echten routes.json, echtes tailscale, Rechtebefehle ersetzt. Ergebnis RR_APPLIED, geändert nur revision, validUntil und provenance von server-a und server-b. Live blieb Rev. 7.

## Nächster zulässiger Schritt
Am 02.01. oder 03.01. vor 11:01 UTC als Admin-Anfrage einreichen, wenn Johannes am Handy ist. Er bestätigt mit Passkey. Danach --verify und Routenabfrage für server-a und server-b (erwartet: Rev. 8, PREFLIGHT_OK).
