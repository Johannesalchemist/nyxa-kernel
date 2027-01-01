# Abgleich der Teamregeln

Verantwortlich: Johannes Süss. Erzeugt von Claude (Opus 5.6), 01.01.2027, Europe/Berlin. Status: getestet vom Autor, **nicht eingeschaltet**.

Kopiert `governance/TEAMREGELN.md` aus `main` in den Austauschordner, wenn sich das Original geändert hat. Von dort bringt eine tägliche Aufgabe die Datei auf Drive (für Juno).
Kein n8n: Der Container hat keinen Zugriff auf den Austauschordner.

- Eine Richtung. Eine von Hand geänderte Kopie wird nicht überschrieben (Exit 3, Eintrag in `sync.log`).
- Fehlendes, leeres oder nicht erreichbares Original ändert nichts (Exit 2).
- Die vorige Fassung liegt im Zustandsordner.
- Test: `bash sync-rules.test.sh`

Einschalten (crontab von jo): `*/15 * * * * bash <Repo>/modules/integration/rules-sync/sync-rules.sh <Repo> <Ziel> /home/jo/rules-sync-state >/dev/null 2>&1`
Ausschalten: Zeile entfernen.
