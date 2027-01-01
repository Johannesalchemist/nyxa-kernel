# MASSIVE Intent (Nano01) — lokaler CPU-Lauf mit Shortcut-Kontrollen (2026-12-11)

Echte, öffentliche Daten (CC BY 4.0, Manifest `SOURCE-MANIFEST-MASSIVE.json`, Rohdaten nicht im Git). 60 Intents, en-US und de-DE (je 11 514 Train / 2 974 Test, Originalsplit). Stdlib-Mehrklassen-Averaged-Perceptron, 5 Epochen, 3 Seeds; 683 s, 244 MB RSS, keine Kosten, kein Server B.

**Kontrollen vor der Interpretation:** Mehrheitsklasse (en Test) 0.070 Acc; nur Worker-ID 0.086 Acc; nur Länge 0.059; gemischte Labels 0.034. Alle nahe Zufall, also kein erkennbarer Annotator-/Längen-Shortcut. Leak-Check: 0 gemeinsame IDs zwischen en-Train und de-Test sowie en-Test (Übersetzungsfamilien getrennt).

| Transfer | Arm | Acc | Macro-F1 |
|---|---|---|---|
| en→en | Wort (Uni+Bigramm) | 0.817–0.823 | 0.759–0.772 |
| en→en | Zeichen 2–4 | 0.821–0.823 | 0.777–0.788 |
| de→de | Wort | 0.774–0.776 | 0.706–0.716 |
| de→de | Zeichen | 0.794–0.809 | 0.745–0.765 |
| en→de zero-shot | Wort / Zeichen | 0.235–0.248 | 0.171–0.196 |

Lesart: Zeichen-n-Gramme sind bei de besser (+2–3 Pp.), bei en gleichauf. Zero-Shot en→de bricht auf ~24 % ein (bag-of-ngrams ohne mehrsprachige Repräsentation, nur Lehnwörter tragen). LS-Arm: nicht anwendbar, der LS-Parser hat keine Intent-Semantik; ein LS-Mehrwert für Intent ist damit weder gezeigt noch widerlegt. Dies ist eine Baseline für Codex-Reproduktion, kein Produktions-GO. Offen: starke Baseline (z. B. gelernter Encoder, nicht lokal verfügbar), Slots/Entities (Nano08), Lernkurven.

Reproduktion: Archiv laut Manifest nach `MASSIVE_DIR` entpacken, `python3 massive_intent.py > evidence_massive_intent_20261211.json`.
