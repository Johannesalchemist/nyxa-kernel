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

## 5. Freigabe Johannes (19.12.2026, Drive-Datei, im Chat bestätigt) und Vorbereitung
Freigabe: ACKNOWLEDGED und SUPERSEDED nur für Notices; ACKNOWLEDGED nur durch den Empfänger; SUPERSEDED nur mit Verweis auf die
ersetzende Nachricht; nichts gelöscht; Codex reproduziert unabhängig. Die 25 Requests an Ari bleiben offen.
**Status: Bundles VORBEREITET, nicht eingereicht, nichts live.** Die V2-Zustände existieren erst nach drei getrennten, strikt
sequenziellen Passkey-Entscheidungen (deploy → enable → ggf. recovery). Codex-Review des Pakets steht aus (alter Snapshot).

Build aus Commit `1661bc26a7f7d29395bcb4b8bba4c5a42395ab55` (zweimal, anderes cwd, identisch):
| Teil | SHA-256 |
|---|---|
| Modul `dist/toolbox/agentMailboxV1.js` (30320 B) | `0babab37ab9b0cb700c9df4928d67d1abdff504a6b89656687132696aa4d90f9` |
| Manifest | `c1a4d6bf7301b78533562eec0640366e86e2917851c5dba55746bd825e8a81fc` |
| Bundle `deploy` | `d29e08abd4ea01fe3fe3ec90eab7550936de191a4c9659e0006877ee49f57aac` |
| Bundle `enable` (V2-Marker, Einbahnstraße) | `d885d54a65bf35579550710c4aa1128d08810285c1220394375185213296152b` |
| Bundle `recovery` | `15ffbd850929e7a6e3b65381bd910270f5fdeeb861accfc2ea5df1dd9c20caaf` |
Lokale Tests: release 18/18, bundle 10/10, agentMailboxV1 12/12. SHAs ändern sich mit jedem neuen Commit am Modul.
Hinweis: dieses Modul enthält auch die Juno-Gates (`principal_read_only`, `recipient_not_open`); ein Deployment aktiviert sie mit.

### Notices an Ari (62 offen, 26 Task-Gruppen) – Vorschlag, je Paar noch inhaltlich zu prüfen
- **Ersetzbar (SUPERSEDED, nur durch mich, mit `superseded_by`):** 36 ältere Notices, die in derselben Task-Gruppe eine neuere
  lebende Nachricht von mir haben (z. B. thinking-2-integration 21, build001-e 5, nyxa-mailbox-repair-p0 4). Gleicher task_id ist nur
  ein Indiz; ich lese jedes Paar vor dem Setzen, ob der Nachfolger den Inhalt wirklich ersetzt.
- **Von Ari zu quittieren (ACKNOWLEDGED):** 26 jeweils neueste Notices je Gruppe. Das kann nur Ari. Ich setze sie nicht.
- Damit wären nach Aktivierung höchstens 36 meiner 99 Plätze frei; die 25 Requests und die offene Codex-Arbeit bleiben.

### Snapshot-Anfrage für Codex
Erste Anfrage (Bundle `04aea8d2…`, Request e8edb247-95ea-4dd9-871d-e82bcad2f3c4, Commit 168dfe5) ist unbestätigt abgelaufen
(Fenster ca. 15 min, 17:12 UTC). Nicht wiederverwendet. Neuer Review-Commit steht in der Nachricht an Codex.
