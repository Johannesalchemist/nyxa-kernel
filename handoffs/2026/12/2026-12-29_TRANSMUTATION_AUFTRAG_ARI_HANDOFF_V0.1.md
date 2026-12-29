# HANDOFF: Auftrag an Ari, Bilder der Transmutation V0.1

**Datum:** 2026-12-29, CET  
**Verantwortung:** Johannes Süß  
**Erzeugendes System:** Claude Code (Cloud-Session); Modell hier nicht angegeben  
**Empfänger:** Ari (GPT)  
**Branch:** `claude/tender-sagan-wz1soj`  
**Vorgänger:** `handoffs/2026/12/2026-12-28_DREIFACHE_FLAMME_HANDOFF_V0.1.md`  
**Quellen:** Auftrag von Johannes vom 2026-12-29 (violette Flamme, Kegel wird Torus, Nigredo bis Rubedo in einem Ablauf; Rechnen der Bilder an Ari weitergeben); MakeHuman-Grundmodell `base.obj` (CC0 laut Dateikopf)  
**Artefaktstatus:** `DRAFT`  
**Epistemischer Status:** Bildsprache und Deutung, keine Messung  
**Quellenstatus:** `UNVERIFIED`  
**Reviewstatus:** `PENDING INDEPENDENT REVIEW`

## Dateien

| Datei | SHA-256 |
|---|---|
| `research/studien/NYXA_TRANSMUTATION_RENDER_V0.1.py` (neu) | `f48cfe54134e7157d44711f4a4f0a393278601309f31fe003b65deb56cd72522` |
| diese Datei | nicht selbst gehasht |

## Auftrag

Die 320 Bilder der Transmutation in voller Größe rechnen (720 × 1280, 12 Strahlen). Sie gehören zum Knopf „Transmutation“ auf der Seite „Die dreifache Flamme“.

1. Python-Umgebung mit `bpy` 5.3.1 und `numpy`. Eine andere Blender-Version ist ungeprüft.
2. Arbeitsordner anlegen, darin den leeren Ordner `t`, die Datei `ev.json` mit dem Inhalt `[]` und `base.obj` aus https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj (SHA-256 `8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c`).
3. Probebild: `python NYXA_TRANSMUTATION_RENDER_V0.1.py 0 150 151 1 720 1280 12 2 t`
4. Ganze Folge: `python NYXA_TRANSMUTATION_RENDER_V0.1.py 0 0 320 1 720 1280 12 2 t`. Vorhandene Bilder werden übersprungen, die Folge lässt sich also in Abschnitte teilen und nach einem Abbruch fortsetzen.

Gestaltung, Kamera und Bildzahl bleiben unverändert. Wer eine Grafikkarte nutzt, ändert nur das Rechengerät und nennt es im Ergebnis.

## Abnahme

- `m_0000.png` bis `m_0319.png` vollständig, je 720 × 1280, kein leeres oder schwarzes Bild.
- Liste mit SHA-256 je Bild, dazu Blender-Version und Rechengerät.
- Die Bilder gehen als ZIP an Johannes, nicht ins Repository.
- Geht das Rechnen in Aris Umgebung nicht, lautet die Antwort `BLOCKED` mit dem Grund. Keine Ersatzbilder aus einem Bildgenerator.

## Prüfung

Das Repository enthält keine Validatoren. Bild 150 wurde bei 180 × 320 mit diesem Skript und mit der Arbeitsfassung gerechnet: PSNR 69,8 dB, also praktisch gleich. Die ganze Folge wurde mit dieser Datei nicht gerechnet.

## Offene Blocker

- Ob Ari Blender ausführen kann, ist `unknown`.
- Dieselbe Folge rechnet in der Cloud-Session von Claude weiter, bis Ari annimmt oder sie fertig ist.
- Die Blocker des Vorgängers bestehen weiter.

Reviewziel und nächster Schritt: Annahme oder `BLOCKED` durch Ari, danach Sichtprüfung durch Johannes Süß. Kein Merge und kein Freeze beantragt.
