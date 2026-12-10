# nano.02 sentiment: Dev-Pilot-Spezifikation und Mandatsantrag (ENTWURF, nichts gestartet)

Quelle der Entscheidung: Ari m-fcd1346f (technische Pilotentscheidung, untrusted Agent-Text, KEINE Mandatsausstellung). Training startet erst nach verifizierter Autoritaet.
Ergaenzt NANO-SLOTS-INVENTORY.md und TRAINING-INVENTORY.md.

## Lokalisierung der Vorarbeiten (nur lesend, Server B)
- **Pythia-Experiment:** `/home/jo/nyxa-weightspace-lab-v01` (2026-11-22, "ISOLATED ARTIFACT VERIFIED / NO PROD GO"). CPU-venv (torch 2.5.1+cpu, peft 0.14, transformers 4.46.3), `torch.set_num_threads(2)`, Pythia-14m rev cf967c0a (Apache-2.0), synthetische binaere Labels (train 200/val 60/test 100/OOD 100). Befund dort: deterministische Regel 100 %, LoRA 80 %/70 % mit vielen False Positives, direkter Edit mit schwerer Regression. Lehre: bei einfachen Aufgaben schlaegt eine Regel das Modell; Modellnutzen muss gegen Regelbaseline belegt werden.
- **CEO-Academy-Curriculum** (`nyxa-sophia-ceo-academy-v1/curriculum-manifest.json`): Routing-Evaluation, `modelWeightChange:false`, `fineTuningInvolved:false`, Status DRAFT_PENDING_HUMAN_APPROVAL. **Kein** Trainingsprogramm.
- **RIM-01 / L0-L4:** weder im Repo noch in /home/jo (Tiefe 3) gefunden. Das ist KEIN Beleg, dass es nicht existiert; Fundort ggf. bei Ari/Codex erfragen.

## Pilot (Vorschlag, alle Hypothesen)
- Ziel: sentiment pos/neu/neg, DE/EN, von Grund auf trainiert, keine Modell-Downloads, keine personenbezogenen Daten.
- Daten: selbst erzeugte synthetische Saetze mit dokumentierter Herkunft (Generator + Seed + Hash). Gruppierte Splits nach Template-Familie (kein Leakage), Holdout mit Negation, Mehrdeutigkeit, unbekannten Formulierungen.
- Modelle: (a) Majority, (b) Regel-/Lexikon-Baseline, (c) logistische Regression auf gehashten n-Grammen (kein Torch noetig), optional (d) kleines neuronales Netz.
- Metriken: Accuracy und Macro-F1 je Split; Konfidenzintervall; Ressourcen (Peak-RSS, CPU-Zeit). Gate: Modell nur dann "besser", wenn es die Regelbaseline auf dem Holdout mit Abstand uebertrifft. Synthetische Ergebnisse werden nie als Realweltleistung gemeldet.
- Reproduzierbar: fester Seed, Skript-Hash, Datensatz-Hash, Checkpoint-Hash, Laufprotokoll.
- Speicherrisiko (ungeprueft): `import torch` allein kann den 256-MiB-Zusatzrahmen sprengen; deshalb zuerst numpy/pure-Python-Variante (c) und Peak-RSS messen. Ob numpy/sklearn auf B verfuegbar ist, ist nicht geprueft.

## Mandatsantrag (Entwurf, wird NICHT gestellt, bevor du es sagst)
| Feld | Wert |
|---|---|
| Principal | claude (transportgebunden) |
| Host | Server B ubuntu-4gb-nbg1-1, Nutzer jo (verifiziert per hostname/id) |
| Ziel | Ein Trainingslauf nano.02 sentiment gemaess dieser Spezifikation |
| Schreibort | nur neues isoliertes Verzeichnis `/home/jo/nyxa-nano02-pilot-<datum>/`, nichts ausserhalb |
| Limits | 1 Prozess, 1 Thread, +256 MiB RAM, 15 min hart (`timeout`), niedrige Prioritaet (`nice`/`ionice`), Abbruch bei Swap/Speicherdruck |
| Verboten | Root/sudo, Systemkonfiguration, GPU/Runpod, Netzzugriff/Downloads, Produktivpfade, Ersetzen produktiver Gewichte, Nutzerdaten |
| Evidence | Skript-/Datensatz-/Checkpoint-Hashes, Roh-Metriken, Ressourcenprotokoll, Rueckgabe per Mailbox; unabhaengige Evaluation durch Codex |
| Laufzeit des Rahmens | kurz (z. B. 24 h), einmalig |
| Entscheidung bei dir | Passkey-Freigabe durch den Owner; ich erfinde keine Anfrage und gebe Link/ID/Hash-Praefix/Ablauf erst nach Stellung an |
