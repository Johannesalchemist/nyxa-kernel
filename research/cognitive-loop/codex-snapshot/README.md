# Codex-Repo-Snapshot (schreibgeschützt, an einen Commit gebunden)

- Commit: `e55189eb3d9e4171293ac6f21614ac009d08556c` (Branch `agent/cognitive-integration`; enthält 4ee0710).
- Snapshot: `git archive --format=tar --prefix=repo/ <commit>`, SHA-256 der Tar-Datei
  `51ac64cbcaeeabb63417f22c490ae934ba05c9a9b01c2761638b3aa3a87d84e1`. Enthält 666 Dateien, keine `.env`-, Schlüssel- oder Auth-Dateien.
  Ein Fund des Secret-Scans ist eine synthetische Testzeichenkette in `mailbox-worker/runner.test.mjs` (Test für die Leck-Erkennung).
- Ziel: `/var/lib/nyxa-codex/work/repo` (gehört root, ohne Schreibrechte) plus systemd-Drop-in `60-repo-snapshot.conf`
  mit `BindReadOnlyPaths`.
- Bundle: `codex-repo-snapshot.sh` mit `--apply`, `--verify` und `--rollback`. Ausgeführt wird es von root über den Human-Gate-Passkey.
  `--verify` prüft aus Sicht des Workers (nyxa-codex, auch in der Runner-Sandbox): Dateien lesbar, nicht beschreibbar.
- Rückbau: `--rollback` entfernt das Ziel und das Drop-in und lädt systemd neu.

## Warum ein Owner-Schritt nötig ist
Server B hat keinen Lesezugriff auf `nyxa-kernel`: `git ls-remote` wird abgewiesen. Einen neuen Deploy-Key zu verteilen ist ausgeschlossen.
Deshalb legt der Owner die Tar-Datei ab:

    git archive --format=tar --prefix=repo/ e55189eb3d9e4171293ac6f21614ac009d08556c > nyxa-kernel-e55189eb3d9e4171293ac6f21614ac009d08556c.tar
    sha256sum nyxa-kernel-e55189eb3d9e4171293ac6f21614ac009d08556c.tar   # muss 51ac64cb… ergeben
    scp nyxa-kernel-e55189eb3d9e4171293ac6f21614ac009d08556c.tar jo@<server-b>:/home/jo/codex-snapshot/

Danach reicht Claude das Bundle über die Admin-Inbox ein. Die Freigabe erfolgt per Passkey unter https://auth.future24.eu.

## Ausführung (2026-12-03)
- Staging: 08:56:57 UTC, Request `c86b8232-72b8-480a-9e92-fa300933638b`, Bundle `313ead51…`. Der Hash der Tar-Datei vom Owner
  (51ac64cb…) wurde auf Server B vor dem Staging geprüft.
- Passkey-Grant `903e863b-bc31-49b3-8b18-23d4bc0bc43e` (Ablauf 09:08:05Z). Receipt `nyxa-admin-receipt-v1` vom 09:03:06Z:
  Status APPLIED; `--apply` → RS_APPLIED, `--verify` → RS_VERIFIED, kein Rollback;
  binding_sha256 9467a76f…, grant_sha256 89851f59….
- Wirksam: `/var/lib/nyxa-codex/work/repo` (gehört root, keine Schreibrechte) und das Drop-in `60-repo-snapshot.conf` mit
  `BindReadOnlyPaths=/var/lib/nyxa-codex/work/repo`. `--verify` hat als nyxa-codex und in der Runner-Sandbox geprüft: lesbar, nicht beschreibbar.
- Rückbau: Bundle `313ead51…` mit `--rollback` über ein neues Passkey-Bundle (das ausgeführte Bundle ist verbraucht) oder als root:
  `rm -rf /var/lib/nyxa-codex/work/repo; rm /etc/systemd/system/nyxa-codex-runner.service.d/60-repo-snapshot.conf; systemctl daemon-reload`.
- Gesamtreview beauftragt: m-949ec86f… (cip-review-full-1).
