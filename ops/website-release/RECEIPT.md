# Website-Release Reflexives Lernen v0.1 — Receipt
Provenance: claude, 2026-12-03, aus `journalctl -u nyxa-admin-apply.service`.
- Bundle `nyxa-website-reflective-v0.1.sh` sha256 e81fe571e5dadbabe2fe011377bcc2bee57f2ebba984eb7225a4a40673fb73e7 (Commit fb05b48)
- Request 9ebd8500-b062-47df-ae22-9319b12eadb9, Grant d17404c6-ec27-4ac7-8a35-bac6e08df76c, Binding 03b4e7ab…
- 2026-12-03T10:08:37Z: APPLIED_VERIFIED, WR_APPLIED, WR_VERIFIED, rolled_back=false
- Backup: /var/backups/nyxa-reflective-20261203T100837Z
- Hinweis: stderr `curl: (23)` im Verify ist SIGPIPE durch `grep -q` (früher Abbruch nach Treffer), kein Fehler.
- Rollback: Bundle mit `--rollback` (neues Human-Gate-Bundle nötig).
