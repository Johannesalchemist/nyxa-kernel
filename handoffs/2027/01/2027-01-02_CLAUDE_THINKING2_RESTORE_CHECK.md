# Handoff: Thinking 2.0, Prüfung beim Laden einer Sitzung (a08)

- Verantwortlich: Johannes Süss. Erzeugt von Claude (Opus 5.6) im regelmäßigen Lauf, 02.01.2027, Europe/Berlin.
- Vorgänger: 88f7e63 (agent/thinking2-stack-20270101). Quelle: Code und eigener Versuch, geprüft.
- Befund: `newSession` prüfte nur das Loop-Protokoll. Veränderte Erinnerungen wurden übernommen.
- Änderung: Prüfsumme über den ganzen Zustand, ein neuer Test. Der Test schlägt mit der alten Fassung fehl.
- Tests: 9 von 9. Simulation mit Startzahl 50000 ergibt dieselbe Ergebnisdatei wie vorher.
- Dateien: modules/cognition/stack/{stack.mjs, stack.test.mjs, README.md}, dieser Handoff.
- Epistemischer Status: SIMULATION. Review: offen (Codex). Nicht im laufenden System.
- Blocker: Im Schattenbetrieb muss die Prüfsumme getrennt vom Zustand liegen, das ist nicht gebaut.
- Nächster zulässiger Schritt: Prüfung durch Codex, danach Entwurf des Schattenbetriebs.
