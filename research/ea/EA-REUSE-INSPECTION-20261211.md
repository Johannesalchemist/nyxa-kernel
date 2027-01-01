# EA-Wiederverwendungsprüfung (nur lesend, 2026-12-11)

Anlass: Ari-These „Epistemic Architecture 2.0“ (EA-01…EA-08). Regel: erst prüfen, dann bauen. Status: **nichts implementiert**; Ari-Aussagen gelten als Vorschlag, nicht als verifiziert. Geprüft wurden README und Exportlisten, nicht die Laufzeit.

| EA-Paket | Vorhanden (Repo) | Lücke |
|---|---|---|
| EA-01 EpistemicObject + Zustandsautomat | `strategy-evolution/strategyEvolution.mjs`: `createCandidate`, `STATUS`, `transition`, `revoke`, `digest`, SRM-Tags; `epistemic-evolution`: `classify` (8 Kategorien), `toCandidateProposal` | Objekt mit Konkurrenzhypothesen, Geltungsbereich, Falsifikationstest; Zustände UNIDENTIFIABLE / NO_RELATION fehlen (nur `known_unknown`, `contradicted`) |
| EA-02 Hypothesenspeicher | `psl.mjs`: `relate` (entdeckte Relationen = `hypothesis`, ab 2 Beobachtungen `supported`), hash-verkettete Evidenz (`appendEvidence`/`verifyEvidence`); `relationalIntelligence.mjs`: `jointHypotheses` | Konkurrierende Hypothesen als Menge mit Posterior; Persistenz weiter nur über governten Kandidatenspeicher |
| EA-03 Informationsgewinn | `epistemic-evolution`: `scoreQuestion`/`portfolio` (Heuristik, kein EIG); `spa03/disc.py`: `eig`, `posterior` (Forschungscode, Python, Sandbox) | Portierung/Generalisierung des EIG nach `.mjs` mit Kosten-/Reversibilitäts-/Risikotermen |
| EA-04 Null-/Identifizierbarkeit | nichts Äquivalentes; SPA-03 D4/D3 zeigen den Mangel (31 % „NEW“ auf Zufallsdaten, Abstain 0,655) | Äquivalenztest für `NO_RELATION`, Identifizierbarkeitsprüfung, explizite Nullhypothese im Hypothesenraum |
| EA-05 Abhängigkeitsgraph / Rollback | `revoke`, `regressionWatch`, `auditStrategies`, `recurringError` (continuity); `relate`-Graph in PSL | Abhängigkeitsverfolgung widerlegter Erkenntnisse und Requalifikation |
| EA-06 Programmsynthese | `lingua-semantica` SPA-02/03: gegebene Operationsbibliothek + gelernte Wortzuordnung; Teil B nur Auswahl unter 15 Tabellen | echte typisierte Synthese fehlt; SPA-03 zeigt sie **nicht** |
| EA-07 Experiment-/Strategiegedächtnis | `strategy-evolution`, `strategy-library`; Strategiegedächtnis ist laut Beschluss eingefroren bis die semantischen Grundoperationen qualifiziert sind | Freigabe erst nach EA-01…04 |
| Immunsystem (These 6) | `continuity`: Redaktion, Quarantäne untrusted, `consolidate`; PSL: Kontraindikationen, `selectOrAbstain`; `evidencePassport` in `cee.mjs` und `psl.mjs` | Kontaminationsprüfung, Evidenzverfall als Mechanismus |

**Wiederverwenden:** Statusmaschine, Digest, SRM-Tags, Kandidatenvertrag (γ + Human Gate), Evidence Passport, hash-verkettete Evidenz, `regressionWatch`/`revoke`. **Neu:** nur Hypothesenmenge mit Posterior, EIG mit Kostenterm, NO_RELATION/UNIDENTIFIABLE, Abhängigkeitsgraph.

**Befundbezug (belegt, SPA-03):** Prädiktion ≠ Erkenntnis ist durch den Lauf gestützt (OpL ≙ TAG_op trotz schwächerer Supervision; D4-Fehler). Die Thesen 1, 5, 6, 7 sind dagegen **nicht** experimentell gestützt. Literaturverweise in Aris Text (BOED, Äquivalenztests, DreamCoder) habe ich nicht geprüft. Die Zuordnung zu LightNet/12 Nano-Modellen ist ungeprüft.

**Vorschlag (nicht gestartet):** SPA-04 = Prä-Registrierung eines Entscheiders mit explizitem NO_RELATION/UNIDENTIFIABLE (Äquivalenzgrenze vorab, Nullmodell wie D4, dieselben Schwellen D1–D6 plus neue Kriterien), danach EA-01 als reine Datenstruktur in `modules/cognition/epistemic-evolution/` auf der bestehenden Statusmaschine. Alles Sandbox, nicht `CONNECTED`.
