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

## Korrektur und Stand nach unabhaengiger Pruefung (Codex Teil B, 2026-12-10, Snapshot 39422df)
- **Praezisierung:** "Alle Varianten erreichen 1.0 auf Blind" war ungenau. Auf dem Blind-Split (v2, Seeds 1-5, n=110) erreicht die einfache Regel Macro-F1 0,7984 / 0,8076 / 0,8167 / 0,8076 / 0,8356; nur die negationsbewusste Regel (rule_neg) erreicht je Seed 1,0. `never`/`nie` wird von beiden Regeln mit 0,0 erkannt. Fuer logreg und Hybrid gilt 1,0 nur nach eigener Messung.
- **Modellwerte unbestaetigt:** Codex durfte nicht trainieren ("kein Training"), hat nur Generatoren und Regeln nachgerechnet. Alle Modellwerte (logreg, Hybrid) sind meine eigenen Laeufe und gelten als UNBESTAETIGT.
- **Bestaetigt (Codex):** v1 Seed 1 gepoolt Holdout n=280: rule 0,3035, rule_neg 0,6554 (Gate 0,7054 nicht erreicht). Kein exakter oder tokenisierter Satzueberlapp zwischen Splits. Auswahl nur auf Validation.
- **Grenze der Aussage:** Nur 181 von 550 Blind-Saetzen (5 Seeds) sind eindeutig; der Benchmark steht an der Decke (rule_neg 1,0). Ein Modellgewinn von +0,05 ist dort rechnerisch nicht zeigbar. rule_neg bleibt die Referenz; "Modell besser" ist nicht belegt. Synthetische Ergebnisse sind keine Realweltleistung.
- **Offene Luecken im bundle-draft (von Codex benannt, noch nicht behoben):** AF_UNIX erlaubt; kein StateDirectory-Limit; Hash-Pruefung nur fuer `nano02.py`, Pruefpfad getrennt vom Oeffnen (TOCTOU); `CPUQuota` begrenzt Zeit, erzwingt aber keinen Single-Thread; `RuntimeMaxSec` wirkt bei `Type=oneshot` nicht (`TimeoutStartSec=900` begrenzt); keine Principal-Bindung, Einmalnutzung oder Ablauf durchgesetzt; Negativtests auf B unbewiesen. Nichts davon ist installiert oder eingereicht.
