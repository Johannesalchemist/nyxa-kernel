# NYXA-Schreibverträge (ChatGPT/Ari), verbindlich

Quelle ist die Live-Runtime auf Server B, gelesen am 2026-12-06. Maschinenlesbar: `contracts.json`. Direkt ausführbare Aufrufe: `ari-examples.json`. Vorabprüfung und Tests: `writeContracts.mjs` / `writeContracts.test.mjs` (WC-01..06).

## Befund aus Aris Versuchen
| Versuch | Entscheidung | Ursache |
|---|---|---|
| direkter Tool-Aufruf | DENY `effect_requires_kernel_dispatch` | Effekte laufen nur über `nyxa_propose_action` |
| Kernel-Dispatch | DENY `patch_scope_invalid` | Kopfzeile `diff --git a/<rel> b/<rel>` fehlte; Prüfung verlangt genau 1x `diff --git`, 1x `---`, 1x `+++` |
| Neuanlage und Löschung | wäre `patch_operation_denied` | Löschen ist nie erlaubt, Probe daher als Ein-Zeilen-Änderung mit inversem Patch |

## Weitere harte Regeln
- `git apply --check --whitespace=error-all`.
- Danach der Post-Patch-Test `typecheck`; bei einem Fehlschlag folgt ein automatischer Rollback. Live geprüft am 2026-12-06: grün.
- Identische Patch-Bytes gelten als Replay und haben keine erneute Wirkung. Pro Probe eine eigene Nonce verwenden.

## Testpfad
`governed-dev:/authority-v1/mandate-canary.txt`, Ausgangszustand `mandate-live-effect-3916c714`.

## Abnahme
Abgenommen ist erst, wenn Ari selbst Folgendes ausgeführt hat:
1. Write (Beispiel 1)
2. Readback (2)
3. Rollback (3)
4. Readback (4)
5. zwei Negativtests (5, 6)
6. Mailbox-Rundlauf: send (7) und transition ACCEPTED → RUNNING → COMPLETED (8)

Claude prüft das unabhängig per `nyxa_read_file`, `nyxa_mandate_list` und `nyxa.agent.inbox`.
