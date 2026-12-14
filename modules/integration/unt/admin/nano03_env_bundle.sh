#!/bin/bash
# Nano.03 isolated test environment (Admin bundle, nyxa-admin-bundle-v1 contract: --apply, --verify, --rollback).
# Creates ONLY two jo-owned directories: venv (pyarrow 25.0.1 + numpy 2.2.6, hash-pinned wheels, no deps) and data (LR-Sum eng train+validation,
# sha256-pinned; the TEST split is deliberately NOT fetched). System python and system site-packages are not touched. No sudo, no services.
set -u
J=jo; V=/home/jo/unt-nano03-venv; D=/home/jo/unt-nano03-data; MARK=/var/lib/nyxa-admin/nano03-env-applied
PY=/usr/bin/python3; export PATH=/usr/bin:/bin HOME=/home/$J LANG=C.UTF-8
HF=https://huggingface.co/datasets/bltlab/lr-sum/resolve/main/eng
TRAIN_SHA=2df16925911f6c0df1e39091509fcc1881cf7f810165a65ba83921ee30f447f2
VAL_SHA=a1952d57879f7e22d0fd986cbf52aedb7d68ff3fb542b8012a5702864a3e3e0c
as_jo() { runuser -u "$J" -- "$@"; }
die() { rm -rf -- "$V" "$D"; rm -f -- "$MARK"; echo "$1"; exit "$2"; }   # failed apply leaves nothing behind
case "${1:-}" in
--apply)
  [ -e "$MARK" ] && { echo N3_ALREADY_APPLIED; exit 3; }
  [ -e "$V" ] || [ -e "$D" ] && { echo N3_TARGET_EXISTS; exit 3; }
  [ "$(stat -c %U /home/$J)" = "$J" ] || { echo N3_NO_HOME; exit 4; }
  [ "$($PY -c 'import sys;print("%d.%d"%sys.version_info[:2])')" = "3.10" ] || { echo N3_PY_VERSION; exit 4; }
  W=$(mktemp -d) && chown "$J" "$W" && chmod 700 "$W"; trap 'rm -rf "$W"' EXIT
  cat > "$W/req.txt" <<'REQ'
pyarrow==25.0.1 --hash=sha256:a4d6d5e9a3d1879a97c08ded0c797579b7965eafd0f0c26c30b45ccc06db939b
numpy==2.2.6 --hash=sha256:fc7b73d02efb0e18c000e9ad8b83480dfcd5dfd11065997ed4c6747470ae8915
REQ
  chown "$J" "$W/req.txt"
  umask 077
  as_jo mkdir -m 700 "$V" "$D" || { die N3_MKDIR 5; }
  as_jo $PY -m venv "$V" || { die N3_VENV 5; }
  as_jo "$V/bin/pip" install --isolated --no-cache-dir --require-hashes --only-binary=:all: --no-deps -r "$W/req.txt" >"$W/pip.log" 2>&1 || { tail -5 "$W/pip.log"; die N3_PIP 6; }
  for s in train:$TRAIN_SHA validation:$VAL_SHA; do
    n=${s%%:*}; h=${s##*:}
    as_jo curl -fsS --max-time 200 -o "$D/$n-00000-of-00001.parquet" "$HF/$n-00000-of-00001.parquet" || { die N3_DOWNLOAD_$n 7; }
    [ "$(sha256sum "$D/$n-00000-of-00001.parquet" | cut -d' ' -f1)" = "$h" ] || { die N3_HASH_$n 7; }
  done
  chmod 600 "$D"/*.parquet
  printf '%s\n' "applied_at=$(date -u +%FT%TZ)" "venv=$V" "data=$D" > "$MARK"; chmod 444 "$MARK"
  echo N3_APPLIED;;
--verify)
  [ -f "$MARK" ] || exit 1
  [ "$(stat -c '%a %U' "$V")" = "700 $J" ] && [ "$(stat -c '%a %U' "$D")" = "700 $J" ] || { echo N3_PERMS; exit 1; }
  [ ! -e "$D/test-00000-of-00001.parquet" ] || { echo N3_TEST_SPLIT_PRESENT; exit 1; }
  [ "$(sha256sum "$D/train-00000-of-00001.parquet" | cut -d' ' -f1)" = "$TRAIN_SHA" ] && [ "$(sha256sum "$D/validation-00000-of-00001.parquet" | cut -d' ' -f1)" = "$VAL_SHA" ] || { echo N3_DATA_HASH; exit 1; }
  [ "$(as_jo "$V/bin/python" -c 'import pyarrow,numpy;print(pyarrow.__version__,numpy.__version__)')" = "25.0.1 2.2.6" ] || { echo N3_VERSIONS; exit 1; }
  [ "$(as_jo "$V/bin/pip" list --format=freeze 2>/dev/null | grep -ciE '^(pyarrow|numpy)==')" = 2 ] || { echo N3_EXTRA_PKGS; exit 1; }
  $PY -c 'import pyarrow' 2>/dev/null && { echo N3_SYSTEM_PYTHON_CHANGED; exit 1; }
  echo N3_VERIFIED;;
--rollback)
  case "$V$D" in /home/jo/unt-nano03-venv/home/jo/unt-nano03-data) ;; *) exit 2;; esac
  rm -rf -- "$V" "$D"; rm -f -- "$MARK"; echo N3_ROLLED_BACK;;
*) exit 2;;
esac
