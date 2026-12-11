# RFI-05 – Beziehung als eigenes Wissensobjekt (konzeptionelle Spezifikation, 2026-12-11)

**Status: Konzept. RFI-05-Implementierung HOLD. Keine neue Speicherarchitektur ohne nachgewiesenen Bedarf.**
Grundlage: `rfi05-reuse/relationshipObjectFit.test.mjs` (6/6): der bestehende append-only, hashverkettete Store (`loop/store.mjs`) plus `rrlp.relate` kann ein Beziehungsobjekt **ohne Schemaaenderung** tragen. Einzige Luecke: n-aere Teilnehmer sind nur Konvention in `context`.

## 1. Wiederverwendung (Befund aus Code)
| Anforderung | vorhanden | Luecke |
|---|---|---|
| stabile Identitaet | Store-ID/Hash; `relate` mit `supersedes`-Kette | Beziehungs-ID nicht an Teilnehmer gebunden |
| Versionierung | `supersedes`, append-only | – |
| Historie | Hashkette + Kandidatenpfad (propose → Evaluator → gamma/Johannes) | Sicht „Historie einer Beziehung" ist nur Abfrage ueber `supersedes` |
| Evidenz | Pflicht bei `relate` | Unsicherheit nur als Freifeld |
| Kontext | `context`-Feld | unstrukturiert |
| Uebertragbarkeit | RELATION_TYPES `transfers_to` | Modelltausch-Semantik nicht definiert |
| Teilnehmeridentitaeten | Agent Passport (ADR-0004) | keine Bindung Beziehung↔Passport |

## 2. Beziehungsobjekt (logische Felder, kodiert als `relation`-Eintrag + strukturierter `context`)
- `rel_id`: stabil = hash(sortierte Teilnehmer-IDs, `relation_type`, `frame_id`); aendert sich nicht ueber Versionen.
- `participants[]`: Passport-/Modell-IDs mit `role` und `participant_version` (Bindung: ein Teilnehmerwechsel ist neue Version, nicht neue Identitaet, sofern `successor_of` belegt).
- `relation_type`: aus `RELATION_TYPES` (`co_activates`, `refines`, `transfers_to`, …); neue Typen nur per Kandidat + Evaluator.
- `version`/`supersedes`: wie `relate`.
- `history`: abgeleitet (Abfrage), nicht doppelt gespeichert.
- `context`: `{task_family, construction_family, resource_regime}` strukturiert; Wirksamkeit gilt nur dort.
- `effectiveness[]`: Messungen je Kontext (Mass, Wert, n, Intervall, Lauf-/Evidenz-Hash).
- `evidence[]`, `uncertainty` (Zahl 0..1 + Begruendung); `affects_authority:false` bleibt erzwungen.
- `transfer`: Regeln bei Modelltausch: `carry` (gilt weiter, wenn `participant_version` kompatibel nach Test), `retest` (Beziehung wird nach Tausch als ungeprueft markiert, bis neue Messung vorliegt), `drop`. Default `retest` – Beziehungswissen ueberlebt nie ungeprueft.

## 3. Abgrenzung
Beziehung ≠ Modellfaehigkeit (Evidence Passport, Stufe I) und ≠ Strategie (PSL). Sie verweist auf beide. Supra-Meta-Wissen (LightNet, **nicht implementiert**) waere eine Menge solcher Objekte plus Austauschregeln – erst nach belegtem Beziehungswissen.

## 4. Nachweis des Bedarfs (Bedingung fuer jede Implementierung)
RFI-01-Hauptlauf muss zeigen, dass Beziehungen **ueber** Einzelmodellwirkung hinaus Wirkung haben (Stufe R > I/E/K/M auf Holdout). Ohne diesen Befund bleibt RFI-05 Konzept; die n-aere-Teilnehmer-Luecke wird dann erst als minimaler Schema-Zusatz (`participants`) beantragt, nicht als neue Architektur.

## 5. Offene Fragen
Identitaet bei Teilnehmerersatz (Nachfolger-Beleg wer pruefen?); Umgang mit Beziehungsdrift (siehe ICL-Entwurf Frage 5); Skalierung der Abfrage „Historie".
