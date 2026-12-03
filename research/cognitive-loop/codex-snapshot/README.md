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
