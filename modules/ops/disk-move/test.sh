#!/bin/bash
# Runs both scripts against a throw-away tree. Needs rsync.
set -eu; cd "$(dirname "$0")"; W=$(mktemp -d); trap 'chmod -R u+rwX $W; rm -rf $W' EXIT; export NYXA_TEST_VOLUME=$W/vol NYXA_TEST_HOME=$W/home NYXA_TEST_OWNER=$(id -un); ok() { echo "ok $1"; }
mkdir -p $W/vol/nyxa $W/home; ! bash move.sh >/dev/null; ok "no target, nothing happens"
bash archive-dir-bundle.sh --apply | grep -qx DM_APPLIED; bash archive-dir-bundle.sh --verify | grep -qx DM_VERIFIED; ! bash archive-dir-bundle.sh --apply >/dev/null; ok "apply once, verify"
for n in $(sed -n 's/^DIRS="\(.*\)"/\1/p' move.sh); do mkdir -p "$W/home/$n/a b"; head -c 9999 /dev/urandom > "$W/home/$n/a b/x.mp4"; ln "$W/home/$n/a b/x.mp4" "$W/home/$n/hard"; ln -s "a b/x.mp4" "$W/home/$n/soft"; done
B=$(cd $W/home; find . -type f | sort | xargs -d '\n' sha256sum | sha256sum)
exec 9< "$W/home/nyxa-green-runs/hard"; bash move.sh > $W/o && exit 1; grep -q "IN_BENUTZUNG nyxa-green-runs" $W/o; [ ! -L $W/home/nyxa-green-runs ]; exec 9<&-; ok "a directory in use stays"
bash move.sh > $W/o; [ $(grep -c SCHON_DORT $W/o) = 7 ]; [ $(grep -c VERSCHOBEN $W/o) = 1 ]; ok "second run continues"
[ "$B" = "$(cd $W/home; find -L . -type f ! -name soft | sort | xargs -d '\n' sha256sum | sha256sum)" ]; [ -z "$(find $W/home -name '*.alt')" ]; ok "every file identical through the old paths"
! bash archive-dir-bundle.sh --rollback >/dev/null; [ -f "$W/vol/nyxa/archive-jo/nyxa-green-runs/hard" ]; ok "rollback never deletes files"
