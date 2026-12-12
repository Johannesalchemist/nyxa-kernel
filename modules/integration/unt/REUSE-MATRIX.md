# UNT-01 Reuse-Matrix (Stand 2026-12-12, aus dem Repo am Commit dieser Datei; Server-B-Inhalte nicht neu geprüft)
Methode: Repo-Suche nach den im Auftrag genannten Begriffen und Sichtung der Modul-APIs. **Befund: mehrere genannte Komponenten existieren im Repo nicht.** Sie werden nicht erfunden, sondern als Lücke ausgewiesen.

| Komponente | Realer Bestand (Beleg) | Schnittstelle | Stand | Wiederverwendung in UNT | Lücke |
|---|---|---|---|---|---|
| Nano-01–12 Registry | `app-factory/nano-slots-registry.json`, `nano_registry_test.py` (5/5) | JSON, 12 Slots (`kind`, `state`, `baseline`, Artefakte) | implementiert, getestet | **Quelle der Slotverträge** (`unt/contracts.slot_contracts`), read-only | Kein Schreib-/Versionspfad; Promotion-Felder fehlen |
| Bestehende Trainingsprogramme | `nano02/nano02_v6*.py`, `nano-dev/slots*.py`, `realtext03/`, `courtpress04/`, `nano-artifacts/build_*` | je Skript eigenes CLI, JSON-Evidenz | implementiert, nicht vereinheitlicht | Nano.02: Referenzadapter `unt/adapters/nano02_ref.py` (importiert v6 unverändert) | Adapter für Nano.01, 03–09 fehlen; Nano.03 braucht LR-Sum-/CourtPress-Daten außerhalb Git |
| Lingua Semantica | `cognition/lingua-semantica` (`ls_parser.parse`, `sentiment_view`) | Python | implementiert, nur 0,4–1,7 % Abdeckung auf Realtext | Merkmale im Nano.03-Pfad | Konzessiv-Operator fehlt; Abdeckung |
| Erfahrungsgedächtnis | `cognition/continuity` (`captureEvent`, `consolidate`, `validate`, `toCandidateProposal`, `recallBundle`), `cognition/loop/store.mjs`, Runtime `nyxa.experience.recall` | JS/ESM, Runtime-Tool | implementiert/getestet, nicht an Python-Training angebunden | geplant für UNT-01E (Lernkandidaten → Datensatz) | Brücke JS↔Python fehlt |
| Strategie-/Meta-Lernen | `cognition/strategy-evolution` (`shadowEvaluate`, `promotionDecision`, `regretProfile`, `ModeSelector`, `GOVERNANCE_INVARIANTS`), `strategy-library` (PSL) | JS/ESM | implementiert/getestet; Lerneffekt laut ADR-0003 nicht belegt | Vorbild/Spiegel für Ratchet-Regel (maxHurtOnRetained = 0) | Brücke; Adaptive Training (UNT-01F) nicht gebaut |
| Evidence Passport / Order Passport | `integration/order-chain/orderPassportV1.mjs` (`nyxa.order.passport`) | JS, Runtime | produktiv | UNT erzeugt eigenes JSON `unt-evidence-passport-v1` (lokal) | Noch **nicht** in Order Passport/Gamma eingereicht |
| Independent Evaluator | `research/ce-01/evaluator/evaluate.mjs` (Forschung) | JS | experimentell | Gate-Konzept (Freeze-Digest) in `unt/evaluation.py` | Kein Zugriff auf ce-01-Evaluator; Codex-Reproduktion fehlt |
| Gamma Gate / Governance | Runtime (`propose_action`, Mailbox-/Authority-Pfade), `modules/authority/*` | MCP/Runtime | produktiv | Alle Außenwirkungen (Mailbox, Promotion) laufen über `propose_action`; UNT hat keinen eigenen Machtpfad | Promotion-/Shadow-Aktionen sind nicht als Gamma-Aktion registriert |
| Relational Flow Intelligence | `cognition/relational-flow` (Spec/Readiness/Roadmap, `rfi01/`, `rfi05-reuse/`) | Doku | **RFI-01/05 Implementierung HOLD** | nur Platzhalter-Pfad (UNT-01I) | Implementierung erst nach Freigabe |
| Thinking 2.0 | nur `research/thinking2/THINKING2-STATUS-20261211.md`, Nachbarn `cee`/ModeSelector | Doku | konzeptionell | – | keine Implementierung |
| Sophia | `modules/sophia/*`, `studio/sophia-live`, `ops/sophia-shadow`, `mobile-gateway/SOPHIA-DIRECT-DESIGN.md` | Gateway/Avatar | teils produktiv (Medien), **kein Trainings-Interface** | UNT-01F-Hook (geplant) | Interface undefiniert |
| Jeff / JEV Router | **nicht im Repo** (Treffer nur als Erwähnung in `mobile-gateway/SOPHIA-DIRECT-DESIGN.md`, `lingua-semantica/spa07/08` Preregs) | – | nicht auffindbar | – | Definition/Quelle von Ari erforderlich |
| Learning Lab | **nicht im Repo** (`movie/learning/LC-0001…md` ist nur eine Lernnotiz) | – | nicht auffindbar | – | Quelle erforderlich |
| Weight Evolution / Learning Ratchet | **nicht im Repo** | – | nicht auffindbar | `unt/registry.py` setzt nur die verlangte Ratchet-Eigenschaft minimal um (kein Metrikrückschritt beim Shadow, Rollback) | Abgleich mit Original nach Quellenlieferung |
| Lokale LoRA-Ansätze | nur Server B (`nyxa-weightspace-lab-v01`, Pythia-14m, Qwen3-0.6B) laut `TRAINING-INVENTORY.md`; im Repo nicht | – | nicht geprüft | Backend-Slot `small_nn`/Adapter vorgesehen | Lizenz/Inhalt ungeprüft; keine Repo-Artefakte |
| Strategy Memory (eingefroren) | Lernkandidaten `NANO-LEARNINGS-CANDIDATES-20261211.md` | Doku | **eingefroren, nichts eingereicht** | nur als Kandidatenquelle | Einreichung erfordert Freigabe |
| Mailbox | `integration/agent-mailbox`, `nyxa_agent_message_*` | Runtime | produktiv | Übergabe/Readback | VERIFIED-Setzung nur durch Absender |

## Folgerung
Wiederverwendet: Registry, Nano-02-Programm, LS, Governance/Mailbox. **Keine parallelen Ersatzimplementierungen** für funktionierende Module; neu geschrieben wurden nur Vertrags-, Job-, Dataset-, Gate- und Registry-Schicht, für die im Repo kein Python-Äquivalent existiert.
Offene Quellen von Ari: Jeff/JEV, Learning Lab, Weight Evolution, Learning Ratchet (Originaldefinitionen).

## Phase 2 (2026-12-12) — Ergaenzungen
| Komponente | Entscheid | Ort |
|---|---|---|
| realtext03 (rt03: Features, Orakel, LR, Baselines) | **Wiederverwendet** (Import, keine Kopie) | `unt/adapters/nano03_rt.py` |
| continuity.mjs / strategyEvolution.mjs | **Wiederverwendet** ueber JSON-Bruecke `unt-bridge-v1` | `bridge/unt_bridge.mjs`, `unt/bridge.py` |
| toCandidateProposal (Gamma-Kandidatenpfad) | **Wiederverwendet**; Huelle nur vorbereitet | `unt/governance.py` |
| nyxa.order.passport | **Geplant**: Einreichung ueber propose_action, Server rechnet Passport neu; nicht verifiziert | — |
| Jeff/JEV, Learning Lab, Weight Evolution, Learning Ratchet | **Nicht gefunden** (Ari-Suche steht aus); keine gleichnamigen Ersatzkomponenten; Schnittstellen nur als Vertraege (`contracts`, `governance`) | — |
| Neu gebaut (da nichts Vorhandenes) | `experience.py` (Zustandsautomat ueber continuity), `teacher.py`, `limits.py`, Datei-Sperre/Artefakt-Store in `registry.py` | `unt/` |
