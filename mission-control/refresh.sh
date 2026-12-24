#!/bin/sh
# Read-only auto refresh for Mission Control: rebuilds index.html + data.json from repo data every N seconds (default 300).
# Writes only these two files; never touches runtime or production. The page reloads itself when data.json changes.
cd "$(dirname "$0")" || exit 1; while :; do node build.mjs >/dev/null 2>&1; sleep "${1:-300}"; done
