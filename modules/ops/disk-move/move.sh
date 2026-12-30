#!/bin/bash
# NYXA-DISK-MOVE step 2 (as jo, no extra rights): copy, compare every byte, then replace the old directory by a link. Run again to continue after an interruption.
set -u; H=${NYXA_TEST_HOME:-/home/jo}; V=${NYXA_TEST_VOLUME:-/mnt/HC_Volume_107813666}; D=$V/nyxa/archive-jo
DIRS="nyxa-film-hilarion-v1 nyxa-film-hilarion-v2 nyxa-dialogues-film-s1-20261113 sophia-reel-merge-20261113 nyxa-cinematic-ab-20261205 nyxa-w0-devtree-backup-20261124 nyxa-regression-runs nyxa-green-runs"
[ -n "${NYXA_TEST_VOLUME:-}" ] || mountpoint -q "$V" || { echo DM_NOT_MOUNTED; exit 4; }
[ -d "$D" ] && [ -w "$D" ] || { echo DM_NO_TARGET; exit 4; }
rc=0
for n in $DIRS; do s=$H/$n; t=$D/$n
  if [ -L "$s" ]; then echo "SCHON_DORT $n"; continue; fi
  [ -d "$s" ] || { echo "FEHLT $n"; rc=1; continue; }
  if find /proc/[0-9]*/fd /proc/[0-9]*/cwd -maxdepth 1 -lname "$s*" 2>/dev/null | grep -q .; then echo "IN_BENUTZUNG $n"; rc=1; continue; fi
  if [ -n "$(find "$s" ! -readable -print -quit 2>/dev/null)" ]; then echo "NICHT_LESBAR $n"; rc=1; continue; fi
  if [ -n "$(find "$s" ! -user "$(id -un)" -print -quit)" ]; then echo "FREMDER_BESITZER $n"; rc=1; continue; fi   # jo cannot keep another owner
  rsync -aHAX --delete "$s/" "$t/" || { echo "KOPIE_FEHLER $n"; rc=1; continue; }
  diff=$(rsync -aHAXnci --delete "$s/" "$t/") || { echo "VERGLEICH_FEHLER $n"; rc=1; continue; }
  [ -z "$diff" ] || { echo "UNGLEICH $n"; rc=1; continue; }
  mv -T "$s" "$s.alt" && ln -s "$t" "$s" || { [ -e "$s" ] || mv -T "$s.alt" "$s"; echo "TAUSCH_FEHLER $n"; rc=1; continue; }
  rm -rf -- "$s.alt"; echo "VERSCHOBEN $n"
done; exit $rc
