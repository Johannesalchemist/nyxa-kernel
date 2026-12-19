# Identitätskette und Entwicklungs-Autorisierung (verbindlich)

Stand 2026-12-06, live auf Server B verifiziert (`live-check.sh`, exit 0).

## Kette für ChatGPT / Ari

| Glied | Quelle | Wert |
|---|---|---|
| Transport | `nyxa-tunnel-client.service` → `/opt/tunnel-client/nyxa-readonly.yaml`, Kanal `main` | OpenAI-Tunnel |
| Kanal / Datenverzeichnis | `NYXA_DATA_DIR` im Startbefehl | `data-tunnel-v2` |
| Mailbox-Principal | `/etc/nyxa-agent-channels.json` | `ari` |
| Authority-Principal | `NYXA_DEVELOPMENT_ACTOR` im Startbefehl (Prozessbindung, nie Eingabe) | `chatgpt` |
| Execution Identity | dieselbe Prozessbindung (`proposal.actor` muss übereinstimmen, sonst `authenticated_actor_mismatch`) | `chatgpt` |
| Mandat | Authority V2, Frame `nyxa-dev-frame-v2-<root>-<window>-chatgpt` | z. B. Mandate vom 2026-12-05 |

**„ari“ und „chatgpt“ benennen dieselbe Instanz in zwei Namensräumen** (Kommunikation vs. Autorität). Das ist korrekt, es wird keine neue Identität angelegt.

## Korrekter Aufruf

`nyxa_authority_request { root: "governed-dev" | "silicon-dev", window: "regular" (24 h) | "extended" (7 Tage), purpose }`

- Den Akteur gibt der Aufrufer nie an.
- Nur der gebundene Kanal selbst kann für sich anfragen. Claude kann kein Mandat für chatgpt stellen und umgekehrt.
- Danach bestätigt Johannes einmal per Passkey unter https://auth.future24.eu. Publish, Discover, Claim und Aktivierung laufen serverseitig.

## Ursache von `frame_not_allowed` (2026-12-06)

- `window: "24h"` ist kein Fenstername. `frameAllowed("nyxa-dev-frame-v2-governed-dev-24h-chatgpt")` liefert live `false`, mit `regular` bzw. `extended` liefert es `true`.
- Dieselbe Ablehnung kommt bei einer Root außerhalb der Frame-Familien und bei einem Akteur außerhalb `families.actors`.
- Es gibt keine `/opt/nyxa-authority-v1/families.json`, also gilt die DEFAULT-Registry in `authority/families.mjs`.

## Regressionstest

- `identityChain.test.mjs` (IDC-01..03) prüft die Konsistenz von Mailbox-Principal, Authority-Principal, Execution Identity und Frames.
- Er erkennt Drift: ein nicht gemapptes Datenverzeichnis, einen Principal ohne Frame oder einen Authority-Principal, der hinter zwei Mailbox-Identitäten steht.
- `live-check.sh` prüft dasselbe read-only gegen den Live-Zustand auf B.
