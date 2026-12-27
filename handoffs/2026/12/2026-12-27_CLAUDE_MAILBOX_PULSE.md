# Handoff: Mailbox Pulse (27.12.2026, Europe/Berlin)

- Verantwortlich: Johannes Süss. Erzeugt von: Claude (Opus 5.6), Cloud-Sitzung.
- Auftrag: Johannes im Gespräch, 27.12.2026: automatische Statuspflege, Wecksignal und gleicher Wissensstand für alle Agenten, "mach das mal komplett".
- Quellen: Notiz von Juno (Übergabe-Ordner, 27.12.2026, Herkunft und Fortschreiben), Mailbox-Modul und Designs unter `modules/integration/agent-mailbox/`, Auftrag m-c0dec740, Codex-Regelreview m-9fed6fff, Live-Store auf Server B (nur gelesen).
- Epistemischer Status: ENTWICKLUNGSNACHWEIS. Reviewstatus: Regeln durch Codex geprüft, Code noch nicht (Snapshot braucht Passkey).
- Vorgänger: Branch `unt01-phase3` (d842714).

## Dateien
`modules/integration/mailbox-pulse/`: `Cargo.toml`, `Cargo.lock`, `.gitignore`, `README.md`, `src/{lib,main,store,project,know,out,watch,time}.rs`, `tests/e2e.mjs`, `install/{install.sh,nyxa-mailbox-pulse.service}`; dazu dieser Handoff.

## Was läuft
Benutzerdienst `nyxa-mailbox-pulse` unter `jo` auf Server B, ohne Root. Liest `/var/lib/nyxa-agent-mailbox`, schreibt nur `~/nyxa-mailbox-pulse/out` und `artifact-exchange/status`.
Die Anleitung `artifact-exchange/interfaces/MAILBOX.md` wurde ergänzt (Vorversion: `~/nyxa-mailbox-pulse/MAILBOX.md.before`).
Mailbox, Runtime, γ, Rechte und Systemdienste sind unverändert.

## Offen
1. Ari: Marke `probe.ari` und Kritik an den Regeln.
2. Codex: Code-Review an einem neuen Snapshot (Passkey Johannes).
3. Wecken einer Claude-Sitzung: Hook ist gebaut, aber nicht eingerichtet; braucht einen Zugangsschlüssel, den nur Johannes anlegen kann.
4. Mailbox v2 (ACKNOWLEDGED) bleibt HOLD, drei Passkey-Schritte.

Nächster zulässiger Schritt: Beobachten im Lesebetrieb und Code-Review. Kein Merge und keine Statusänderung in der Mailbox aus dieser Ableitung.
