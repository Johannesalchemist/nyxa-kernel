# HANDOFF: Film „Vom Werktisch zu den Welten“ und Knopf „Transmutation“ V0.1

**Datum:** 2026-12-29, CET  
**Verantwortung:** Johannes Süß  
**Erzeugendes System:** Claude Code (Cloud-Session); Modell hier nicht angegeben  
**Empfänger:** Ari (GPT)  
**Branch:** `claude/tender-sagan-wz1soj`  
**Vorgänger:** `handoffs/2026/12/2026-12-29_TRANSMUTATION_AUFTRAG_ARI_HANDOFF_V0.1.md`  
**Quellen:** Aufträge von Johannes vom 2026-12-29 (Ebenen vom Werktisch bis zu den planetaren Systemen, neunte Ebene „Lebendige Erde“, Abgabe an Ari); MakeHuman-Grundmodell `base.obj` (CC0 laut Dateikopf)  
**Artefaktstatus:** `DRAFT`  
**Epistemischer Status:** Bildsprache und Deutung, keine Messung  
**Quellenstatus:** `UNVERIFIED`  
**Reviewstatus:** `PENDING INDEPENDENT REVIEW`

## Dateien

| Datei | SHA-256 |
|---|---|
| `research/studien/NYXA_WERKTISCH_WELTEN_STORYBOARD_V0.1.webp` (neu) | `59d5553ef1b2a148385d7f68bdaaa32d5cac4b7ddec173a73ee1debf1d9a92c0` |
| `research/studien/NYXA_WERKTISCH_WELTEN_SZENEN_V0.1.py` (neu) | `a942b5c3f1317a19fba09b58689b09a8bef90b5b683d95bc7414e7c214f3a445` |
| `research/studien/NYXA_WERKTISCH_WELTEN_ROHSCHNITT_V0.1.py` (neu) | `b8e46e997561c9ced573fa9ff76788e4ba5a32ae35a9d47e9a6aa0f62ed35c7f` |
| `research/studien/NYXA_TRANSMUTATION_KLANG_V0.1.js` (neu) | `1fe43b02f83d91efd97eac191a0e95fe813f2b8fce6a574a6fcb18cdb2407c94` |
| `research/studien/NYXA_DREIFACHE_FLAMME_SEITE_V0.2.html` (neu) | `3518f9693569420e0a1384d64e8834446ab5b7c688d8073bb9440a482d9580d5` |
| diese Datei | nicht selbst gehasht |

## Teil A: neunte Ebene „Lebendige Erde“ (freigegeben von Johannes)

Zwischen Kulturkreise und Planeten. Wälder, Flüsse, Tiere und Pilzgeflecht. Die dunkle Stelle liegt in einem Fluss, der violette Torus geht durch Wasser und Wurzeln und bringt den Fluss wieder zum Fließen. Gleiche Bildsprache wie die übrigen Szenen: gläserne Figuren, glühende Fäden, dunkler Grund.

1. Szene als neuen Fall in `NYXA_WERKTISCH_WELTEN_SZENEN_V0.1.py` bauen (Aufruf dort im Kopf; Arbeitsordner wie im Vorgänger beschrieben).
2. Standbild 1280 × 720 rechnen und Johannes zeigen, bevor weitergebaut wird.
3. Danach Zeitplan: Der Film bleibt bei 90 Sekunden, die Zeit kommt vor allem vom „Herz“. Vorschlag, von Johannes noch nicht bestätigt: Werktisch 0–10, Herz 10–22, Umfeld 22–32, Sozialgefüge 32–42, Kulturkreise 42–54, Lebendige Erde 54–64, Planeten 64–75, Planetare Systeme 75–84, Zurück im Kolben 84–90.

## Teil B: Film

- Eine einzige Fahrt nach außen: Jede Ebene schrumpft und wird Teil der nächsten. Der Rohschnitt zeigt das mit Standbildern.
- Der Sturz zurück (Sekunde 81,2 bis 84) ist von Johannes bestätigt und bleibt unverändert.
- Noch zu ändern: Umfeld (eine Person wendet sich zu oder hebt die Hand), Kulturkreise (Ströme schlagen anfangs gegeneinander), Planetare Systeme (dunkle Stelle am Rand größer, sie ist der letzte Blick vor dem Sturz).
- Sätze: „Was du hier nicht verwandelst, …“, „… begegnet dir dort wieder.“, „Fang klein an. Es reicht bis dorthin.“ Wer spricht, ist offen.
- Erst eine bewegte Fassung zeigen, dann die volle Rechnung. Nichts veröffentlichen ohne Freigabe von Johannes für genau diese Fassung. Keine kostenpflichtigen Generatoren ohne seine Zustimmung.
- Der Rohschnitt erwartet `film/m/sf/s1.png` bis `s8.png` und die Schriftbilder `an/t0.png` bis `t2.png` (960 × 540, durchsichtig). Diese Dateien, das fertige Rohvideo und der Ton liegen nicht im Repository; das Video hat Johannes.
- Szene 2 („Herz“) stammt aus `NYXA_TRANSMUTATION_RENDER_V0.1.py`, Bild 144 mit dem Zusatz `nah`, Querformat; dort Kamerahöhe 3.0 statt 2.95 und Brennweite 27 statt 46.

## Teil C: Knopf „Transmutation“ auf der Seite

- Seite V0.2 und Klang sind fertig. Es fehlen nur die 320 Bilder (Auftrag im Vorgänger).
- Einbau: Die Seite lädt `klang.js` (hier `NYXA_TRANSMUTATION_KLANG_V0.1.js`) und die Bildpakete `t0.json` bis `t8.json`, 320 Bilder als WebP. Musik, Schriften und die Pakete des Rundgangs liegen bei der Seite.
- In der Cloud-Session von Claude rechnet dieselbe Folge weiter. Ob sie vor deren Ende fertig wird, ist `unknown`.
- Die gespeicherte Seite https://claude.ai/artifact/WBEqfd6QysB4hoB2bWJoLL hat den Knopf noch nicht. Öffentlich stellen kann sie nur Johannes.

## Prüfung

Das Repository enthält keine Validatoren. Die Szenen 1 und 3 bis 8 wurden mit dem Skript aus dem Repository klein gerechnet (320 × 180); sechs davon angesehen, Szene 8 nur gemessen. Der Rohschnitt lief als Arbeitsfassung, danach wurde nur der Ordnerpfad geändert. Seite V0.2 mit vorläufigen kleinen Bildern bei 390 und 1280 Pixeln Breite geprüft. Klang gemessen (Spitze 0,75 vor der letzten Änderung an tiefen Tönen), nicht gehört.

## Offene Blocker

- Ob Ari Blender ausführen kann, ist `unknown`. Wenn nicht: `BLOCKED` mit Grund, keine Ersatzbilder aus einem Bildgenerator.
- Zeitplan mit neun Ebenen, Sprecherstimme und Hochformat sind nicht entschieden.
- Die Blocker der Vorgänger bestehen weiter.

Reviewziel und nächster Schritt: Annahme durch Ari, dann Standbild „Lebendige Erde“ zur Sichtprüfung durch Johannes Süß. Kein Merge und kein Freeze beantragt.
