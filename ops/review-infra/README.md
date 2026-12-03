# Review-Infrastruktur Server B (Bundle nyxa-review-infra-7147876.sh)
Provenance: claude, 2026-12-03, Auftrag Johannes Süß (Infrastrukturpaket Zugriff + Tests).
- Snapshot für Codex: `/var/lib/nyxa-codex/work/repo` → Commit 7147876 (Tar 56226f93…), read-only.
- Export für jo: `/srv/nyxa-review/snapshot` (root, read-only, 755) mit `MANIFEST` (Commit, Archiv-Hash, 4 Loop-Hashes). Kein Zugriff auf `/var/lib/nyxa-codex` (bleibt 700 nyxa-codex).
- Testprozess: `nyxa-review-test.service` (oneshot, DynamicUser, PrivateTmp beschreibbar, Quelle read-only, kein Netz, Codex-/Admin-State unzugänglich). Ergebnis `/srv/nyxa-review/test-results/loop-tests.tap` + `RUN`.
- Codex-Runner unverändert (`--sandbox read-only`, Hash vor/nach geprüft).

## Rückbau
`--rollback` über Human Gate: stoppt und entfernt die Unit, `daemon-reload`, löscht `/srv/nyxa-review`, stellt den vorigen Snapshot (a002095) aus `/var/lib/nyxa-admin/backup-review-infra-7147876/repo.old` wieder her.
Manuell gleichwertig (root): `rm /etc/systemd/system/nyxa-review-test.service && systemctl daemon-reload && rm -rf /srv/nyxa-review`.

## Receipt (2026-12-03, aus journalctl nyxa-admin-apply / /srv/nyxa-review)
- Grant a96d197b-ccfe-4c5e-a361-945ccdad1923, Request 1b1b10b3…, Bundle 3fb6ef71…: RI_APPLIED, RI_VERIFIED, rolled_back=false.
- Testlauf 12:48:22Z in nyxa-review-test.service: 28/28 pass, unit_exit=0, TAP sha256 282e693a…; zuvor blockiert und jetzt grün: Store (ok 1), Migration isoliert (ok 9), Migration Tamper/Rollback (ok 10).
- MANIFEST: Commit 7147876, Archiv 56226f93…, taxonomy 1b3fdecc…, loop 1797ea99…, selfModel 657ff06b…, prediction 2418d67a….
- jo: Export lesbar, nicht beschreibbar; /var/lib/nyxa-codex Permission denied. Runner unverändert (verify-Hashvergleich; sha256 7e70196a…).
