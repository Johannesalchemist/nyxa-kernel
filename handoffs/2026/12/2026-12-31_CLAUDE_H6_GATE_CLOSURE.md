# Handoff: Wächter H6 (a01), Release-Gate im Einbaupaket war unvollständig

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20261231T142752Z, 31.12.2026, ab 15:27 Uhr, Europe/Berlin.
- Quelle: eigener Befund am Paket aus Commit 4aacb69. Quellenstatus: selbst nachgestellt.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: offen.
- Vorgänger: 4aacb69 (agent/mcp-repair-arch-01). Branch: agent/h6-gate-closure-20261231.

## Befund und Änderung
| Befund | Änderung |
|---|---|
| Das Paket liefert `releaseGate.mjs` mit, aber nicht `reviewBinding.mjs`, das `evidenceVerifiers.mjs` lädt. Das Gate brach mit ERR_MODULE_NOT_FOUND ab. `--apply` hätte deshalb immer abgelehnt (H6V3_RELEASE_GATE_BLOCK), auch mit vollständigem Statusregister. Nichts wurde unsicher freigegeben, der Einbau war nur unmöglich | `reviewBinding.mjs` und das davon geladene `workerCore.mjs` sind im Paket (nur im Arbeitsordner des Gates, nicht unter /opt) |
| Der Bau merkte das nicht | Der Bau bricht ab, wenn eine Gate-Datei etwas lädt, das nicht im Paket liegt |

## Tests (Autor)
installH6v3.test.mjs 11 von 11, status-ledger 20 von 20. Der neue Test startet das Gate nur aus den Dateien des Pakets und scheitert gegen den alten Code. Nicht geprüft: echter Einbau auf dem Server, ein Gate-Lauf mit PASS.

## Dateien
- modules/integration/mailbox-worker/install/build_claude_worker_h6v3_bundle.py
- modules/integration/mailbox-worker/installH6v3.test.mjs
- handoffs/2026/12/2026-12-31_CLAUDE_H6_GATE_CLOSURE.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Blocker und nächster zulässiger Schritt
Das GO von Codex (m-73cec1f2) gilt für c013c89, nicht für diesen Stand. Nachprüfung nötig. Das Statusregister /var/lib/nyxa-status-ledger und der Benutzer nyxa-runrec fehlen auf Server B und brauchen eine Freigabe mit Passkey. Keine Installation davor.
