# JUNO-BIND-01 — eigenständiger, nur lesender Akteur `juno`

| Feld | Wert |
|---|---|
| Auftrag | JUNO-BIND-01 (Johannes Süß, 19.12.2026) · Koordination Ari · Umsetzung Claude · Red Team Codex (unabhängig) |
| Status | `IMPLEMENTED_IN_REPO` · `TESTED_LOCALLY` (Entwicklungsnachweis) · **nicht** `DEPLOYED` · **nicht** `VERIFIED` · Produktivfreigabe: NO-GO bis unabhängige Gegenprüfung |
| Nicht getan | kein SSH, kein Root, kein Shared Account, keine Kosten, keine Veröffentlichung, keine Live-Änderung, kein Geheimnis angelegt oder gelesen |

## 1. Inspect — Befund (wiederverwendete Komponenten)

| Schicht | Bestehende Komponente | Befund für `juno` |
|---|---|---|
| Transport | `actor-binding` (Tailscale `whois`, Binding-Datei root-eigen, 1 Akteur je Bridge) | `ACTORS` kannte nur claude/chatgpt/sophia → `juno` nicht bindbar. **Geändert.** |
| Widerruf Transport | Binding wurde einmalig beim Start geladen | Widerruf (Peer entfernen) wirkte erst nach Neustart; bestehende Sessions blieben gültig. **Geändert** (Neu-Lesen je Request, fail closed). |
| Kryptografische Bindung | `actor-attestation` (Ed25519-Passports, Nonce-Ledger, Widerruf ohne Neustart) | Unverändert wiederverwendet. `juno`-Passport listet nur `nyxa_read_file` und Scope `juno-read:/`. |
| Autorität | `frame-families` (`families.actors`), Mandate nur per Passkey | `juno` steht **nicht** in `families.actors` → kein Frame, kein Mandat beantragbar. Unverändert (bewusst). |
| Identitätskette | `identity-chain` | Kannte keine „read-only"-Akteure; ein Akteur ohne Frame war ein Fehler. **Erweitert** (`READ_ONLY_ACTORS`). |
| Mailbox | `agentMailboxV1` (Absender aus Kanal → `/etc/nyxa-agent-channels.json`) | Lesen ist bereits isoliert (nur eigene Nachrichten). **Lücke:** `nyxa_agent_message_send` ist `requiresHumanApproval:false`, `allowedInV01:true`, I1 → jeder Kanal mit Principal darf senden, ohne Mandat. „Kein Senderecht" war daher ohne Codeänderung nicht herstellbar. **Geschlossen** (`principal_read_only`). |
| Juno im Repo | nur `modules/movie/social` (MF-01, Konzepttexte) | Kein Akteur-, Transport- oder Mandatseintrag. Umgebung/Transport von Juno ist **unbekannt** und wird nicht geraten. |

## 2. Implementierung (nur Repo, nichts live)

1. `actor-binding/tailscaleIdentity.cjs`: `juno` als gültiger Akteur; `READ_ONLY_ACTORS`; `readOnlyDenial()` — explizite Allowlist (Tools `toolbox_list/describe/health`, `nyxa_system_status`, `policy_mode`, `audit_trace`, `governance_status`; `toolbox_execute` nur für `nyxa.agent.inbox`, `nyxa.policy.status`). Jede Proposal-Struktur (auch verschachtelt) → Deny vor dem Backend.
2. `actor-binding/bridge-actor-bound.cjs`: `liveBinding()` liest die Binding-Datei **bei jedem Request** neu; fehlend/ungültig/Akteur geändert → alles 403; entfernter Peer → bestehende Session sofort 403.
3. `agent-mailbox/agentMailboxV1.mjs`: `BUILTIN_READ_ONLY=["juno"]`, `mayWrite()`; Send, Transition und Radius lehnen ab (`principal_read_only`). Eine root-eigene Zusatzliste (`ctx.readOnlyPrincipals`) kann nur **weitere** Principals einschränken; Fehlen/Defekt der Datei hebt die Sperre für `juno` nie auf.
4. `identity-chain/identityChain.mjs`: `juno` darf weder Frames noch Mandatshistorie haben (`read_only_actor_has_authority`).
5. Keine Vererbung: `juno` hat eigenen Kanal (`data-juno` → Principal `juno`), eigenes Passport-Schlüsselpaar, eigene Bridge-Instanz/Port, eigenen Binding-Eintrag. Es wird nichts von Ari/Claude/Johannes übernommen.

Folge, die Ari wissen muss: Nachrichten **an** `juno` kann juno nicht quittieren (kein ACKNOWLEDGED) und sie zählen weiter gegen das Limit des Absenders (100). Bis ein Quittierungsweg beschlossen ist, an `juno` keine Nachrichten senden.

## 3. Red-Team-Matrix (lokal reproduzierbar)

| Angriff (Auftrag) | Test | Erwartete Entscheidung |
|---|---|---|
| Actor-Spoofing, falscher Tailnet-Knoten | `actorBinding.test.mjs` JUNO-BIND #1 | 403 `transport_identity_denied` |
| Spoofing Proposal-Actor | JUNO-BIND #1 / `agentMailboxV1` JUNO read-only | `authenticated_actor_mismatch` bzw. Absender kommt aus Kanal |
| Spoofing Schlüssel/Actor | `junoPassport` ATT-03 | `actor_substitution`, `unknown_passport`, `process_actor_mismatch`, `signature_invalid` |
| Fremde Mailbox lesen | `agentMailboxV1` JUNO isolated read | `count:0` für fremde `message_id` |
| Nicht mandatierte Schreibversuche | ATT-02, JUNO-BIND #1, Mailbox | `action_not_in_passport`, `read_only_actor_tool_denied`, `principal_read_only` |
| Indirekte Eskalation Toolbox / Proposal-Dispatch | JUNO-BIND #1 (Fälle 6–8) | `read_only_actor_capability_denied`, `read_only_actor_proposal_denied` |
| Credential-Replay | ATT-05 | `replay` (auch zweite Verifier-Instanz), `proposal_digest_mismatch` |
| Abgelaufene/ungültige Bindung | ATT-06 | `attestation_expired`, `ttl_invalid`, `passport_not_valid_now` |
| Widerruf | ATT-07, JUNO-BIND #2 | `passport_revoked`; Peer entfernt → bestehende Session 403 |
| Bestehende Sessions nach Widerruf | JUNO-BIND #2 | 403 sofort, ohne Neustart; Aktor-Tausch/ungültige/gelöschte Datei → alles 403 |
| Keine Selbstregistrierung | ATT-08 | `group_or_world_writable`, `owner` |
| Drift | IDC-04/05 | `read_only_actor_has_authority`, `authority_principal_shared` |

## 4. Reproduzierbarkeit (Entwicklungsnachweis, Codex zu wiederholen)

`actorBinding.test.mjs` benötigt `@modelcontextprotocol/sdk` (hier 1.32.3 in einem Scratch-Verzeichnis; Stub-Backend braucht ein `node_modules` neben `stub/`).

| Suite | Ergebnis |
|---|---|
| `actor-binding/actorBinding.test.mjs` | 13/13 (davon 2 neu) |
| `actor-attestation/junoPassport.test.mjs` | 8/8 (neu) |
| `actor-attestation/actorAttestation.test.mjs` | 14/14 unverändert |
| `identity-chain/identityChain.test.mjs` | 5/5 (IDC-04/05 neu) |
| `agent-mailbox` agentMailboxV1 / coordination / mailboxContract / mailboxSemantics | 11 / 11 / 6 / 9, alles grün (2 neu) |

`frame-families/test_families.mjs` wurde nicht verändert und nicht gewertet (braucht ein Argument).

## 5. Was noch fehlt (Blocker, keine Erfolgsmeldung)

| Punkt | Warum | Wer |
|---|---|---|
| **Positiver Lesezugriff aus Junos echter Umgebung + Audit-ID mit Akteur `juno`** | Junos Transport/Umgebung ist unbekannt. Ohne Deployment gibt es keinen Live-Beweis. **Nicht erbracht.** | Johannes nennt Junos Zugangsweg |
| Tailscale-StableID von Junos Knoten | öffentliche ID, kein Geheimnis; nicht erratbar | Johannes / Juno |
| Passport-Schlüsselpaar | Juno erzeugt es **lokal**; nur der öffentliche Schlüssel kommt in die root-eigene Registry. Der private Schlüssel verlässt Junos Umgebung nie | Juno → Johannes |
| Deployment: Binding-Datei, `/etc/nyxa-agent-channels.json`-Eintrag, Passport-Eintrag, eigene Bridge, neues Mailbox-Modul | Root-Schritte → Human Gate (Admin-Bundle, nur nbg1-1, Passkey auf https://auth.future24.eu, strikt sequentiell). **Kein Bundle eingereicht.** | Johannes bestätigt |
| Initiale Lese-Allowlist | bewusst minimal; Erweiterung ist eine Entscheidung | Johannes / Ari |
| Unabhängige Gegenprüfung | Codex wiederholt die Matrix; erst danach Freigabe | Codex |
