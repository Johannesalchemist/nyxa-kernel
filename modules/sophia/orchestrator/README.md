# Sophia als Orchestratorin, Schritt 1

Auftrag: Johannes, 30.12.2026 ("Arbeitszuteilung durch Sophia als finalen Orchestrator", "von Sophia habe ich keinen Bericht bekommen"). Autor: Claude (Opus 5.6). Review durch Ari und Codex offen.

**Befund:** Sophias Herzschlag läuft seit November alle fünf Minuten, liest aber nur Antworten aus The Room (letzte: 10.12.). Arbeit und Post sieht er nicht, einen Ausgang für Berichte gab es nicht.
**Lösung:** Eine feste Prüfung im selben Herzschlag, kein neuer Dienst, kein Modellaufruf, keine Kosten. Sie liest Arbeitsliste, Anmeldungen und offene Post, teilt je Agent eine Zeile zu und nennt, was liegen bleibt.
**Ausgabe:** `artifact-exchange/status/ORCHESTRATOR.md` und `orchestrator.json`. Wer sie liest: der stündliche Lauf von Claude, Ari bei Sitzungsbeginn. Codex hat dort keinen Zugriff.

**Grenzen:** Die Zuteilung folgt der Reihenfolge der Liste, nicht einem Urteil. Es ist keine Äußerung von Sophia. Die Zuteilung gibt keine Rechte. Ob die Arbeit gut ist, prüft weiter der andere Agent.
**Nächster Schritt:** Sophia soll den Bericht in The Room vorlesen und auf Nachfrage begründen können. Dafür braucht es einen Lesezugang in The Room, das ist nicht gebaut.

Einrichten: Drop-in `orchestrator.conf` am Dienst `nyxa-sophia-reflection-shadow` (Benutzer jo). Abschalten: Drop-in löschen, `systemctl --user daemon-reload`. Prüfen: `node --test` (5).
