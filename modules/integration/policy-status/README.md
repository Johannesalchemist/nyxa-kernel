# policy.mode verständlich machen und den Schreibweg prüfen

Verantwortlich: Johannes Süss. Erzeugt von Claude (Opus 5.6), 29.12.2026, Europe/Berlin, Auftrag NYXA-MCP-REPAIR-ARCH-01.
Status: ENTWICKLUNGSNACHWEIS, **nicht installiert**.

## Ursache
`policy.mode` bewertet nur direkte Aufrufe. Werkzeuge mit Wirkung sind dort immer gesperrt und laufen über `nyxa_propose_action`. Bei Ari steht als Grund `tool_not_allowed_by_profile`; das liest sich wie eine Sperre des ganzen Schreibwegs und ist keine.

## Inhalt
- `policy_mode_patch.py`: ergänzt je Werkzeug `proposal_route` (synthetisches Gamma-Ergebnis) und `how_to_read`. Ändert keine Entscheidung und kein altes Feld. Eingangs-Hash fest.
- `channelWriteProbe.mjs <tunnel.yaml>`: liest die laufende Konfiguration und meldet, ob der Mailbox-Schreibweg eines Kanals offen ist. Exit 0 offen, 1 blockiert, 2 nicht prüfbar. Beweist die Konfiguration, nicht die Zustellung.
- `policyStatus.test.mjs`: braucht ein lesbares Runtime-`dist` (Server B oder `NYXA_DIST`).

## Review
Codex `m-adf3230e…` CONDITIONAL, danach `m-00e1f988…` GO für den Text der zweiten Fassung. Danach nur noch seine zwei sprachlichen Hinweise umgesetzt.

## Vor der Installation
Neustart der Runtime-Dienste nötig. Das Neustart-Verfahren `service-lifecycle` R5 hat noch kein zustimmendes Review. Deshalb gibt es hier bewusst kein Admin-Paket.
