#!/bin/bash
# Move the already running Android adapter (plain process, user deploy, port 7101) under systemd (admin bundle contract: --apply/--verify/--rollback).
# Pinned artefact: android_adapter.py sha256 below must match the deployed file (no code change). Unit content is embedded and identical to the repo unit.
# Refuses while a build is running (capacity). Single instance is enforced by the port bind (a second start fails with EADDRINUSE) plus a pre-start port check.
set -u
A=/home/deploy/android-build-toolchain/android_adapter.py; ASHA=81fbd548453ee9262222a86c11506147bb4da6a8e91537f9d2905eca331076e5
U=/etc/systemd/system/nyxa-android-adapter.service; MARK=/var/lib/nyxa-admin/android-adapter-unit-applied; BK=/var/lib/nyxa-admin/backup-android-adapter-unit
IP=100.82.152.107; PORT=7101
export PATH=/usr/bin:/bin
listener() { ss -ltnH "sport = :$PORT" 2>/dev/null | head -1; }
oldpid() { ss -ltnpH "sport = :$PORT" 2>/dev/null | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2; }
unit() { cat <<'UNIT'
[Unit]
Description=NYXA App Factory Android adapter (packaging only, readiness at /ready/native)
After=network-online.target docker.service tailscaled.service
Wants=network-online.target
Requires=docker.service
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=deploy
Group=deploy
SupplementaryGroups=docker
WorkingDirectory=/home/deploy/android-build-toolchain
Environment=AA_ROOT=/home/deploy/android-build-toolchain
Environment=AA_HOST=100.82.152.107
Environment=AA_PORT=7101
Environment=AA_SDK=/home/deploy/android-build-toolchain/sdk-v2
ExecStartPre=/bin/sh -c '! ss -ltnH "sport = :7101" | grep -q .'
ExecStart=/usr/bin/python3 -I /home/deploy/android-build-toolchain/android_adapter.py
Restart=on-failure
RestartSec=10
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
MemoryMax=1G

[Install]
WantedBy=multi-user.target
UNIT
}
case "${1:-}" in
--apply)
  [ -e "$MARK" ] && { echo AU_ALREADY_APPLIED; exit 3; }
  [ -e "$U" ] && { echo AU_UNIT_EXISTS; exit 3; }
  [ "$(sha256sum "$A" | cut -d' ' -f1)" = "$ASHA" ] || { echo AU_ADAPTER_HASH; exit 4; }
  P=$(oldpid); [ -n "$P" ] || { echo AU_NO_RUNNING_ADAPTER; exit 4; }
  [ "$(stat -c %U /proc/$P)" = deploy ] && grep -q android_adapter.py /proc/$P/cmdline || { echo AU_PORT_NOT_ADAPTER; exit 4; }
  ST=$(curl -s -m 8 "http://$IP:$PORT/ready/native" | grep -o '"capacity": {"ok": [a-z]*') ; case "$ST" in *true) ;; *) echo AU_BUSY_OR_UNREADY; exit 4;; esac
  mkdir -m 700 "$BK" || exit 7; unit > "$U"; chmod 644 "$U"; systemctl daemon-reload || { rm -f "$U"; exit 5; }
  kill "$P"; for i in 1 2 3 4 5 6 7 8 9 10; do [ -z "$(listener)" ] && break; sleep 1; done
  [ -z "$(listener)" ] || { echo AU_OLD_NOT_STOPPED; rm -f "$U"; systemctl daemon-reload; exit 6; }
  systemctl enable --now nyxa-android-adapter.service || { echo AU_START_FAILED; exit 6; }
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -sf -m 3 "http://$IP:$PORT/health" >/dev/null && break; sleep 1; done
  printf '%s\n' "applied_at=$(date -u +%FT%TZ)" "replaced_pid=$P" > "$MARK"; chmod 444 "$MARK"; echo AU_APPLIED;;
--verify)
  [ -f "$MARK" ] && systemctl is-active --quiet nyxa-android-adapter.service || { echo AU_NOT_ACTIVE; exit 1; }
  M=$(systemctl show -p MainPID --value nyxa-android-adapter.service); [ "$M" -gt 0 ] && [ "$(oldpid)" = "$M" ] || { echo AU_PID_MISMATCH; exit 1; }
  [ "$(stat -c %U /proc/$M)" = deploy ] || { echo AU_WRONG_USER; exit 1; }
  [ "$(ss -ltnH "sport = :$PORT" | wc -l)" = 1 ] && [ "$(pgrep -fc 'android_adapter.py')" = 1 ] || { echo AU_DUPLICATE; exit 1; }
  curl -sf -m 5 "http://$IP:$PORT/health" >/dev/null || { echo AU_NO_HEALTH; exit 1; }
  curl -sf -m 10 "http://$IP:$PORT/ready/native" >/dev/null || { echo AU_NATIVE_NOT_READY; exit 1; }
  systemctl restart nyxa-android-adapter.service; sleep 3; curl -sf -m 8 "http://$IP:$PORT/ready/native" >/dev/null || { echo AU_RESTART_FAILED; exit 1; }
  M=$(systemctl show -p MainPID --value nyxa-android-adapter.service); kill -9 "$M"
  for i in $(seq 1 25); do sleep 1; curl -sf -m 3 "http://$IP:$PORT/ready/native" >/dev/null && break; done
  curl -sf -m 5 "http://$IP:$PORT/ready/native" >/dev/null || { echo AU_NO_RECOVERY; exit 1; }
  [ "$(systemctl show -p MainPID --value nyxa-android-adapter.service)" != "$M" ] || { echo AU_SAME_PID; exit 1; }
  echo AU_VERIFIED;;
--rollback)
  systemctl disable --now nyxa-android-adapter.service 2>/dev/null; rm -f "$U"; systemctl daemon-reload
  for i in 1 2 3 4 5 6 7 8 9 10; do [ -z "$(listener)" ] && break; sleep 1; done
  [ -z "$(listener)" ] || exit 1
  # restore the previous plain process (same user, same working directory, same environment as the unit)
  runuser -u deploy -- env -i PATH=/usr/bin:/bin HOME=/home/deploy AA_SDK=/home/deploy/android-build-toolchain/sdk-v2 AA_HOST=$IP AA_PORT=$PORT \
    setsid -f sh -c 'cd /home/deploy/android-build-toolchain && exec /usr/bin/python3 android_adapter.py >/dev/null 2>&1 </dev/null'
  for i in 1 2 3 4 5; do sleep 1; curl -sf -m 3 "http://$IP:$PORT/health" >/dev/null && break; done
  rm -f "$MARK"; rmdir "$BK" 2>/dev/null; echo AU_ROLLED_BACK;;
*) exit 2;;
esac
