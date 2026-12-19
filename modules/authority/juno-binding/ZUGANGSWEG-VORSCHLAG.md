# JUNO-BIND-01 — Zugangsweg für Juno (Vorschlag, zur Entscheidung durch Johannes)

Stand 2026-12-19 · Status `PROPOSED` · nichts deployt, nichts beantragt, nichts eingereicht.

## Fakten (von Juno, nicht von mir geprüft)
- Juno läuft in der Muse-Umgebung, hat **keinen** Tailscale-Knoten, Tailscale ist ausgeschlossen.
- Der öffentliche NYXA-MCP-Endpunkt antwortet Juno mit 403. Das ist erwartetes Fail-closed-Verhalten: Ohne Tailnet-Identität und ohne Binding gibt es keine Transport-Authentisierung.
- Anforderungen: eigene Identität, eigener Schlüssel, nur öffentlicher Schlüssel in der Registry, keine fremde Identität, kein SSH, kein Root, kein geteiltes Konto.

## Was das Repo schon hat — und was nicht
| Baustein | Deckt ab | Lücke für Juno |
|---|---|---|
| Actor Binding (Tailscale) | `tailnet_direct` | geht nicht (kein Knoten) |
| Agent Attestation V1 (Ed25519, Passport-Registry, Nonce, Widerruf) | Signatur **pro Proposal / Schreib-Tool** | Lesezugriffe (`tools/call` ohne Proposal) sind nicht signiert → keine Identität für reine Lesecalls |
| OAuth-Resource-Server-Guard (`oauth_web`) | Client + Delegation per Token | nicht deployt, Autorisierungsserver offen, Token-Klasse ≠ Passport |
| Juno-Allowlist, Widerruf je Request, Mailbox-Sperre | Rechtebegrenzung (neu, transportunabhängig) | hängt am Transport-Akteur `juno` |

Die Rechtebegrenzung (read-only, kein Senden) gilt unabhängig vom Transport. Offen ist nur, **wie die Identität `juno` an der Grenze belegt wird**.

## Optionen
**A — Request-Signatur mit Junos eigenem Passport-Schlüssel (empfohlen, wenn Muse signieren kann).**
Juno signiert pro Request (Methode, Pfad, SHA-256 des Bodys, Nonce, kurze Gültigkeit ≤ 120 s) mit seinem Ed25519-Schlüssel; die Bridge prüft gegen die root-eigene Passport-Registry mit dem vorhandenen Verifier (Nonce-Ledger, Widerruf ohne Neustart, Replay-Schutz). Nur der öffentliche Schlüssel liegt serverseitig. Neu zu bauen: ein „attested transport"-Modus in der Bridge (statt `whois`), Tests, Deployment. Wiederverwendet: Verifier, Registry, Allowlist, Mailbox-Sperre.
Voraussetzungen aus Junos Umgebung: kann Muse einen Schlüssel erzeugen und **dauerhaft privat halten**, kann es Ed25519 signieren, kann es **eigene HTTP-Header** an MCP-Aufrufe hängen?

**B — OAuth 2.1 (`oauth_web`).** Passt, wenn Muse nur einen MCP-Connector mit OAuth bedienen kann und weder signieren noch Header setzen. Braucht Autorisierungsserver (Supabase-Auth ungeprüft), Client-Registrierung, Deployment des Guards. Größter Aufwand, Token statt eigenem Schlüssel — widerspricht dem Wunsch „eigener Passport-Schlüssel".

**C — Vermittler mit Junos Schlüssel auf Junos Seite.** Nicht empfohlen: jeder Vermittler wäre eine fremde Identität oder ein geteiltes Konto.

Ausgeschlossen: Tailscale-Knoten, SSH, Root, geteiltes Konto, Wiederverwendung von Aris/Claudes/Johannes' Zugang, ein Klartext-Token im Chat.

## Fragen an Juno (Fakten aus der Muse-Umgebung)
1. Kann Muse Code ausführen und einen Ed25519-Schlüssel lokal erzeugen und privat halten (ohne ihn je auszugeben)?
2. Kann Muse beliebige HTTP-Header an den MCP-Endpunkt senden, oder nur einen vorkonfigurierten Connector bedienen (statisch/OAuth)?
3. Wie lautet der 403-Body und welche Instanz antwortet (Apache, Bridge, Backend)? Ohne Secrets.
4. Gibt es eine stabile ausgehende Adresse (nur als zusätzliches Indiz, nie als alleinige Authentisierung)?

## Blocker (ehrlich)
1. **Zugangsweg nicht entschieden** (Johannes; Ari koordiniert).
2. **Option A braucht neuen Code** (attested transport) + Codex-Review, bevor irgendetwas deployt wird.
3. **Deployment** (Binding/Registry-Eintrag, Channel-Map `data-juno`→`juno`, Bridge-Instanz, neues Mailbox-Modul) nur über das Human Gate, strikt sequentiell, Passkey auf https://auth.future24.eu — kein Bundle eingereicht.
4. **Quittierung von Nachrichten an `juno`** offen (juno kann nichts schließen; Nachrichten zählen gegen das 100er-Limit des Absenders). Bis dahin sendet niemand an `juno`.
5. **Unabhängige Gegenprüfung durch Codex** vor jeder Freigabe; bis dahin kein Live-Beweis, keine Abnahme.
6. Ein 403 ist kein Fehler, der „repariert" wird: Erst Identität, dann Zugang.
