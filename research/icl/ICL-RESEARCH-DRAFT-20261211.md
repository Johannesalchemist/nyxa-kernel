# Intercommunicable Languages (ICL) – Forschungsentwurf (2026-12-11)

**Status: Forschungsentwurf. Implementierung HOLD, Produktivintegration NO-GO.** Keine Quelle ausserhalb des Repos belegt; Aussagen sind Hypothesen oder Konzept, nicht Befund.
Verbindliche Leitplanke: **keine intransparenten Kommunikationskanaele zur Umgehung von Kontrollmechanismen.** ICL ist Vermittlung zwischen Repraesentationen, nicht ein Kanal an der Governance vorbei.

## 1. Fragestellung
Verschiedene Modelle haben eigene interne Repraesentationen (Nano.02 Logreg-Features vs. relationale Operatoren vs. Regeln). Kommunikation soll nicht ueber geteilte Interna laufen, sondern ueber **pruefbare semantische Vermittlungsrelationen** zwischen den Repraesentationen.

## 2. Anschluss an Bestehendes (Wiederverwendung, kein neuer Speicher)
| Baustein | Rolle fuer ICL | Fundort |
|---|---|---|
| Lingua Semantica (LS) | gemeinsame, versionierte, hashgebundene Austauschhuelle (LS-Dokument + Herkunft + Einwilligung); nie automatische Uebernahme | `modules/cognition/lingua-semantica/LS-CONTRACT.md`, `ls_contract.py` |
| Nano.04 / SPA-Familien | Messbare Zwischenebenen (Rollen, Relationen) als Vermittlungsvokabular | `lingua-semantica/nano04`, `spa0*` |
| RRLP `relate` | Vermittlungsrelation als typisierte, versionierte Kante (`transfers_to`, `refines`, `supersedes`), Evidenz Pflicht, `affects_authority:false` | `modules/cognition/loop/rrlp.mjs` |
| Mailbox (governed) | einziger Transport; jede Nachricht identitaets- und hashgebunden, auditierbar | Mailbox/`nyxa_agent_message_send` |
| RFI-01..05 | Messleiter I/E/K/M/R fuer Verbundwirkung; RFI-05 Beziehungsobjekt | `relational-flow/` |

## 3. Konzept: Vermittlungsrelation
Eine **Mediation** `M(A→B; Gegenstand)` ist ein Wissensobjekt (Kandidat im governten Speicher), nicht ein Kanal:
- `source_repr`, `target_repr` (Referenzen auf Modell-/Repraesentations-IDs und Versionen, siehe RFI-05-Beziehungsobjekt)
- `mapping` (explizit, inspizierbar: Tabelle/Regel/lineare Abbildung mit Hash; kein verstecktes Vektorprotokoll)
- `invariants` (was erhalten bleiben muss: z. B. Polaritaet unter Negation, Rollenzuordnung)
- `test_suite` (Vermittlungstests: Nachrichten in A, Rueckuebersetzung/Entscheidung in B)
- `evidence`, `uncertainty`, `effectiveness` (Messwerte je Kontext)
Jede Uebertragung erzeugt ein **Austauschprotokoll** (Klartext/LS, Hash), das ein unabhaengiger Beobachter ohne Zugang zu Interna lesen und nachpruefen kann.

## 4. Forschungsfragen und Messung (alles nur vorab festlegen, nichts gebaut)
1. **Bedeutungserhalt:** Bleibt die semantische Invariante (z. B. Nano.02-Label/Operator-Struktur) nach Vermittlung A→B→A? Mass: Rundreise-Treue auf Holdout-Familien mit Konstruktionsholdout (analog Nano.02 v4).
2. **Uebersetzbarkeit:** Welche Konstruktionen sind uebersetzbar, welche nicht? Ergebnis = explizite **Nicht-Uebersetzbarkeitsliste** (Floor) statt erzwungener Abbildung.
3. **Komplementaritaet:** Wann liefert B (relational) was A (neuronal) nicht kann? Evidenz aus Nano.02 v4: R traegt Struktur (F1/F2), N traegt Lexik-Naehe; Kontext (F3) keiner. Vermittlung lohnt nur, wenn Wirkungsgewinn gegen beste Einzelnutzung > Vorgabe (RFI-Leiter K/M).
4. **Persistentes Wissen ueber Kommunikationsbeziehungen:** Mediation als RFI-05-Beziehungsobjekt (Version, Historie, Kontext, Wirksamkeit, Uebertragbarkeit bei Modelltausch).
5. **Semantische Drift und unabhaengige Beobachtbarkeit:** Drift = Abweichung der Rundreise-Treue ueber Versionen/Zeit. Beobachter nur mit Protokollzugriff (kein Modellzugriff). Drift-Schwelle loest HOLD der Mediation aus, nicht Autokorrektur.
6. **Deterministische Governance:** Nur Mailbox/LS-Transport; Hash/Identitaet je Nachricht; Mediation wirkt nur als Kandidat bis Evaluator + Gamma/Johannes; keine Rechteerweiterung; Abbruch bei Protokolluecken.

## 5. Ausdruecklich ausgeschlossen
Gemeinsame verdeckte Latentraeume; steganografische/komprimierte Nachrichten ohne Klartext-Pruefpfad; Kommunikation ausserhalb der Mailbox; Selbstaenderung von Mediationen ohne Evaluator; Wirkung auf Autoritaet/Rechte.

## 6. Naechste Schritte (nur Entwurf; Umsetzung HOLD)
a) Pruefplan fuer Fragen 1–2 auf Nano.02-Repraesentationen (N1 vs R) als Einwegvermittlung mit expliziter Tabelle; b) Abstimmung mit RFI-05-Spezifikation (Beziehungsobjekt als Traeger); c) Codex-Review des Entwurfs, bevor irgendetwas gebaut wird.
Offen/ungeklaert: ob zwei Repraesentationen ohne gemeinsame Ontologie ueberhaupt eine verlustarme Vermittlungstabelle zulassen; ob Rundreise-Treue ein gueltiges Mass ist (kann Invarianten vortaeuschen); wie Drift von legitimer Verbesserung getrennt wird.
