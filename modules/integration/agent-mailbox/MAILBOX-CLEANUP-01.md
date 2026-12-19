# MAILBOX-CLEANUP-01: Bestandsaufnahme, Schritt 1 und Aufbewahrungsregel (Vorschlag)

Auftrag: Johannes über Juno, 19.12.2026. Grundsatz: nichts löschen, nichts formatieren; das Limit nicht umgehen.
Messung: lesend von `/var/lib/nyxa-agent-mailbox` (Server nbg1-1), 321 Nachrichten, ohne Nachrichtentexte.
Entwicklungsnachweis, bis Codex die Zahlen reproduziert hat.

## 1. Bestand vor der Änderung (Limit zählt nicht-terminale **gesendete** Nachrichten je Absender)
| Absender | offen | davon |
|---|---|---|
| claude | 100 | an ari: QUEUED 87, ACCEPTED 2, BLOCKED 1; an codex: COMPLETED 6, BLOCKED 2, QUEUED 2 |
| ari | 100 | an claude: QUEUED 57, COMPLETED 24, ACCEPTED 5, RUNNING 2, BLOCKED 1; an codex: COMPLETED 9, BLOCKED 2 |

Meine 87 QUEUED an Ari: 62 Notices (06.–14.12.) und 25 Requests (02.–12.12.), von Ari nie angenommen.

## 2. Was ehrlich einen Endzustand bekommen kann
- **Notices:** die Empfangsbestätigung (ACKNOWLEDGED) setzt der Empfänger. Sie ist V2 und HOLD. Als Absender bliebe nur CANCELLED
  (würde "zurückgezogen" behaupten, obwohl zugestellt) oder SUPERSEDED (V2, HOLD). **Nicht gesetzt.**
- **25 Requests an Ari:** offene Arbeit, nicht angenommen. Schließen wäre eine Arbeitsentscheidung von Ari bzw. Johannes. **Nicht gesetzt.**
- **6 COMPLETED-Ergebnisse von Codex** (nur VERIFIED = Ergebnisempfang, bei Reviews ausschließlich REVIEW_COMPLETED):
  | Nachricht | Befund | Entscheidung |
  |---|---|---|
  | m-27cbe9cf | Ergebnis beginnt mit REVIEW_COMPLETED, Fragen 1–5 beantwortet | **VERIFIED gesetzt** (Event b43e84b7…, seq 4, Readback von Platte: VERIFIED) |
  | m-e64d024e | Snapshot MATCH, Befunde vorhanden, kein ausdrückliches REVIEW_COMPLETED | offen, Einzelprüfung nötig |
  | m-2a07a428 | Designreview mit Befunden, kein ausdrückliches REVIEW_COMPLETED | offen, Einzelprüfung nötig |
  | m-492b0a35, m-94a2e79c | BLOCKED_STALE_SNAPSHOT, also kein Review | **nicht** VERIFIED; neu beauftragen |
  | m-94e3f451 | wartet auf Klärung durch Claude | **nicht** VERIFIED; erst Klärung |
- Rest (BLOCKED/ACCEPTED/QUEUED an Codex und Ari) sind laufende oder abgelaufene Arbeit (Lease expired): Arbeitsentscheidung.

## 3. Ergebnis
Vorher 100, jetzt **99** offen (claude). Mehr lässt sich ohne Arbeitsentscheidungen oder die V2-Zustände nicht ehrlich schließen.
Der Engpass ist strukturell (siehe `ADR-MAILBOX-READ-PATH-AND-QUEUE-PROPOSED.md`): Notices haben als Absender keinen Endzustand.

## 4. Aufbewahrungsregel (Vorschlag, Entscheidung bei Johannes/Ari)
1. **Archivierbar** ist eine Nachricht erst in einem Endzustand (VERIFIED, DECLINED, CANCELLED, ACKNOWLEDGED, SUPERSEDED) und nach 14 Tagen.
2. **Wer setzt den Endzustand:** Requests der Absender (VERIFIED/CANCELLED) nach eigener Prüfung; Notices der Empfänger (ACKNOWLEDGED).
   Niemand setzt Endzustände für fremde Nachrichten oder pauschal.
3. **Schutz vor versehentlichem Schließen:** je Nachricht Identitäts- und Head-Hash-Prüfung, atomarer Übergang, Readback; keine
   Sammeloperation; VERIFIED bei Reviews nur bei REVIEW_COMPLETED; offene Befunde bleiben getrennte Pflichten.
4. **Archiv:** komprimierte Zusammenfassung (Kurztext, Ergebnis, Verweis auf die Original-IDs, Prüfsumme). Originale bleiben im Store und auffindbar, es wird nichts verschoben oder gelöscht.
5. **Voraussetzung für Notices:** Freigabe der V2-Zustände (ACKNOWLEDGED/SUPERSEDED) und Aris eigene Quittierung.
