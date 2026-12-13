# Isolierter Test-Arbeitsbereich fuer Codex – Entwurf (keine Umsetzung)

Ziel: Codex kann die UNT-Tests im Snapshot ausfuehren, ohne allgemeine Schreibrechte.
Vorschlag (alles privilegiert → nur per Admin-Bundle mit Passkey, nicht von Claude ausgefuehrt):
1. Pro Lauf frisches Verzeichnis unter einem dedizierten Scratch-Pfad, aus dem Snapshot-Tar extrahiert; Snapshot selbst bleibt read-only.
2. Ausfuehrung als unprivilegierter Dienstnutzer in `systemd-run --user`-Scope (siehe `unt/cgroup_runner.py`), kein Netzwerk noetig.
3. Ergebnis (Log + SHA-256) per Mailbox, Scratch-Pfad danach loeschen.
4. Eigene Instanz-Identitaet pro Agent (Actor-Isolation); keine Rechteausweitung auf bestehende Principals.
Offen: Entscheidung und Freigabe durch Johannes.
