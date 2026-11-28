#!/usr/bin/env python3
"""Builds the two activation artefacts of governed Digitalleria publishing from the pinned repo files.
Host/IP identity is NOT in the repo: it is passed at build time (protected build on Server B) via --a-host/--a-ip/--b-ip.
  1) install-server-a.sh   (user deploy, no root): publisher files, env, gate public key, ssh forced-command entry
  2) bundle-server-b.sh    (admin bundle, root, passkey-approved): executor bridge, worker, gate op, runtime capability, units
usage: build_bundles.py --a-host H --a-ip IP --b-ip IP --gate-in SHA --gate-out SHA --registry-in SHA --worker-in SHA --out DIR"""
import argparse, base64, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent; LC = HERE.parent.parent / "authority" / "human-authority-lifecycle"
sha = lambda b: hashlib.sha256(b).hexdigest()

def embed(src: Path, dst: str, mode: str, owner: str):
    b = src.read_bytes()
    return (f"  printf %s '{base64.b64encode(b).decode()}' | base64 -d > \"$W/f\" && [ \"$(sha256sum \"$W/f\" | cut -d' ' -f1)\" = \"{sha(b)}\" ] || {{ echo 'EMBED_HASH_FAIL {src.name}'; exit 10; }}\n"
            f"  install -o {owner.split(':')[0]} -g {owner.split(':')[1]} -m {mode} \"$W/f\" \"{dst}\"\n")

def server_a(a):
    D = "/home/deploy/digitalleria-publisher"; s = f"""#!/bin/bash
# Governed Digitalleria publisher, Server A (run as deploy; no root, no sudo). --apply | --verify | --rollback
set -u; D={D}; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
[ "$(hostname)" = "{a.a_host}" ] && [ "$(id -un)" = "deploy" ] || {{ echo WRONG_HOST_OR_USER; exit 4; }}
case "${{1:-}}" in
--apply)
  [ -e "$D" ] && {{ echo ALREADY_INSTALLED; exit 3; }}; install -d -m 0700 "$D" "$D/state"
"""
    for f in ("publisher.py", "article_package.py", "grant_verify.py", "theme_patch.py"): s += embed(HERE / f, f"$D/{f}", "0600", "deploy:deploy")
    s += embed(Path(a.gate_pub), "$D/state/human-gate-public.pem", "0600", "deploy:deploy")
    s += f"""  printf 'DGL_PUBLISH_HOST={a.a_host}\\nDGL_PUBLISH_UID=1000\\nDGL_STATE={D}/state\\nDGL_GATE_PUBLIC_KEY={D}/state/human-gate-public.pem\\n' > "$D/env"; chmod 0600 "$D/env"
  cp -a ~/.ssh/authorized_keys "$D/state/authorized_keys.before"
  printf '%s\\n' 'restrict,from="{a.b_ip}",command="/usr/bin/env {' '.join(f'DGL_PUBLISH_HOST={a.a_host} DGL_PUBLISH_UID=1000 DGL_STATE={D}/state DGL_GATE_PUBLIC_KEY={D}/state/human-gate-public.pem'.split())} /usr/bin/python3 -I {D}/publisher.py receive" {Path(a.b_pubkey).read_text().strip()}' >> ~/.ssh/authorized_keys
  echo DGL_A_APPLIED;;
--verify)
  python3 -I -c 'import sys; sys.path.insert(0, "{D}"); import publisher, article_package, grant_verify' || exit 1
  grep -c 'publisher.py receive' ~/.ssh/authorized_keys | grep -qx 1 || exit 1; echo DGL_A_VERIFIED;;
--rollback)
  [ -f "$D/state/authorized_keys.before" ] && cp -a "$D/state/authorized_keys.before" ~/.ssh/authorized_keys; mv "$D" "$D.rolled-back-$(date -u +%s)"; echo DGL_A_ROLLED_BACK;;
*) exit 2;;
esac
"""
    return s

def server_b(a):
    RT = "/opt/nyxa-governed-memory-mcp-runtime"; HUMAN = "/var/lib/sentinelx/uploads/nyxa-passkey-v1"; DATA = f"{HUMAN}/data"; GR = f"{DATA}/authority-grants"
    O = "/opt/nyxa-publishing"; V = "/var/lib/nyxa-publishing"; E = "/etc/nyxa-publishing"; U = "/etc/systemd/system"; BK = "/var/lib/nyxa-admin/backup-publishing"
    s = f"""#!/bin/bash
# Governed Digitalleria publishing, Server B activation (admin bundle; passkey on this exact SHA). Reversible.
set -u; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; BK={BK}
GATE={HUMAN}/server.mjs; REG={RT}/dist/toolbox/registry.js; WK=/opt/nyxa-authority-v1/publish_worker.py
case "${{1:-}}" in
--apply)
  [ -e "$BK" ] && {{ echo PUB_ALREADY_APPLIED; exit 3; }}
  [ "$(sha256sum $GATE | cut -d' ' -f1)" = "{a.gate_in}" ] && [ "$(sha256sum $REG | cut -d' ' -f1)" = "{a.registry_in}" ] && [ "$(sha256sum $WK | cut -d' ' -f1)" = "{a.worker_in}" ] || {{ echo PUB_INPUT_DRIFT; exit 4; }}
  mkdir -m 700 "$BK" && cp -a $GATE $REG $WK "$BK/"
  install -d -o root -g root -m 0755 {O} {E} {V} {V}/packages; install -d -o root -g root -m 0700 {V}/ledger; install -d -o root -g nyxa-admin -m 2750 {V}/receipts
  install -d -o nyxamcp -g nyxamcp -m 0700 {V}/outbox
"""
    for f in ("article_package.py", "grant_verify.py", "executor_bridge.py", "gate_patch_publish.py"): s += embed(HERE / f, f"{O}/{f}", "0644", "root:root")
    s += embed(LC / "publish_worker.py", "$W/publish_worker.py", "0644", "root:root")
    s += embed(HERE / "nyxa" / "digitalleriaPublishingV1.js", f"{RT}/dist/toolbox/digitalleriaPublishingV1.js", "0644", "root:nyxamcp")
    s += f"""  install -o root -g root -m 0644 "$W/publish_worker.py" $WK
  [ "$(python3 -I {O}/gate_patch_publish.py $GATE $W/g.mjs {a.gate_in})" = "{a.gate_out}" ] || {{ echo PUB_GATE_PATCH_FAIL; exit 5; }}
  install -o sentinelx -g sentinelx -m 0644 $W/g.mjs $GATE
  D={DATA}/nyxa-digitalleria-publish-v1; install -d -o sentinelx -g sentinelx -m 0755 $D $D/pending $D/reserved $D/consumed
  python3 -I - "$REG" <<'PY' || {{ echo PUB_REGISTRY_PATCH_FAIL; exit 6; }}
import sys; p = sys.argv[1]; t = open(p).read(); a = "export const toolbox = new ToolboxRegistry();\\n"
assert t.count(a) == 1 and "registerDigitalleriaPublishing" not in t
t = 'import {{ registerDigitalleriaPublishing }} from "./digitalleriaPublishingV1.js";\\n' + t.replace(a, a + "registerDigitalleriaPublishing(toolbox);\\n"); open(p, "w").write(t)
PY
  printf '{{"outbox":"{V}/outbox","store":"{V}/packages","publish_inbox":"/var/lib/nyxa-authority-lifecycle/inbox","grants_issued":"{GR}/issued","subjects":"{GR}/frame-transactions","ledger":"{V}/ledger","receipts":"{V}/receipts","ssh_key":"{E}/id_ed25519","known_hosts":"{E}/known_hosts","ssh_target":"deploy@{a.a_ip}"}}\\n' > {E}/config.json
  printf 'DGL_PUBLISH_HOST={a.a_host}\\n' > {E}/env
  [ -f {E}/id_ed25519 ] || ssh-keygen -q -t ed25519 -N '' -C nyxa-publish-executor -f {E}/id_ed25519
  ssh-keyscan -t ed25519 {a.a_ip} 2>/dev/null > {E}/known_hosts; [ -s {E}/known_hosts ] || {{ echo PUB_KNOWN_HOSTS_FAIL; exit 7; }}
  printf '[Service]\\nReadWritePaths={V}/outbox\\n' > {U}/nyxa-claude-mcp-bridge-bound.service.d/75-publishing-outbox.conf
  printf '[Unit]\\nDescription=NYXA publishing staging trigger\\n[Path]\\nPathExistsGlob={V}/outbox/*/READY\\n[Install]\\nWantedBy=multi-user.target\\n' > {U}/nyxa-publish-stage.path
  printf '[Unit]\\nDescription=NYXA publishing staging (validate + content-address; never publishes)\\n[Service]\\nType=oneshot\\nEnvironmentFile={E}/env\\nExecStart=/usr/bin/python3 -I {O}/executor_bridge.py stage {E}/config.json\\nNoNewPrivileges=yes\\nProtectSystem=strict\\nProtectHome=yes\\nPrivateTmp=yes\\nPrivateNetwork=yes\\nReadWritePaths={V}/outbox {V}/packages /var/lib/nyxa-authority-lifecycle/inbox\\n' > {U}/nyxa-publish-stage.service
  printf '[Unit]\\nDescription=NYXA publishing ship trigger (Human Gate grant issued)\\n[Path]\\nPathChanged={GR}/issued\\n[Install]\\nWantedBy=multi-user.target\\n' > {U}/nyxa-publish-ship.path
  printf '[Unit]\\nDescription=NYXA publishing executor (ships passkey-approved packages once)\\n[Service]\\nType=oneshot\\nEnvironmentFile={E}/env\\nExecStart=/usr/bin/python3 -I {O}/executor_bridge.py ship {E}/config.json\\nTimeoutStartSec=300\\nNoNewPrivileges=yes\\nProtectSystem=strict\\nProtectHome=yes\\nPrivateTmp=yes\\nReadWritePaths={V}/ledger {V}/receipts\\n' > {U}/nyxa-publish-ship.service
  systemctl daemon-reload && docker restart nyxa-passkey-v1 >/dev/null && systemctl restart nyxa-claude-mcp-bridge-bound.service && systemctl enable --now nyxa-publish-stage.path nyxa-publish-ship.path; sleep 4
  echo "PUB_APPLIED executor_pubkey=$(cut -d' ' -f1,2 {E}/id_ed25519.pub)";;
--verify)
  for u in nyxa-publish-stage.path nyxa-publish-ship.path nyxa-claude-mcp-bridge-bound.service; do systemctl is-active --quiet $u || exit 1; done
  [ "$(sha256sum $GATE | cut -d' ' -f1)" = "{a.gate_out}" ] || exit 1; grep -q registerDigitalleriaPublishing $REG || exit 1
  curl -fsS -m 10 https://auth.future24.eu/health | grep -q '"mandateIssuance":true' || exit 1
  # the transport is verified in the post-activation acceptance (needs the Server A entry with this executor key first)
  echo PUB_VERIFIED;;
--rollback)
  systemctl disable --now nyxa-publish-stage.path nyxa-publish-ship.path 2>/dev/null; rm -f {U}/nyxa-publish-*.path {U}/nyxa-publish-*.service {U}/nyxa-claude-mcp-bridge-bound.service.d/75-publishing-outbox.conf
  [ -f "$BK/server.mjs" ] && install -o sentinelx -g sentinelx -m 0644 "$BK/server.mjs" $GATE; [ -f "$BK/registry.js" ] && install -o root -g nyxamcp -m 0644 "$BK/registry.js" $REG
  [ -f "$BK/publish_worker.py" ] && install -o root -g root -m 0644 "$BK/publish_worker.py" $WK; rm -f {RT}/dist/toolbox/digitalleriaPublishingV1.js
  systemctl daemon-reload; docker restart nyxa-passkey-v1 >/dev/null; systemctl restart nyxa-claude-mcp-bridge-bound.service; mv "$BK" "$BK.rolled-back-$(date -u +%s)"; echo PUB_ROLLED_BACK;;
*) exit 2;;
esac
"""
    return s

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("a-host", "a-ip", "b-ip", "gate-in", "gate-out", "registry-in", "worker-in", "gate-pub", "b-pubkey", "out"): p.add_argument("--" + k, required=k not in ("b-pubkey",))
    a = p.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "bundle-server-b.sh").write_text(server_b(a)); print("B", sha((out / "bundle-server-b.sh").read_bytes()))
    if a.b_pubkey: (out / "install-server-a.sh").write_text(server_a(a)); print("A", sha((out / "install-server-a.sh").read_bytes()))
