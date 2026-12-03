# Review-Infrastruktur Server B (Bundle nyxa-review-infra-7147876.sh)
Provenance: claude, 2026-12-03, Auftrag Johannes Süß (Infrastrukturpaket Zugriff + Tests).
- Snapshot für Codex: `/var/lib/nyxa-codex/work/repo` → Commit 7147876 (Tar 56226f93…), read-only.
- Export für jo: `/srv/nyxa-review/snapshot` (root, read-only, 755) mit `MANIFEST` (Commit, Archiv-Hash, 4 Loop-Hashes). Kein Zugriff auf `/var/lib/nyxa-codex` (bleibt 700 nyxa-codex).
- Testprozess: `nyxa-review-test.service` (oneshot, DynamicUser, PrivateTmp beschreibbar, Quelle read-only, kein Netz, Codex-/Admin-State unzugänglich). Ergebnis `/srv/nyxa-review/test-results/loop-tests.tap` + `RUN`.
- Codex-Runner unverändert (`--sandbox read-only`, Hash vor/nach geprüft).

## Rückbau
`--rollback` über Human Gate: stoppt und entfernt die Unit, `daemon-reload`, löscht `/srv/nyxa-review`, stellt den vorigen Snapshot (a002095) aus `/var/lib/nyxa-admin/backup-review-infra-7147876/repo.old` wieder her.
Manuell gleichwertig (root): `rm /etc/systemd/system/nyxa-review-test.service && systemctl daemon-reload && rm -rf /srv/nyxa-review`.
