# P0.5 Gemeinsame Ausführung – Pilot FreeHand/CRG-01 (2026-12-08)

Testvektor: `freehand-pilot.vector.json` (Commit b9baedd, SHA-256 aller Quell-/Testdateien, Befehl, Node-Version, Erwartung).
Vergleich über `exit`, `pass`, `fail` und die Datei-Hashes; `stdout_sha256` enthält Laufzeiten und ist **nicht** deterministisch.

Claude-Lauf: exit 0, 9/9 pass, Dateien im Arbeitsbaum = Commit (Hash-geprüft).

## Route für Ari (Ist und Lücke)
- Ari kann `governed-dev:/` lesen und mandatsgebunden patchen, aber **keine Tests ausführen**; die Codex-Kopie
  (/var/lib/nyxa-codex/work bzw. /home/jo/codex-snapshot) ist für Ari nicht lesbar.
- Bestehender governter Weg: `nyxa_run_test` mit festen Targets (heute u. a. `core-smoke`, Radius 0, isolierter Runner).
- Vorschlag (kein beliebiger Shell-Zugriff): festes Target `crg-regeneration` = obiger Befehl auf dem gepinnten Snapshot
  b9baedd (Tar-Hash c237c5ce…, im Snapshot-Manifest), Ausgabe exit/pass/fail + Datei-Hashes. Aktivierung = Runtime-Konfig,
  nur über Admin-Bundle mit Passkey. Danach führen Ari und Claude denselben Vektor aus und legen das Ergebnis als
  `experiment`-Record in Shared Records ab (`modules/integration/shared-records`).
