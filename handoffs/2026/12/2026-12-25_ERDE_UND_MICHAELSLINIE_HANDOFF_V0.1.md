# HANDOFF: Realistische Tiere, Erde und Michaelslinie V0.1

**Datum:** 2026-12-25, CET  
**Verantwortung:** Johannes Süß  
**Erzeugendes System:** Claude Code (Cloud-Session); Modell hier nicht angegeben  
**Branch:** `claude/tender-sagan-wz1soj`  
**Vorgänger:** `handoffs/2026/12/2026-12-25_FREIES_BILD_HANDOFF_V0.1.md`  
**Quellen:** Vorgaben von Johannes; NASA Blue Marble (GIBS); Sentinel-2 cloudless 2016 (EOX); Sketchfab-Modelle laut Dateiliste; Wikipedia, „Saint Michael's line“; Paul Schlyter, „Computing planetary positions“ (Formeln aus dem Gedächtnis, gegen PyEphem geprüft)  
**Artefaktstatus:** `DRAFT`  
**Epistemischer Status:** Quellenreferat mit eigener Deutung  
**Quellenstatus:** `UNVERIFIED`  
**Reviewstatus:** `PENDING INDEPENDENT REVIEW`

## Dateien

| Datei | SHA-256 |
|---|---|
| `research/studien/NYXA_93_WESEN_IM_RAUM_V0.1.html` (geändert) | `697da933e2b95107814d43fd1dc3344fb6c6112e2ecc22ff4af0a38b65db4fff` |
| `research/studien/NYXA_93_WESEN_IM_RAUM_DATEIEN_V0.1.tsv` (neu) | `bb3bb24060c3730be232061c48e6d7770a643cc2009b69d93565c5c46a12a28a` |
| diese Datei | nicht selbst gehasht |

## Änderungen

- Fingersteuerung neu: ein Finger dreht ohne Anschlag, zwei Finger zoomen und verschieben.
- Die Figur heißt Arion, ihr Spiegelbild Noira. „Noira“ ist aus dem früheren Johannes | Sennahoj abgeleitet, nicht vorgegeben.
- Sieben freie 3D-Modelle ersetzen neun der einfachen Figuren (Drache und Löwe stehen je einmal in Grün und Rot). Athanor und Pavillon sind unverändert.
- Der grüne Löwe steht beim grünen, der rote beim roten Drachen. Jedes Sinnbild trägt ein Namensschild.
- Ansicht „Erde“: Satellitenbild bis 10 m je Bildpunkt an sieben Heiligtümern, etwa 150 m entlang der Michaelslinie und in Mitteleuropa, sonst 0,6 bis 2,5 km.
- Michaelslinie als Linie gleichen Kurses. Die fünf mittleren Orte liegen 8 bis 37 km daneben.
- „Mein Himmel“ berechnet Astrokartografie-Linien und ihre Kreuzungen mit der Michaelslinie.

## Datenschutz

Geburtsdaten liegen weder im Repository noch im Quelltext der Seite. Eingaben werden im Browser gerechnet und nur dort gespeichert.

## Offene Blocker

- Die Bilddateien (rund 60 MB) liegen nur in der Artefaktseite. Allein geöffnet zeigt die HTML-Datei die einfachen Figuren und eine grobe Erde.
- Die unabhängige Review steht aus.

## Prüfung und Reviewziel

Das Repository enthält keine Validatoren. Im Browser geprüft bei 390 und 1240 px mit simulierten Fingergesten, ohne Skriptfehler. Gestirnsörter an 150 Zeitpunkten von 1940 bis 2024 gegen PyEphem: höchstens 0,07° Abweichung. Ein echtes Handy ist ungeprüft.

Reviewziel und nächster Schritt: Durchsicht durch Johannes Süß. Kein Merge und kein Freeze beantragt.
