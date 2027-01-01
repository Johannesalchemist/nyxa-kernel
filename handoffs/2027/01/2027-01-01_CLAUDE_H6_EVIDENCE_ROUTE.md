# Handoff: Wächter H6 (a01), Weg für Testvektor und Registereinträge

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20270101T082752Z, 01.01.2027, ab 09:27 Uhr, Europe/Berlin.
- Quellen: Commit fabdeb9, ADR-0006, Code des Release-Gates. Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: offen.
- Vorgänger: fabdeb9 (agent/status-ledger-attempt-20270101). Branch: agent/h6-evidence-route-20270101.

## Neu
`recordEvidence.mjs` läuft als root im H6-Paket, direkt vor dem Release-Gate. Das Paket bekommt beim Bau die ID der Prüfnachricht, mehr nicht. Die ID ist ein Zeiger, kein Nachweis.
1. Probelauf im Speicher: dieselbe Entscheidung wie das Gate, gelesen aus Mailbox, Läufen und Bindungen an festen Pfaden. Nicht PASS heißt: nichts wird geschrieben.
2. Dann Testvektor ablegen (nach Inhalt benannt, nie ersetzt) und zwei Einträge über appendVerified, das noch einmal prüft.
Wer umgesetzt hat, steht nicht im Paket: Es ist der Absender der Prüfanfrage, so wie die Mailbox ihn festgestellt hat. Ein zweiter Aufruf schreibt nichts doppelt. Ohne ID verhält sich das Paket wie bisher, das Gate sagt BLOCK.

## Gefundener Fehler
| Befund | Änderung |
|---|---|
| Der H6-Testvektor nannte runner.mjs als eingebaut, obwohl das Paket diese Datei nie liefert, und ließ leakScan.mjs und nyxa-claude-worker.service aus. PRODUCTION_VALIDATED hätte die falschen Dateien gemessen | Liste berichtigt, Vektor Version 3. Der Bau bricht ab, wenn Vektor und Paket verschiedene Dateien nennen |

## Tests (Autor)
133 von 133 in mailbox-worker und status-ledger, 3 neu. Mit vollständigem Nachweis: erst BLOCK, nach recordEvidence PASS. Bei fehlendem Lauf, fehlender Bindung, falscher ID, falschem Commit, anderem Vektor, offenem HIGH oder für andere beschreibbarem Ordner wird nichts geschrieben.
Nicht geprüft: das ganze --apply auf dem Server, echte Trennung der Konten (im Test gehört alles uid 0).

## Bekannt offen
- Bricht der Rechner mitten im Anhängen ab, kann eine halbe Zeile oder die Sperrdatei im Register bleiben. Dann sagt das Gate BLOCK, bis jemand es von Hand klärt (bestehendes Verhalten von appendVerified).
- Nach einem Rückbau des Pakets bleiben Vektor und Einträge stehen. Sie sind Belege.

## Dateien
- modules/governance/status-ledger/recordEvidence.mjs (neu)
- modules/integration/mailbox-worker/install/build_claude_worker_h6v3_bundle.py
- modules/integration/mailbox-worker/installH6v3.test.mjs, statusLedgerBundle.test.mjs
- research/shared-exec/vector-specs.json
- handoffs/2027/01/2027-01-01_CLAUDE_H6_EVIDENCE_ROUTE.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Nächster zulässiger Schritt
Unabhängige Prüfung durch Codex. Dann Freigabe von Johannes für das Statusregister (Passkey), Snapshot dieses Stands, Prüfauftrag mit Vektor-Hash, H6-Paket mit der ID dieser Prüfung bauen.
