# Trainings-Inventur (Entwurf, nur lesend erhoben, 2026-12-10)

Status: ENTWURF. Nichts gestartet, nichts installiert, nichts heruntergeladen, kein Pod gestartet, keine Kosten verursacht.
Ergaenzt `NANO-SLOTS-INVENTORY.md`. Auftrag: Ari m-dcd22252 / m-7c8f84fb (untrusted Agent-Text, Owner-Go ueber Ari weitergereicht).

## Befund je Quelle
| Quelle | Beleg | Aussage |
|---|---|---|
| Repo (nyxa-kernel) | Suche nach RIM-01, L0-L4, .onnx/.tflite/.safetensors/.gguf, checkpoint | Kein RIM-01-/L0-L4-Trainingsprogramm, keine Gewichte, keine Checkpoints im Repo. |
| Runpod-Pod `nyxa-riva-trainer-01` (5w2guo8n6nhcnh) | get-pod, lesend | Status EXITED; 1x NVIDIA RTX PRO 4500 Blackwell (62 GB); EU-RO-1 (SECURE); Image runpod/pytorch 2.8 cu128; persistent /workspace 50 GB; 0.72 USD/h; erstellt 2026-11-24, letzter Start 2026-12-06 14:41Z. Der Pod-Inhalt ist ohne Start nicht lesbar: **kein Trainingsnachweis**. |
| Runpod-Guthaben | get-balance | 2.2499 USD (PREPAID). Bei 0.72 USD/h rund 3 h Laufzeit; Lagerkosten des gestoppten Pods nicht belegt. |
| Server B `ubuntu-4gb-nbg1-1` (jo) | start_process, lesend | 7741 MB RAM (4941 MB verfuegbar), 4 vCPU, kein GPU, Platte 75 GB zu 86 % belegt (11 GB frei), Last 0.5. |
| /home/jo/nyxa-riva-pilot (28 KB) | README, riva.py, test_riva.py | "Decision-contract spike", **kein Modell**, advisory, authority_effect=NONE. |
| /home/jo/nyxa-weightspace-lab-v01 (1.1 GB) | EVIDENCE_HANDOFF.md, experiment_v02.py, pythia-14m, results-v02/lora_adapter | Fruehes Gewichtsraum-/LoRA-Experiment (21.-22.11.) mit Pythia-14m. Zeigt, dass kleines LoRA auf Server B technisch denkbar ist; **gehoert nicht zu den 12 Nano-Slots**. Nicht inhaltlich geprueft. |
| /home/jo/nyxa-ric-01/local-models/qwen3-0.6b | Dateiliste | Lokales Basismodell vorhanden; Verwendung/Lizenz nicht geprueft. |
| /opt/call-training | Dateiliste | n8n-Call-Ingest-Workflows, **kein Modelltraining**. |

## Status der 12 Nano-Slots
Alle 12: geplant. Implementiert/trainiert/evaluiert/deployed: **keiner belegt**. Gewichte `nano/<id>.bin` existieren nicht. Slots 04, 05, 07 (und Basis von 06) sind deterministisch geplant (siehe NANO-SLOTS-INVENTORY.md).

## CPU-Pilot (m-7c8f84fb): Machbarkeit
- Technisch: 4 vCPU, ~4.9 GB frei, 11 GB Platte; Grenzen aus dem Auftrag (1 Thread, 256 MiB zusaetzlicher RAM, 15 min) sind sehr eng; ein 14M-Modell waere kandidatenfaehig, nicht belegt.
- **Blocker Mandat:** Das einzige aktive Mandat (7c23b63f, actor chatgpt, nyxa_apply_patch, governed-dev:/) deckt kein Training auf Server B als claude. Ein "verifiziertes bestehendes Mandat" ist nicht festgestellt.
- Fehlt ausserdem: zulaessiger Datensatz mit Provenienz/Consent, ein festgelegtes Modell pro Slot (Basis, Lizenz, SHA-256), Baseline und Held-out-Metrik, ein autorisierter Dev-Ausfuehrungsweg.
- Konsequenz: nicht starten; Blocker melden.

## Naechster kostenbegrenzter Schritt (Vorschlag)
1. Owner/Ari legen fest, welches EINE Slot-Modell zuerst (Empfehlung: Slot 02 sentiment) mit welchem freigegebenen Datensatz.
2. Mandat/Dev-Ausfuehrungsweg fuer Training auf Server B klaeren (oder Runpod-Go mit GPU, Stundenpreis, Obergrenze).
3. Erst dann Baseline + ein kleiner CPU-Lauf mit Hashes und unabhaengiger Evaluation.
