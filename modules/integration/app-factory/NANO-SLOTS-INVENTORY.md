# Nano-Slot-Inventar (BUILD 001, Entwurf zur Prüfung)

Status: ENTWURF. Nichts installiert, nichts heruntergeladen, nichts trainiert.
Quelle der Slots: `core/Build001.kt` (`NanoSlots.roles`, Gewichte unter `nano/<id>.bin`, Zustand `NOT_CONFIGURED` ohne Datei, "nothing simulated").
Alle Entscheidungen in Spalte "Vorschlag" sind Hypothesen und müssen durch Messung auf einem Testset bestätigt werden (Regelwerk vs. Modell).

| # | Rolle | Eingabe | Ausgabe | Deterministischer Kandidat | Modell nötig? | Vorschlag |
|---|---|---|---|---|---|---|
| 01 | intent | Chattext | Intent-Label + Konfidenz | Schlüsselwort-/Regeltabelle | nur für unscharfe Fälle | Regeln zuerst, Modell optional |
| 02 | sentiment | Text | pos/neu/neg + Konfidenz | Lexikon (schwach) | ja, für brauchbare Qualität | Modell |
| 03 | summary | Langtext | Kurztext | Extraktiv (Satzranking) als Fallback | ja für abstraktiv | Modell, extraktiver Fallback |
| 04 | keywords | Text | Schlagwortliste | TF-IDF/RAKE | nein | deterministisch |
| 05 | language | Text | Sprachcode | Zeichen-N-Gramm-Profil | nein | deterministisch |
| 06 | safety | Text | allow/flag/block | Regelwerk (verbindliche Basis) | nur ergänzend, nie allein entscheidend | Regelwerk + optionales Modell |
| 07 | routing | Intent + Kontext | Zielmodul | Regeltabelle | nein | deterministisch |
| 08 | entities | Text | Entitäten mit Spans | Regex + Listen | für Freitext ja | Regeln zuerst, Modell optional |
| 09 | relations | Entitäten | Kanten | Muster/Graph | wahrscheinlich | offen, hängt am Gedächtnis |
| 10 | memory-recall | Anfrage | Treffer mit Herkunft | governter Abruf, kein Gewicht | nein (Abruf, nicht Inferenz) | Gedächtnis-Pfad, nicht Nano |
| 11 | planning | Ziel + Kontext | Plan-Schritte | nein | ja, größer als Nano | eigener Entscheid |
| 12 | reflection | Verlauf | Bewertung/Korrektur | nein | ja, größer als Nano | eigener Entscheid |

## Zu klären vor Bau
1. Zielhardware der App (Mindest-RAM, ABI) und Inferenz-Laufzeit (ONNX Runtime oder TFLite). Ohne gebundene Laufzeit bleibt "weights present, runtime not yet bound".
2. Pro Modell-Slot: Basismodell, Lizenz, Größe, SHA-256, Herkunftsnachweis. Kein Download ohne diese Angaben.
3. Messkriterium pro Slot (Testset, Metrik, Schwelle), damit "ersetzbar durch Regeln" belegt statt behauptet wird.
4. Trainings-/Datenherkunft: nur synthetische oder ausdrücklich freigegebene Daten, keine Nutzerchats ohne Freigabe.
5. Slot 06 (safety) bleibt mit Regelwerk als verbindlicher Untergrenze; ein Modell darf nur strenger machen.

## Compute (Runpod)
Nicht freigegeben. Einsatz erst nach ausdrücklichem Go des Owners mit Plan, GPU-Typ, Stundenpreis und Obergrenze; Ergebnisse (Gewichte) nur mit Hash und Lizenzangabe zurück in die Governance.
