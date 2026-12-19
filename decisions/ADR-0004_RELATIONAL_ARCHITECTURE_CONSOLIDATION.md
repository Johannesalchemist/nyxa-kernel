# ADR-0004 — Relational Architecture Consolidation & Evolutionary Governance

Status: **PROPOSED** (nicht freigegeben) · 2026-12-06 · Autor: Claude Code (agent) · Auftrag: Owner Johannes Süß,
Architektur-Handoff v0.1 (Synthese Ari) · Basis: `research/architecture-consolidation/INSPECT-2026-12-06.md`, ADR-0003
Grenzen: keine Produktionsänderung, keine Runtime-Writes, keine Autoritätserweiterung, keine Änderung konstitutioneller Regeln.

## 1. Kontext
Der Handoff beschreibt sechs logische Ebenen (Nano, Thinking, Core, Meta-Learning & Governance, Nodes, LightNet) und
ein gemeinsames Lernprinzip: rekursive Verbesserung der Qualität von Beziehungen. Die Inventur zeigt: Governance und
Identität existieren produktiv, Kognition existiert getestet aber unverbunden (ADR-0003), mehrere Ebenen nur als Konzept.

## 2. Entscheidungsvorschlag
1. **Keine parallele Architektur.** ADR-0004 erweitert ADR-0003; der Cognitive Loop (Shadow) bleibt der einzige Lernpfad.
2. **Ebenen-Zuordnung** (logisch, nicht physisch):

   | Ebene | Träger | Status |
   |---|---|---|
   | Nano | – | conceptual; erst nach NANO-01-Machbarkeit |
   | Thinking | `cee.decideRoutes`, `ModeSelector`, ACF-Politik | T/E; „Thinking 2.0“ = deren Zusammenführung, keine neue Engine |
   | Core | Runtime Self-Model (read) + Forschungs-Selbstmodell (`loop/selfModel.mjs`) + Experience/Continuity | P/T |
   | Meta-Learning & Governance | Gamma + E0 + Authority V2 + Human Gate; Strategy-Evolution mit γ-Übernahme; unabhängige Evaluatoren | P/T |
   | Nodes | `research/*`, Sandbox/Shadow; Hunter/HammerHAI nur nach Verfügbarkeitsprüfung | E/C |
   | LightNet | Agent Passport + Human Gate als Identitätsschicht; L0–L5 nur Teilnahme-/Lesestufen | C |

3. **Relationales Gedächtnis:** typisierte Kanten (12 Typen aus Handoff §6) als Einträge im vorhandenen append-only
   Store (WP3a-Format), versioniert und re-attribuierbar. `supersedes` und Provenienz werden wiederverwendet.
   `affects_authority` ist eine **Markierung ohne Wirkung**; sie erzeugt höchstens einen Prüfbedarf über den governten Pfad.
4. **Axiome AX-01…AX-12** als versionierte Kandidaten-Registry (Herkunft, Grenzfälle, Revisionsbedingung, offene Fragen).
   Status aller Axiome: `candidate`. Annahme oder Änderung nur durch Johannes. Technische Durchsetzung nur dort, wo bereits
   ein Mechanismus existiert (AX-02/07/09 ↔ Gamma C2/C3, Mandate, Human Gate); sonst Prüfregel, keine Behauptung.
5. **Evolutionäre Governance:** Vorschlag → Simulation/Diskurs → unabhängige Evaluation → **Owner-Entscheidung + Human Gate**
   → Integration. Diskurs, Simulation oder Mehrheit erzeugen nie operative Berechtigungen (Trennung Regelentwicklung/Autorisierung).
6. **Prüfgruppen** RC-01, RI-01, EI-01, EG-01, LN-01, SI-01, NANO-01 als vorregistrierte Protokolle unter `research/`,
   mit Baselines, Ablationen, Holdouts; negative Ergebnisse werden berichtet.

## 3. Konsequenzen
- Neu zu bauen (Phase 3/4, Sandbox): Kantentypen + Store-Adapter, Axiom-Registry + Validator, RC-01-Harness.
- Nicht zu bauen ohne neue Entscheidung: LightNet-Dienste, Nano-Client, Self-Model-Schreibpfad, neue Mandatstypen.

## 4. Offene Entscheidungen für Johannes
- E1 Self-Model-Schreibrecht (Konflikt K1 mit ADR-0003 §7).
- E2 Erneuerung der Operator-Registry (HOLD registry_expired).
- E3 Freigabe der Quellen: 21 Systemfehler/7 Klassen, Nora-Gespräche (redigiert, mit Einwilligung), Map Principle, V3, Thinking 2.0.
- E4 Annahme von ADR-0004 als Arbeitsgrundlage für Phase 2–4.

## 5. Prüfung
Codex: Code-/Integritätsreview je Phase. Ari: Synthese, Evaluationsdesign, Red Team (Phase 6). Ein Merge ersetzt keine Freigabe.

## Revision 1 (2026-12-06, Owner-Entscheidungen)
- **E1 entschieden:** Johannes Süß: „Self-Model darfst du beschreiben.“ Damit ist Konflikt K1 (ADR-0003 §7) für dieses Programm
  aufgehoben. Umsetzungsregel: Schreibzugriff auf das Self-Model nur über den governten Pfad (Kandidat → unabhängige Evaluation
  → Gamma/Mandat), jede Änderung mit Provenienz, append-only Änderungshistorie und Rücknahme; keine Änderung an Identitätskern
  oder Autoritätsangaben ohne gesonderte Owner-Freigabe (AX-02/AX-07).
- **E2 in Arbeit:** Passkey-Paket zur Registry-Verlängerung (Rev 3→4, +7 Tage) zur Freigabe vorgelegt, Request 78949e01.
- **E3 delegiert:** Quellen Q1–Q4 über Ari angefordert (Mailbox `m-9b33b074748a97d10b137d6863dfbdb4`, QUEUED).
- **E4 offen:** Annahme von ADR-0004 als Arbeitsgrundlage.

## Revision 2 — 2026-12-06 (Phase 2 Sandbox, RRLP)

- **E2 erledigt:** Route-Registry auf rev 4 erneuert (gültig bis ca. 2026-12-13T18:45Z), PREFLIGHT_OK auf A und B.
- **E4 angenommen:** Phase 2 auf Basis von Rev. 1 freigegeben; konstitutionelle Endfreigabe bleibt bei Johannes.
- **RRLP-Sandbox:** `modules/cognition/rrlp/rrlp.mjs` (+Tests RC-01, GOV-01, EVAL-01, REC-01, AX-01, IF-01).
  - Sieben Schichten L1–L7, ein Lernvertrag (`validateCandidate`), unterschiedliche Rechte je Schicht (Eval/γ/Johannes).
  - Relationen und Axiome als neue `kind`s (`relation`, `axiom`) im **bestehenden** WP3a-Store — keine parallele Speicherstruktur.
  - `adoptionStatus` meldet nur fehlende Freigaben; keine Schicht ändert Autorität, Identitätskern, Mandate oder γ.
  - Begrenzte Rekursion: Tiefe, Schritt- und Zeitbudget, Konvergenz, Verbot der Aufwärtsreferenz.
  - L6 LightNet, Nano, Twin-Simulation: nur konzeptionelle Schnittstellen; Diskurs/Drill/Simulation liefern nur Evidenz.
- **Offene Abhängigkeiten (nicht rekonstruiert):** Q1 21 Systemfehler / 7 Fehlerklassen, Q2 Nora-Gespräche, Q3 Map Principle, Q4 V3/Thinking 2.0, Q5 Aris RRLP-v0.2-Prototyp (weder im Repo noch in den letzten 10 Mailbox-Nachrichten gefunden). Axiomtexte AX-01–AX-12 werden erst mit gesicherter Quelle eingetragen.
- **Review:** Codex (Architektur + Sicherheit), Single-Writer.
