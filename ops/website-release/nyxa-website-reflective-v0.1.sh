#!/bin/bash
# Website release "Reflective learning" v0.1 (papers I, II, IV, V + section + cover) on nyxa.future24.eu.
# Wraps the owner-provided installer (python) for the admin executor contract --apply/--verify/--rollback.
# Approved by Johannes Süß 2026-12-03. Reversible: installer backs up both index pages; rollback restores them and removes DEST.
set -u
D=/home/jo/nyxa-research-release-20261203
IS=770ea7e46e730f6e55088417d56d698dd025e287757d9969c98accf047ca1d9c
AS=4fd1c188280b8365af704cd646178506570126f25ae2fef3720eb90260699234
ST=/var/lib/nyxa-admin/state-nyxa-website-reflective-v0.1
DEST=/var/www/nyxa/research/reflective-learning
U=https://nyxa.future24.eu
prep() { # copy installer+archive into root-owned temp, check hashes, point installer at the root copy (no TOCTOU on /home/jo)
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
  for f in install_live_release.py nyxa_reflective_live_release_v0.1.tar.gz; do
    [ -f "$D/$f" ] && [ ! -L "$D/$f" ] || { echo WR_NO_SOURCE; exit 4; }; cp --no-dereference "$D/$f" "$W/$f" || exit 4; done
  [ "$(sha256sum "$W/install_live_release.py" | cut -d' ' -f1)" = "$IS" ] || { echo WR_INSTALLER_HASH; exit 5; }
  [ "$(sha256sum "$W/nyxa_reflective_live_release_v0.1.tar.gz" | cut -d' ' -f1)" = "$AS" ] || { echo WR_ARCHIVE_HASH; exit 5; }
  sed -i "s#^ARCHIVE=Path('$D/#ARCHIVE=Path('$W/#" "$W/install_live_release.py"
  [ "$(grep -c "^ARCHIVE=Path('$W/nyxa_reflective_live_release_v0.1.tar.gz')" "$W/install_live_release.py")" = 1 ] || { echo WR_PATCH; exit 5; }
}
case "${1:-}" in
--apply)
  [ -e "$ST" ] && { echo WR_ALREADY_APPLIED; exit 3; }
  prep; mkdir -m 700 "$ST" || exit 7
  OUT=$(cd "$W" && python3 -I install_live_release.py 2>&1); RC=$?; printf '%s\n' "$OUT" | tail -n 5
  B=$(printf '%s\n' "$OUT" | sed -n 's#^\(APPLIED_VERIFIED\|ROLLED_BACK\|ROLLBACK_FAILED\) backup=\(/var/backups/nyxa-reflective-[0-9TZ]*\).*#\2#p' | head -n1)
  [ -n "$B" ] && echo "$B" > "$ST/backup"
  [ $RC = 0 ] && printf '%s\n' "$OUT" | grep -q '^APPLIED_VERIFIED backup=' || { echo WR_APPLY_FAILED; exit 8; }
  printf '%s\n' "installer_sha256=$IS" "archive_sha256=$AS" "applied_at=$(date -u +%FT%TZ)" > "$ST/MANIFEST"; echo WR_APPLIED;;
--verify)
  [ -f "$ST/backup" ] && [ -d "$DEST" ] || exit 1
  [ "$(find "$DEST" -name '*.pdf' | wc -l)" = 8 ] && [ "$(find "$DEST" -name '*.html' | wc -l)" = 10 ] || { echo WR_FILES; exit 1; }
  ! grep -rq '__NYXA_PUBLICATION_DATE_' "$DEST" || { echo WR_DATE; exit 1; }
  c() { curl -fsS --max-time 12 -H 'Cache-Control: no-cache' "$U$1" | grep -qaF -- "$2" || { echo "WR_LIVE $1"; exit 1; }; }
  c /research/ '<!-- NYXA reflective learning series v0.1 -->'; c /de/research.html '<!-- NYXA Reflexives Lernen v0.1 -->'
  c /research/reflective-learning/ 'Reflective Learning'; c /research/reflective-learning/de/ 'Reflexives Lernen'
  for s in psychology cognitive-ai causal-modeling reflective-companion; do c "/research/reflective-learning/$s.html" 'Living Whitepaper'; c "/research/reflective-learning/pdf/$s-en-v0.1.pdf" '%PDF'; done
  echo WR_VERIFIED;;
--rollback)
  [ -f "$ST/backup" ] || { echo WR_NO_BACKUP_RECORD; exit 1; }
  prep; (cd "$W" && python3 -I install_live_release.py --rollback "$(cat "$ST/backup")") || exit 1
  mv "$ST" "$ST.rolled-back-$(date -u +%s)" && echo WR_ROLLED_BACK;;
*) exit 2;;
esac
