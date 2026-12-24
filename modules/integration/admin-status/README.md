# nyxa.admin.receipt.status (I0, read-only)
Provenance: Kandidat Ari/Codex `2e1cae2` (agent/read-only-receipt-status), Review und Integration Claude 2026-12-03.

## Review des Kandidaten (2e1cae2)
- `admin_status.py`: UUID-only Eingabe, Verzeichnis/Datei root-eigen und nicht gruppen-/welt-schreibbar, O_NOFOLLOW + dir_fd, Größenlimit, genau ein Treffer, Schema/grant_id/Hash/Status geprüft; Ausgabe nur vier Felder. 4/4 Tests grün (die gemeldeten 16 schließen die Executor-Tests ein).
- Befund (minor): DENIED-Quittungen tragen keine `grant_id` (Dateiname `…-denied-…`) und sind daher per Grant-ID nie auffindbar; `DENIED` in STATUSES ist toter Pfad. Ergebnis für abgelehnte Grants: `unknown_grant`.
- Befund (minor): STATUS-READ.md erwähnt Zeilen 1468–1480 in `dist/server.js`; live liegt die Toolbox-Dispatch bei ~721. Ohne Belang für die Funktion.
- Grenze bestätigt: `nyxa_authority_status` bleibt unverändert (Development-Lifecycle mit Actor-Check).

## Integration
- Projektion (root, oneshot + Path-Unit auf `/var/lib/nyxa-admin/receipts`): `/var/lib/nyxa-admin-status/<grant>.json`, 0640 root:nyxamcp, nur vier Felder.
- Runtime: `dist/toolbox/adminReceiptStatusV1.js` liest ausschließlich diese Projektion (UUID, O_NOFOLLOW, root-Owner, exakt vier Schlüssel); Toolbox-Capability `nyxa.admin.receipt.status`, Eingabe `{query:{grant_id}}`; Aufrufer-Gate über `principalOf(channel, map)` aus dem Mailbox-Modul; erlaubt nur `ari` und `claude`, `codex`/unbekannt abgelehnt.
- MCP-Units (nyxamcp) erhalten `ReadOnlyPaths=/var/lib/nyxa-admin-status`; Rohquittungen bleiben für nyxamcp unlesbar.
- Bundle `install/nyxa-admin-receipt-status.sh`: `--apply` (Live-Hashes gepinnt), `--verify`, `--rollback` (stellt server.js/registry.js wieder her, entfernt Modul, Drop-ins, Units, Projektion, Neustart).

## Korrektur nach Review (Ari, 2026-12-03)
Antrag 726efbf2 (Bundle 0e3bbd97, Commit ac4f4e1) nicht ausgeführt: der Dispatch rief nur `__mailboxCtx` auf, ohne `principalOf` zu prüfen.
Neu: `adminStatusForCaller` (principalOf, Allowlist ari/claude), markierter Dispatch-Block `/*ARS-DISPATCH-BEGIN/END*/`;
`dispatch_check.mjs` führt genau diesen Block aus dem Live-`server.js` als nyxamcp mit der Live-Kanalkarte aus (ari/claude → vier Felder; codex → `caller_not_permitted`; unbekannt → `caller_unauthenticated`; Kanalkarte untrusted → Fehler). Teil von `--verify`.
