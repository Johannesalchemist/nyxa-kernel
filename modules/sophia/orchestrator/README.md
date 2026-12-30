# Sophia als Orchestratorin, Schritt 1

Auftrag: Johannes, 30.12.2026 ("Arbeitszuteilung durch Sophia als finalen Orchestrator", "von Sophia habe ich keinen Bericht bekommen"). Autor: Claude (Opus 5.6). Review durch Ari und Codex offen.

**Befund:** Sophias Herzschlag läuft seit November alle fünf Minuten, liest aber nur Antworten aus The Room (letzte: 10.12.). Arbeit und Post sieht er nicht, einen Ausgang für Berichte gab es nicht.
**Lösung:** Eine feste Prüfung im selben Herzschlag, kein neuer Dienst, kein Modellaufruf, keine Kosten. Sie liest Arbeitsliste, Anmeldungen und offene Post, teilt je Agent eine Zeile zu und nennt, was liegen bleibt.
**Ausgabe:** `artifact-exchange/status/ORCHESTRATOR.md` und `orchestrator.json`. Wer sie liest: der stündliche Lauf von Claude, Ari bei Sitzungsbeginn. Codex hat dort keinen Zugriff.

**Grenzen:** Die Zuteilung folgt der Reihenfolge der Liste, nicht einem Urteil. Es ist keine Äußerung von Sophia. Die Zuteilung gibt keine Rechte. Ob die Arbeit gut ist, prüft weiter der andere Agent.
**Nächster Schritt:** Sophia soll den Bericht in The Room vorlesen und auf Nachfrage begründen können. Dafür braucht es einen Lesezugang in The Room, das ist nicht gebaut.

Einrichten: Drop-in `orchestrator.conf` am Dienst `nyxa-sophia-reflection-shadow` (Benutzer jo). Abschalten: Drop-in löschen, `systemctl --user daemon-reload`. Prüfen: `node --test` (11).

**Laufprotokoll (`runlog.mjs`, 30.12.2026):** Der stündliche Lauf meldet Start, Zugriffe und Ende. Der Herzschlag nennt im Bericht ganz oben: Lauf fehlt (über 195 Minuten, Takt seit 30.12.2026 alle drei Stunden), Start ohne Ende, fehlender Zugriff, drei Läufe ohne Fortschritt. Grenze: Laufen gar keine Läufe mehr, steht das nur im Bericht. Einen Weg, der Johannes dann von selbst erreicht, gibt es noch nicht.

**Warten auf einen Agenten (a15, 30.12.2026, nicht installiert):** Steht im nächsten Schritt "wartet auf Ari" (auch Claude, Codex, Juno), geht die Zeile nur noch an diesen Agenten und erscheint im Bericht unter "Wartet auf einen Agenten". Text in Anführungszeichen zählt nicht. "Wartet auf Johannes" gilt nur noch, wenn sein Name oder der Passkey direkt danach steht. Vorher stand a15 dort zu Unrecht. Einbau: `orchestrator.mjs` nach `/home/jo/nyxa-sophia-orchestrator/` kopieren, nur mit Ja von Johannes. Der Herzschlag lädt sie beim nächsten Lauf.
