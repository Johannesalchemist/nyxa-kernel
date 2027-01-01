#!/bin/bash
set -u; H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; n=0; bad=0
ok() { n=$((n+1)); if eval "$2"; then echo "ok $n $1"; else echo "NOT ok $n $1"; bad=1; fi; }
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
git init -q -b main "$T/o"; mkdir "$T/o/governance"; F=$T/o/governance/TEAMREGELN.md
v() { { echo "# Teamregeln $1"; head -c 1500 /dev/zero | tr '\0' x; echo; } > "$F"; git -C "$T/o" add -A; git -C "$T/o" commit -qm "$1"; }
run() { bash "$H/sync-rules.sh" "$T/c" "$T/t.md" "$T/s" >/dev/null 2>&1; }
v eins; git clone -q "$T/o" "$T/c"; cp "$F" "$T/t.md"; chmod 640 "$T/t.md"
run; ok "gleich: nichts zu tun" "[ $? = 0 ] && [ ! -e $T/s/sync.log ]"
v zwei; run; ok "Änderung kommt an" "[ $? = 0 ] && cmp -s $F $T/t.md"
ok "Rechte bleiben, alte Fassung gesichert" "[ \$(stat -c %a $T/t.md) = 640 ] && ls $T/s/before-*.md >/dev/null"
echo hand >> "$T/t.md"; cp "$T/t.md" "$T/h"; v drei; run; ok "Handänderung wird nicht überschrieben" "[ $? = 3 ] && cmp -s $T/h $T/t.md"
cp "$F" "$T/t.md"; run; ok "nach Angleichung wieder normal" "[ $? = 0 ]"
: > "$F"; git -C "$T/o" commit -qam leer; cp "$T/t.md" "$T/h"; run; ok "leeres Original ändert nichts" "[ $? = 2 ] && cmp -s $T/h $T/t.md"
git -C "$T/o" rm -q governance/TEAMREGELN.md; git -C "$T/o" commit -qm weg; run; ok "fehlendes Original ändert nichts" "[ $? = 2 ] && cmp -s $T/h $T/t.md"
mv "$T/o" "$T/x"; run; ok "Repo nicht erreichbar ändert nichts" "[ $? = 2 ] && cmp -s $T/h $T/t.md"
exit $bad
