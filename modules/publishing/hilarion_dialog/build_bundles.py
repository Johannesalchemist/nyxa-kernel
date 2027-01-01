#!/usr/bin/env python3
"""Builds the HILARION-PUBLIC-3D-01 artefacts. Host identity is passed at build time (protected build on Server B).

  activate  --a-ip IP --a-hostkey "ssh-ed25519 AAAA..." --out DIR
      -> DIR/hilarion-dialog-activate.sh  (admin bundle, root on Server B, passkey): creates the executor key
         /etc/nyxa-hilarion-dialog/id_ed25519 (root 0600), pins Server A's host key, exposes only the PUBLIC key.
  install-a --b-ip IP --a-host NAME --pubkey FILE --out DIR
      -> DIR/install-server-a.sh  (run as deploy on Server A, no root): publisher + one forced-command authorized_keys line.
  release   --src DIR --a-ip IP --releases DIR --out DIR [--note TEXT]
      -> deterministic tar in --releases (content-addressed) + DIR/hilarion-dialog-release-<sha12>.sh (admin bundle, passkey):
         ships exactly that tar (hash-pinned) to the forced command, verifies the public URL, rolls back on failure.
  rollback  --backup ID --a-ip IP --out DIR
      -> admin bundle that restores one backup on Server A.
"""
import argparse, hashlib, json, re, shlex, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); import dialog_publisher as DP
E = "/etc/nyxa-hilarion-dialog"; V = "/var/lib/nyxa-hilarion-dialog"
SITE = "https://news.digitalleria.com/hilarious-in-hilarion/dialog"
sha = lambda b: hashlib.sha256(b).hexdigest()
# Host key is pinned under the Tailscale name (known_hosts written at activation); we connect to Server A's public OpenSSH
# because Tailscale SSH intercepts port 22 on the tailnet address (and would bypass authorized_keys). HostKeyAlias keeps the pin.
SSH = (f'timeout 600 ssh -i {E}/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes '
       f'-o UserKnownHostsFile={E}/known_hosts -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4')
def ssh_to(a): return f"{SSH} -o HostKeyAlias={a.a_ip} deploy@{a.a_connect or a.a_ip}"


def activate(a):
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]{60,80}", a.a_hostkey.strip()): sys.exit("bad host key")
    return f"""#!/bin/bash
# HILARION-PUBLIC-3D-01 activation (Server B, root, passkey on this exact SHA). Creates ONLY an executor ssh key for the
# Server A forced command (hilarion dialog publisher). No other access is created. Reversible (--rollback).
set -u
case "${{1:-}}" in
--apply)
  [ -e {E} ] && {{ echo HD_ALREADY_ACTIVE; exit 3; }}
  install -d -o root -g root -m 0700 {E}; install -d -o root -g root -m 0755 {V} {V}/receipts {V}/releases
  ssh-keygen -q -t ed25519 -N '' -C nyxa-hilarion-dialog-executor -f {E}/id_ed25519 || exit 5
  printf '%s %s\\n' '{a.a_ip}' '{a.a_hostkey.strip()}' > {E}/known_hosts; chmod 0600 {E}/known_hosts
  install -o root -g root -m 0644 {E}/id_ed25519.pub {V}/executor.pub
  echo HD_ACTIVATED;;
--verify)
  [ -f {E}/id_ed25519 ] && [ "$(stat -c %a {E}/id_ed25519)" = 600 ] && [ -s {V}/executor.pub ] && echo HD_VERIFIED || exit 1;;
--rollback)
  rm -rf {E} {V}/executor.pub; echo HD_ROLLED_BACK;;
*) exit 2;;
esac
"""


def install_a(a):
    pub = Path(a.pubkey).read_text().strip()
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]{60,80}( [\w.@-]+)?", pub): sys.exit("bad pubkey")
    code = (HERE / "dialog_publisher.py").read_bytes(); D = "/home/deploy/hilarion-dialog-publisher"
    import base64
    cmd = f"/usr/bin/env HDP_HOST={a.a_host} HDP_UID=1000 HDP_STATE={D}/state /usr/bin/python3 -I {D}/dialog_publisher.py receive"
    line = f'restrict,from="{a.b_ip}",command="{cmd}" {pub}'
    return f"""#!/bin/bash
# HILARION-PUBLIC-3D-01 Server A install (run as deploy; no root, no sudo). --apply | --verify | --rollback
set -u; D={D}
[ "$(hostname)" = "{a.a_host}" ] && [ "$(id -un)" = deploy ] || {{ echo WRONG_HOST_OR_USER; exit 4; }}
case "${{1:-}}" in
--apply)
  [ -e "$D" ] && {{ echo ALREADY_INSTALLED; exit 3; }}; install -d -m 0700 "$D" "$D/state"
  printf %s '{base64.b64encode(code).decode()}' | base64 -d > "$D/dialog_publisher.py"
  [ "$(sha256sum "$D/dialog_publisher.py" | cut -d' ' -f1)" = "{sha(code)}" ] || {{ echo EMBED_HASH_FAIL; exit 10; }}; chmod 0600 "$D/dialog_publisher.py"
  cp -a ~/.ssh/authorized_keys "$D/state/authorized_keys.before"
  printf '%s\\n' {shlex.quote(line)} >> ~/.ssh/authorized_keys
  echo HD_A_APPLIED;;
--verify)
  python3 -I -c 'import sys; sys.path.insert(0, "{D}"); import dialog_publisher' || exit 1
  grep -c 'dialog_publisher.py receive' ~/.ssh/authorized_keys | grep -qx 1 || exit 1; echo HD_A_VERIFIED;;
--rollback)
  [ -f "$D/state/authorized_keys.before" ] && cp -a "$D/state/authorized_keys.before" ~/.ssh/authorized_keys; mv "$D" "$D.rolled-back-$(date -u +%s)"; echo HD_A_ROLLED_BACK;;
*) exit 2;;
esac
"""


def release(a):
    raw, man = DP.build_release(a.src); rel = sha(raw)
    rd = Path(a.releases); rd.mkdir(parents=True, exist_ok=True); (rd / f"{rel}.tar").write_bytes(raw)
    files = json.dumps(man, sort_keys=True, separators=(",", ":"))
    reise = man.get("reise.html")
    note = re.sub(r"[^\w .,:()/+-]", "", a.note or "")[:120]
    s = f"""#!/bin/bash
# HILARION-PUBLIC-3D-01 release {rel[:12]} ({len(man)} files) -> {SITE}/
# {note}
# Ships exactly the tar with SHA-256 {rel} to the Server A forced command (scope: hilarious-in-hilarion/dialog only).
set -u; REL={rel}; SRC={shlex.quote(str(rd))}/$REL.tar; R={V}/receipts; ME=$(sha256sum "$0" | cut -d' ' -f1)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case "${{1:-}}" in
--apply)
  cp --no-dereference "$SRC" "$W/r.tar" && [ "$(sha256sum "$W/r.tar" | cut -d' ' -f1)" = "$REL" ] || {{ echo HD_RELEASE_HASH_FAIL; exit 4; }}
  printf '%s\\n' '{{"schema":"{DP.SCHEMA}","op":"publish","release":"'$REL'","files":{files},"bundle_sha256":"'$ME'"}}' > "$W/req"
  cat "$W/r.tar" >> "$W/req"
  {ssh_to(a)} < "$W/req" > "$R/$ME.apply.json" 2>"$W/err"; rc=$?
  cat "$R/$ME.apply.json"; [ $rc -eq 0 ] || {{ head -c 400 "$W/err"; exit 6; }}
  grep -q '"status": "PUBLISHED"' "$R/$ME.apply.json" || exit 7; echo HD_PUBLISHED;;
--verify)
  sleep 3
  c=$(curl -s -o /dev/null -w '%{{http_code}}' "{SITE}/" ); [ "$c" = 200 ] || [ "$c" = 301 ] || [ "$c" = 302 ] || {{ echo HD_VERIFY_CATEGORY_$c; exit 1; }}
"""
    if reise:
        s += f"""  [ "$(curl -s "{SITE}/reise.html?v=$ME" | sha256sum | cut -d' ' -f1)" = "{reise}" ] || {{ echo HD_VERIFY_REISE_MISMATCH; exit 1; }}
"""
    s += f"""  echo HD_VERIFIED;;
--rollback)
  B=$(python3 -I -c 'import json,sys; p=json.load(open(sys.argv[1])).get("previous") or {{}}; print(p.get("backup",""))' "$R/$ME.apply.json" 2>/dev/null)
  [ -n "$B" ] || {{ echo HD_NO_BACKUP_TO_RESTORE; exit 0; }}
  printf '%s\\n' '{{"schema":"{DP.SCHEMA}","op":"rollback","backup":"'$B'","bundle_sha256":"'$ME'"}}' | {ssh_to(a)} > "$R/$ME.rollback.json"; cat "$R/$ME.rollback.json"; echo HD_ROLLED_BACK;;
*) exit 2;;
esac
"""
    return s, rel, man


def rollback_bundle(a):
    if not re.fullmatch(r"\d{8}T\d{6}-[0-9a-f]{6}", a.backup): sys.exit("bad backup id")
    return f"""#!/bin/bash
# HILARION-PUBLIC-3D-01 rollback: restore backup {a.backup} of {SITE}/
set -u; R={V}/receipts; ME=$(sha256sum "$0" | cut -d' ' -f1)
case "${{1:-}}" in
--apply) printf '%s\\n' '{{"schema":"{DP.SCHEMA}","op":"rollback","backup":"{a.backup}","bundle_sha256":"'$ME'"}}' | {ssh_to(a)} > "$R/$ME.rollback.json" || exit 6
  cat "$R/$ME.rollback.json"; grep -q ROLLED_BACK "$R/$ME.rollback.json" || exit 7;;
--verify) c=$(curl -s -o /dev/null -w '%{{http_code}}' "{SITE}/reise.html"); [ "$c" = 200 ] && echo HD_VERIFIED || exit 1;;
--rollback) echo HD_NOTHING_TO_UNDO;;
*) exit 2;;
esac
"""


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("kind", choices=["activate", "install-a", "release", "rollback"])
    for x in ("--a-ip", "--a-hostkey", "--a-host", "--b-ip", "--pubkey", "--src", "--releases", "--out", "--note", "--backup", "--a-connect"): p.add_argument(x)
    a = p.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.kind == "activate": f = out / "hilarion-dialog-activate.sh"; f.write_text(activate(a))
    elif a.kind == "install-a": f = out / "install-server-a.sh"; f.write_text(install_a(a))
    elif a.kind == "rollback": f = out / f"hilarion-dialog-rollback-{a.backup}.sh"; f.write_text(rollback_bundle(a))
    else:
        s, rel, man = release(a); f = out / f"hilarion-dialog-release-{rel[:12]}.sh"; f.write_text(s)
    print(json.dumps({"file": str(f), "sha256": sha(f.read_bytes()), "bytes": f.stat().st_size}))
