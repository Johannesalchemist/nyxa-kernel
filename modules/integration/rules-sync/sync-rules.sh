#!/bin/bash
# Copies governance/TEAMREGELN.md from origin/main to the exchange folder when it changed. Order: Johannes Süss, 01.01.2027; written by Claude Opus 5.6.
# One direction only. A copy that somebody edited by hand is never overwritten: exit 3 and a line in the log.
# usage: sync-rules.sh <git dir> <target file> <state dir>
set -euo pipefail
repo=$1 target=$2 state=$3 src=governance/TEAMREGELN.md
mkdir -p "$state"; exec 9>"$state/lock"; flock -n 9 || exit 0
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$state/sync.log"; }
trap 'rm -f "$state/new"' EXIT
timeout 60 git -C "$repo" fetch -q origin +main:refs/remotes/origin/main || { say "FEHLER: main nicht abrufbar"; exit 2; }
git -C "$repo" show "origin/main:$src" > "$state/new" 2>/dev/null || { say "FEHLER: $src fehlt in main"; exit 2; }
[ "$(head -c 13 "$state/new")" = "# Teamregeln " ] && [ "$(wc -c < "$state/new")" -ge 1000 ] || { say "FEHLER: Original leer oder unvollständig"; exit 2; }
[ -f "$target" ] && [ ! -L "$target" ] || { say "FEHLER: Ziel fehlt oder ist eine Verknüpfung"; exit 2; }
h() { sha256sum < "$1" | cut -d' ' -f1; }
new=$(h "$state/new") cur=$(h "$target") last=$(cat "$state/last" 2>/dev/null || true)
if [ "$new" = "$cur" ]; then echo "$new" > "$state/last"; exit 0; fi
if [ "$cur" != "$last" ]; then say "ANGEHALTEN: Kopie wurde von Hand geändert ($cur), nicht überschrieben"; exit 3; fi
cp "$target" "$state/before-$(date -u +%Y%m%dT%H%M%SZ).md"
cat "$state/new" > "$target"   # in place: owner and access rights stay
[ "$(h "$target")" = "$new" ] || { say "FEHLER: Rücklesen stimmt nicht"; exit 2; }
echo "$new" > "$state/last"; say "AKTUALISIERT: $new aus main $(git -C "$repo" rev-parse --short origin/main)"
