# Thinking 2.0: Stand Meta-/Supra-Meta-Ebene, Zusammenspiel, LightNet (2026-12-11)

Methode: Repo (Code, Tests, ADRs, Handoffs) gelesen, Tests ausgeführt, `grep -ri lightnet` über das Repo (12 Dateien). Zeitpunkt 2026-12-11. Keine Läufe, keine Änderungen an Runtime/Governance. Aussagen zu Dingen außerhalb des Repos (Aris Quellen, Runtime) sind **nicht** belegt.

## 1. Stand je Ebene (belegt)
| Ebene | Träger im Repo | Stand | Tests |
|---|---|---|---|
| Thinking (Moduswahl) | `cee.decideRoutes`, `ModeSelector` (`strategy-evolution/`), ACF | vorhanden, getestet; „Thinking 2.0" = deren Zusammenführung, **keine eigene Engine, Quelle (Q4 V3/Thinking 2.0) nicht im Repo** | strategy-evolution, cee-01 |
| Strategiewissen (Meta) | `strategy-library/psl.mjs` (PSL-01 v0.1) | IMPLEMENTED/TESTED, Sandbox, nicht CONNECTED; Referenzprompts und Arme A–F fehlen (bei Ari angefragt) | 8/8 |
| Meta-Learning | RRLP L3/L4 (`rrlp.mjs`) + CRG-01 `regeneration` | Kandidatenpfad mit unabhängigem Evaluator, Gamma, Owner; Meta-Learner G in CRG-01 v2: Tie-Break/Exploration offen | 6/6, 29 |
| Selbstmodell (L5) | `loop/selfModel.mjs` | Sandbox-Kopie des Datenmodells; Schreibrecht per E1 nur governt | 28/28 (loop) |
| Supra-Meta (L6) | RRLP `L6 lightnet_transfer` | **`conceptual`; `validateCandidate` verweigert** (`layer_conceptual`) | RRLP GOV-01 |
| Governance-Evolution (L7) | RRLP L7 | Regeln für Gamma/Owner; keine Selbstberechtigung | 6/6 |
Meta = Lernen über Strategien/Relevanz (L3/L4, PSL, CRG); Supra-Meta = Lernen über Beziehungen zwischen Lernenden und freiwilliger Austausch (L6 LightNet; RFI-05 „Supra-Meta-Gedächtnis"). Supra-Meta ist damit **nur als Vertrags-/Konzeptebene** vorhanden; keine Implementierung, kein Messergebnis.

## 2. LightNet: Fundort und tatsächlicher Implementierungsstand
- **Fundorte (alle Konzept/Verträge/Demo-Texte):** `rrlp.mjs` (L6, `status: "conceptual"`, `lightnet: voluntary_supra_meta, optIn`), `LS-CONTRACT.md` (isolierter Austauschpilot: versioniertes LS-Dokument + Herkunft + Einwilligung + Hash, nie automatische Übernahme, kein Konsenszwang), ADR-0004 (Agent Passport + Human Gate als Identitätsschicht, L0–L5 nur Teilnahme-/Lesestufen), `INSPECT-2026-12-06.md` (Klasse C, „keine Implementierung"), `research/dialogues-ei-01/PROTOCOL.md` (`unverified`), `research/crg-01/OPEN.md` Punkt 6, `evolutionAssistant.mjs` (Profil `lightnet_cooperation_navigator`: Fokus complementarity/resource, Einwilligung je Teilnehmer — **Konfigurationseintrag, kein Netzwerk**), Demo-JSON (Interessenstatement), Handoff R6.
- **Ergebnis: LightNet ist nicht implementiert.** Kein Dienst, kein Austauschformat im Code, keine Tests, keine Messung. Einziger Code-Bezug: ein Layer-Eintrag, der Kandidaten ablehnt, und ein Konfigurationsprofil. Aris Konzepttexte (L0–L5) liegen nicht im Repo.
- **Verhältnis zu RFI-05:** Das Supra-Meta-Gedächtnis („welche Beziehungen sind unter welchen Bedingungen sinnvoll?") wäre die inhaltliche Brücke; Voraussetzung wäre ein belegtes Beziehungswissen aus RFI-05/RFI-03, das es nicht gibt.

## 3. Zusammenspiel Modelltraining · Strategiegedächtnis · relationales Lernen (konkretisiert, Hypothese)
Ein Datenfluss über **vorhandene** Schnittstellen (keine neue Architektur):
1. **Modelltraining (Nano, RFI-01/02)** liefert pro Modell einen Evidence Passport (Stufe I: Fähigkeiten und Grenzen, z. B. Nano.02 v3 „kein kompositionaler Transfer"). → Selbstmodell-Kandidat `capability_limitation` (L5, Evaluator + Owner).
2. **Strategiegedächtnis (PSL)** bekommt aus den Passports Kontraindikationen („Nano.02 nicht bei `but`/Frage nutzen → Regel/LS statt Modell") und Strategien („nutze Regel C bei Negation"). `selectOrAbstain` wählt oder enthält sich; Fehlanwendung erzeugt nur Kandidaten.
3. **Relationales Lernen (RFI-01 → RFI-03)** erzeugt Beziehungskanten (`relate`, `co_activates`/`complements`) mit Evidenz aus Verbundläufen; erst Beziehungskanten mit unabhängiger Evaluation (Ersatzmodell-Test) werden Supra-Meta-Wissen.
4. **Rückkopplung** nur über Kandidaten: Beziehungswissen → PSL-Kontraindikation/Strategie („Verbund M1+M2 nur bei Tabellenfamilie X") → Moduswahl. Kein Schritt schreibt Autorität (RRLP erzwingt dies).
Prüfbare Aussage (vor jedem Bau): *Ein Router, der Passport-Grenzen (Stufe I) + Beziehungskanten (Stufe R) nutzt, hat auf einer Aufgabenmenge mit Konstruktionsholdout höhere Genauigkeit als einer, der nur Stufe I nutzt.* Das ist ein RFI-02/RFI-03-Experiment, **nicht beauftragt**; Hypothese, nicht Befund.

## 4. Offene Punkte
Q4 (V3/Thinking 2.0) und NRN-Quellen weiter nicht im Repo; PSL Arme A–F; CRG Stufe 2 (reale kleine Modelle, Owner-Entscheid); LightNet-Austauschformat; Codex-Review von rrlp/PSL im Verbund steht aus. Alle bestehenden HOLD/NO-GO bleiben.

## 5. Ergaenzung 2026-12-11 (Konsolidierung nach Nano.02 v4 und Nano-Slots)
- **Evidenzstand fuer das Zusammenspiel (Hypothese aus Abschnitt 3 bleibt Hypothese):** Nano.02 v4 (`integration/app-factory/NANO02-V4-RESULT-20261211.md`) zeigt als Teilbefund, dass getrennte Repraesentationen komplementaer sind: relationaler Arm R generalisiert Struktur (Konzession umgestellt, gestapelte Negation ~1,0; neuronale Arme 0,33–0,96), der Kontext-Mechanismus fehlt in R (F3 = 0,0, Status NOT_QUALIFIED). Das ist Stufe-I-Wissen (Passport-Grenze), kein Beziehungsbefund (Stufe R).
- **Konkretes Schnittstellenbeispiel:** Passport-Kontraindikationen aus den Nano-Slots (Registry `nano-slots-registry.json`: z. B. nano.07 irrefuehrende Schluesselwoerter, nano.09 Passiv/Negation, nano.06 Modell ueberflaggt) fuellen PSL-Kontraindikationen; die Registry selbst bleibt die einzige Quelle.
- **Neu im Repo:** `research/icl/ICL-RESEARCH-DRAFT-20261211.md` (Vermittlungsrelationen, Entwurf, HOLD) und `modules/cognition/relational-flow/RFI05-RELATIONSHIP-OBJECT-SPEC-20261211.md` (Beziehung als Wissensobjekt, Konzept, HOLD) – beide bauen auf `relate`/Store/Mailbox auf, keine neue Architektur.
- **LightNet bleibt: NICHT implementiert** (kein Code, kein Format, keine Messung; nur L6-Eintrag, Konfigurationsprofil, Konzepttexte).
