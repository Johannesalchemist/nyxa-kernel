# Signierte Module für die native App (Entwurf)

Verantwortlich: Johannes Süss. Erzeugt von Claude (Opus 5.6), 29.12.2026, Auftrag NYXA-MCP-REPAIR-ARCH-01.
Status: ENTWICKLUNGSNACHWEIS. Schalter `module.signed` aus, kein Schlüssel hinterlegt: Es wird nichts angenommen. Nicht auf einem echten Telefon getestet.

## Entscheidung
Neue Funktionen kommen als **signierte Beschreibung**, nicht als nachgeladener Code. Native Compose-Bausteine zeigen sie an.

| Weg | Neue APK nötig | Ohne Netz | Angriffsfläche | Aussehen | Urteil |
|---|---|---|---|---|---|
| Alles nativ einbauen | ja, jedes Mal | ja | klein | nativ | bleibt für neue Bausteine |
| WebView | nein | nur mit Cache | groß (JavaScript, Brücke) | fremd | nein |
| Code nachladen (DEX) | nein | ja | sehr groß: volle App-Rechte | nativ | nein |
| Server bestimmt jede Ansicht | nein | nein | mittel | nativ | nein, Offline ist Pflicht |
| **Signierte Beschreibung, lokal gespeichert** | nein | ja | klein: feste Bausteine, feste Rechte | nativ | **gewählt** |

Grenze: Ein Modul kann nur, was die Bausteine können. Ein neuer Baustein braucht eine neue APK.

## Die sechs Dimensionen
Ein Feld im Modul (`dimension`), keine sechs Apps und keine sechs Systeme. Fähigkeiten, Nano-Modelle und Speicher bleiben gemeinsam; Einträge bleiben je Modul getrennt.

## Schutz
Prüfung der Form vor dem Einlesen, dann Signatur (P-256), App-Bindung, erlaubte Modul-IDs je Schlüssel, feste Liste erlaubter Fähigkeiten. Ältere Versionen werden abgelehnt. Eine neue Version läuft auf Probe und fällt nach zwei gescheiterten Starts zurück.

## Offen
- Wer signiert, und wo liegt der private Schlüssel? Entscheidung Johannes.
- Kein Ablaufdatum für Schlüssel. Beschädigte `state.json` hat keine Reparatur in der App. Übertragung auf ein neues Gerät ist nicht ausgeschlossen (`dataExtractionRules` fehlt).
- Nano: Von zwölf Plätzen ist nur Nano.05 (Sprache erkennen) angebunden, als DEV-Stand. Ein lokales Sprachmodell gibt es nicht.
- Material 3 Expressive: nicht umgesetzt, die App nutzt Compose BOM 2024.10.01.
