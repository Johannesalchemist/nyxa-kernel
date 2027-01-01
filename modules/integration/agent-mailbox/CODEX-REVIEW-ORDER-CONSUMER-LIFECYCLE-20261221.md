# Codex-Prüfauftrag (VORBEREITET, nicht gesendet): Verbraucher-Lifecycle der Deployment-Bundles

Ziel-Commit: `0e5dd2a` (enthält `9348713` und die Erweiterung). Dateien: `modules/integration/agent-mailbox/install/lib_consumer_lifecycle.sh`, `build_mailbox_limit_bundle.py`, `build_mailbox_v2_bundle.py`, `consumer_restart.test.sh`.
Hintergrund: MBL-500-Apply stoppte Desktop Commander und Mailbox Worker, startete sie nicht neu (Termius-Rekonstruktion durch Johannes). Ursache: `restart_all` berechnete `units()` nach dem Stopp neu.

## Zu prüfen (Ari/Johannes + Claude-Selbstcheck)
1. Ursprünglich inaktive Dienste werden nicht aktiviert (Liste führt `unit active|inactive`, nur `active` wird gestoppt/gestartet). Edge: gestoppt-by-Admin nach unterbrochenem Lauf.
2. Abbruch zwischen STOP und RESTART: Liste liegt außerhalb `$BK` (`/var/lib/nyxa-admin/consumers.stoplist`), wird bei erneutem `stop_all` gemergt (nicht überschrieben); EXIT-Trap ruft `restart_all`; verbleibender Wiederherstellungspfad bei Kill -9/Stromausfall: manueller Befehl nötig? (Runbook offen.)
3. Liste steht beim Rollback zur Verfügung (BK wird per `mv` verschoben, Liste nicht); Test vorhanden.
4. Timer-/Oneshot-Dienste: Typ oneshot gilt bei `Result=success` als in Ordnung, Timer müssen `active` sein. Prüfen: Timer-getriebene Worker (`nyxa-mailbox-worker.timer` vs `.service`), Units die per Timer sofort wieder starten, `RemainAfterExit`.
5. "Units aktiv" ≠ Anwendungsfunktion: Ausgabe sagt es ausdrücklich; Frage an Codex: reicht der bestehende Smoke-Test, oder braucht jeder Verbraucher (Desktop Commander, Worker) eine eigene Funktionsprobe nach dem Neustart?
6. Gegenprobe: altes Muster lässt entdeckten Verbraucher unten (im Test belegt).

## Bekannte Grenzen
Echte systemd-Semantik nur durch Fake-systemctl simuliert (kein Entwicklungsnachweis auf Server B). Andere Builder (coop, errors, order-chain, registry, evidence, families) nutzen nur `restart_all` ohne Stopp und sind nicht umgestellt.
Review-Bindung: der installierte Codex-Snapshot (`4b6e20c`) enthält diesen Commit nicht; für eine bindende Prüfung ist ein neuer Snapshot (Admin-Bundle + Passkey, Entscheidung Johannes) nötig, sonst nur Repo-Lesereview.
Sendeform: eine Mailbox-Anfrage an `codex`, neue runId und correlation_id, erst nach Freigabe durch Ari/Johannes.
