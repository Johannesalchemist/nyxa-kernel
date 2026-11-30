#!/bin/bash
# R11 WP1: root INSPECT-ONLY admin bundle (passkey on this exact SHA). Changes nothing except writing one report file.
# Report: privileges that are root-equivalent (sudoers rules, docker group, units running as root that execute uploaded code).
# No secrets: no file contents outside sudoers; unit ExecStart reduced to the executable path; no Environment=.
set -u
OUT_DIR=/var/lib/nyxa-admin/reports; OUT=$OUT_DIR/r11-privilege-inspect.txt; READER=jo
users="jo deploy sentinelx nyxamcp"
case "${1:-}" in
--apply)
  mkdir -p -m 0750 "$OUT_DIR"; chgrp "$READER" "$OUT_DIR"
  {
    echo "# r11-privilege-inspect $(hostname -s) $(date -u +%FT%TZ)"
    echo "## sudoers syntax"; visudo -c 2>&1
    for f in /etc/sudoers /etc/sudoers.d/*; do [ -f "$f" ] || continue
      echo "## file $f $(stat -c '%U:%G %a' "$f")"; grep -vE '^\s*(#|$)' "$f" | grep -v '^Defaults\s*env_keep'; done
    for u in $users; do id "$u" >/dev/null 2>&1 || { echo "## user $u: absent"; continue; }
      echo "## user $u: $(id "$u")"; echo "### rules"; /usr/bin/sudo -n -l -U "$u" 2>&1 | sed -n '/may run the following/,$p'; done
    for g in docker sudo adm lxd disk; do echo "## group $g: $(getent group $g)"; done
    echo "## docker socket"; stat -c '%n %U:%G %a' /var/run/docker.sock /run/docker.sock 2>&1 | sort -u
    echo "## units (user / groups / executable)"
    systemctl list-units --all --type=service --no-legend --plain | awk '{print $1}' | grep -Ei 'desktop|commander|sentinel|nyxa|n8n|rdc|remote' | while read -r s; do
      sh_user=$(systemctl show -p User --value "$s"); grp=$(systemctl show -p SupplementaryGroups --value "$s"); exe=$(systemctl show -p ExecStart --value "$s" | grep -o 'path=[^ ;]*' | head -1)
      echo "$s user=${sh_user:-root} groups=[$grp] $exe active=$(systemctl is-active "$s")"; done
    echo "## processes of interest (user, command name)"
    ps -eo user:20,comm | grep -Ei 'desktop|commander|sentinel|mcp' | sort -u
    echo "## sentinelx upload dirs"; for d in /var/lib/sentinelx/uploads /var/lib/sentinelx/uploads/.sentinelx_uploads; do [ -e "$d" ] && stat -c '%n %U:%G %a' "$d"; done
    echo "## end"
  } > "$OUT.tmp" 2>&1
  chgrp "$READER" "$OUT.tmp"; chmod 0640 "$OUT.tmp"; mv "$OUT.tmp" "$OUT"; sha256sum "$OUT" | cut -c1-16; echo INSPECT_WRITTEN;;
--verify) [ -s "$OUT" ] && grep -q '^## end' "$OUT" && echo INSPECT_VERIFIED || exit 1;;
--rollback) rm -f "$OUT" "$OUT.tmp"; echo INSPECT_REMOVED;;
*) exit 2;;
esac
