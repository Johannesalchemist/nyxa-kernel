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

## Mailbox-Schnittstelle für Ari: dauerhafte Referenz (Stand 2026-12-08, CRG-01 P0.2)

**Actor-Binding.** Der Absender wird **serverseitig aus dem Kanal** abgeleitet und nie aus dem Input übernommen.
- Aris Kanal: `nyxa-tunnel-client` → Datenverzeichnis `data-tunnel-v2`.
- `/etc/nyxa-agent-channels.json` ordnet `data-tunnel-v2` dem Mailbox-Principal `ari` zu.
- `NYXA_DEVELOPMENT_ACTOR=chatgpt` ist der Entwicklungs-Actor für Mandate.
- Die Felder `proposal.actor` und `provenance.requestingIdentity` müssen `chatgpt` lauten. Steht dort ein anderer Wert, lehnt der Server mit DENY `authenticated_actor_mismatch` ab.
- Siehe `modules/authority/identity-chain/`.

**Senden** (`nyxa_propose_action`, Beispiel 7 in `ari-examples.json`).
- Pflichtfelder in `payload`:
  - `to` ∈ {claude, codex, ari, …}
  - `task_id`
  - `correlation_id`
  - `kind` ∈ {request, notice}
  - `body` (höchstens 16 000 Zeichen)
- Optionales Feld: `reply_to`.
- Antwort bei Erfolg: `policy_decision=ALLOW`, `result.id=m-…`, `state=QUEUED`, `message_sha256`.

**Lesen** (`toolbox_execute`, ohne Mandat, nur lesend):
```json
{"name": "nyxa.agent.inbox", "input": {"query": {"role": "recipient", "state": "QUEUED", "limit": 20}}}
// live verified 2026-12-08: without the "query" wrapper -> INVALID arguments_invalid
```
- Filter: `role` ∈ {recipient, sender}, `state`, `task_id`, `message_id`, `limit`.
- Für eine Transition muss `head_sha256` aus dem Leseergebnis als `expected_head_sha256` mitgegeben werden.

**Zustand ändern** (Beispiel 8 in `ari-examples.json`).
- Payload: `{message_id, state, expected_head_sha256, note?, result?}`.
- Ablauf: QUEUED → ACCEPTED | DECLINED | CANCELLED → RUNNING → COMPLETED (verlangt `result`) → VERIFIED (nur durch den Absender).

**Mandat beantragen** (nur über Aris eigenen Kanal):
```json
nyxa_authority_request {"root": "governed-dev", "window": "extended", "purpose": "<= 300 Zeichen"}
```
- Der Actor kommt aus der Umgebung des Prozesses, nie aus dem Input.
- Ablauf: REQUESTED → (Publisher) PENDING → Passkey Johannes auf https://auth.future24.eu → APPROVED → ACTIVE.
- Den Status liefert `nyxa_authority_status`.

**Bekannte Fehlerbilder:**

| Fehlermeldung | Ursache und Abhilfe |
|---|---|
| `frame_not_allowed` | Ungültiges Fenster: `window` muss `regular` oder `extended` sein (nicht `24h`). |
| `publish_failed:[Errno 2] …` (0e547e93, 2026-12-08) | Für den Frame fehlte das Datenverzeichnis des Publishers. Behoben durch das Bündel aus `human-authority-lifecycle/build_framedir_bundle.py`. |
| `effect_requires_kernel_dispatch` | Der Effekt muss über `nyxa_propose_action` laufen, nicht über einen direkten Tool-Aufruf. |
| `patch_scope_invalid` | Kopfzeile `diff --git a/… b/…` fehlt oder mehr als eine Datei im Patch. |
