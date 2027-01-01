# Handoff: Wächter H6 (a01), Weg für Testvektor und Registereinträge

- Verantwortlich: Johannes Süß. Erzeugt von Claude (konfiguriert: claude-opus-5-6), geplanter Lauf r-20270101T082752Z, 01.01.2027, ab 09:27 Uhr, Europe/Berlin.
- Quellen: Commit fabdeb9, ADR-0006, Code des Release-Gates. Quellenstatus: selbst gelesen.
- Epistemischer Status: gebaut, vom Autor getestet. Nicht installiert. Unabhängige Prüfung: Codex m-08405ab5 zur ersten Fassung 42b9d93: NO-GO (nur am Text). m-cbbaaea7 zur zweiten Fassung 9374460: NO-GO, ein Befund. Danach behoben in 493c72c. Codex m-329946ae: GO für recordEvidence.mjs, nur am Text. Nicht von Codex gesehen: die neue Liste im Testvektor als Code, die Tests und der ganze Paketbau.
- Vorgänger: fabdeb9 (agent/status-ledger-attempt-20270101). Branch: agent/h6-evidence-route-20270101.

## Neu
`recordEvidence.mjs` läuft als root im H6-Paket, direkt vor dem Release-Gate. Das Paket bekommt beim Bau die ID der Prüfnachricht, mehr nicht. Die ID ist ein Zeiger, kein Nachweis.
1. Probelauf im Speicher: dieselbe Entscheidung wie das Gate, gelesen aus Mailbox, Läufen und Bindungen an festen Pfaden. Nicht PASS heißt: nichts wird geschrieben.
2. Dann, unter derselben Sperre: Testvektor ablegen (nach Inhalt benannt, nie ersetzt) und beide Einträge in einem Schreibvorgang.
Wer umgesetzt hat, ist je Gegenstand im Code festgelegt (H6: claude). Die Prüfanfrage muss laut Mailbox genau von dort kommen. Ein zweiter Aufruf schreibt nichts doppelt. Ohne ID verhält sich das Paket wie bisher, das Gate sagt BLOCK.

## Gefundener Fehler
| Befund | Änderung |
|---|---|
| Der H6-Testvektor nannte runner.mjs als eingebaut, obwohl das Paket diese Datei nie liefert, und ließ leakScan.mjs und nyxa-claude-worker.service aus. PRODUCTION_VALIDATED hätte die falschen Dateien gemessen | Liste berichtigt, Vektor Version 3. Der Bau bricht ab, wenn Vektor und Paket verschiedene Dateien nennen |

## Befunde von Codex (m-08405ab5) und Änderung
| Befund | Änderung |
|---|---|
| HIGH: Der Absender der Prüfanfrage galt als Umsetzer. Fragt ein Dritter an, könnte der Umsetzer sich selbst prüfen | Umsetzer fest im Code, Anfrage nur von ihm gültig, sonst Ablehnung |
| HIGH: Prüfung und Schreiben nicht unter einer Sperre | Lesen, Prüfen und Schreiben beider Einträge unter einer Sperre. Dafür appendVerified in zwei Bausteine zerlegt, Verhalten gleich |
| MEDIUM: schon geprüfter Commit galt auch für andere Prüfung oder anderen Vektor | Ablehnung, wenn ID oder Vektor abweichen |
| MEDIUM: unvollständiges Schreiben des Vektors, fremde Zwischendatei gelöscht | vollständig geschrieben, zurückgelesen, Fremdes bleibt |
| Bedingt: übergeordnete Ordner | /var/lib wird mitgeprüft |

## Befund von Codex (m-cbbaaea7) und Änderung
| Befund | Änderung |
|---|---|
| HIGH: War der Commit schon eingetragen, wurde der Umsetzer nicht geprüft | Prüfanfrage und Umsetzer werden auf jedem Weg geprüft, auch gegen alle vorhandenen Einträge dieses Commits |
| Rest: Nachricht zweimal gelesen, Ordner nicht gesichert | einmal gelesen, Ordner werden gesichert |

## Tests (Autor)
135 von 135 in mailbox-worker und status-ledger, 5 neu. Mit vollständigem Nachweis: erst BLOCK, nach recordEvidence PASS. Bei fehlendem Lauf, fehlender Bindung, falscher ID, falschem Commit, anderem Vektor, offenem HIGH oder für andere beschreibbarem Ordner wird nichts geschrieben.
Nicht geprüft: das ganze --apply auf dem Server, echte Trennung der Konten (im Test gehört alles uid 0).

## Bekannt offen
- Wer einen Commit wirklich geschrieben hat, belegt kein System (Commits sind nicht signiert). Die Festlegung im Code ist eine Aussage, die Prüfer und Johannes mit freigeben.
- Bricht der Rechner mitten im Anhängen ab, kann eine halbe Zeile oder die Sperrdatei im Register bleiben. Dann sagt das Gate BLOCK, bis jemand es von Hand klärt (bestehendes Verhalten).
- Hat je ein anderer Absender oder Kanal einen Test für denselben Commit eingetragen, kann dieser Commit nicht mehr bestätigt werden. Dann braucht es einen neuen Commit (gewollt).
- Nach einem Rückbau des Pakets bleiben Vektor und Einträge stehen. Sie sind Belege.

## Dateien
- modules/governance/status-ledger/recordEvidence.mjs (neu), evidenceVerifiers.mjs
- modules/integration/mailbox-worker/install/build_claude_worker_h6v3_bundle.py
- modules/integration/mailbox-worker/installH6v3.test.mjs, statusLedgerBundle.test.mjs
- research/shared-exec/vector-specs.json
- handoffs/2027/01/2027-01-01_CLAUDE_H6_EVIDENCE_ROUTE.md

Kein Manifest im Modul, daher keine Hashliste zu ändern.

## Nächster zulässiger Schritt
Snapshot von 493c72c für Codex vorbereiten (enthält 4aacb69, also den Stand für A, B und a17; nicht enthalten ist der für a14 eingebaute Stand aa4be7a) und dort das ganze Paket prüfen lassen. Dann Freigabe von Johannes für das Statusregister (Passkey), Prüfauftrag mit Vektor-Hash, H6-Paket mit der ID dieser Prüfung bauen.
