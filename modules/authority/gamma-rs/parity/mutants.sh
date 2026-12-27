#!/bin/bash
# Tests the test: builds the Rust gate with one deliberate mistake at a time. Every mistake must be caught by the parity run.
# usage: mutants.sh <dist dir> [only names containing this text]
set -u; H=$(cd "$(dirname "$0")/.." && pwd); D=$1; ONLY=${2:-}; W=$(mktemp -d); trap 'rm -rf "${W:?}"' EXIT; cp -r "$H/Cargo.toml" "$H/src" "$W/"; caught=0; missed=0
m() { # name | file | old | new
  case "$1" in *"$ONLY"*) ;; *) return;; esac
  cp "$H/src/"*.rs "$W/src/"; python3 - "$W/src/$2" "$3" "$4" <<'P' || { echo "NOT APPLICABLE $1"; missed=$((missed+1)); return; }
import sys; f, a, b = sys.argv[1:]; s = open(f).read(); assert s.count(a) == 1, (a, s.count(a)); open(f, "w").write(s.replace(a, b))
P
  (cd "$W" && CARGO_TARGET_DIR="$W/t" cargo build -q --release --target wasm32-unknown-unknown 2>"$W/err") || { echo "DOES NOT BUILD $1"; head -5 "$W/err"; missed=$((missed+1)); return; }
  if node "$H/parity/parity.mjs" "$D" "$W/t/wasm32-unknown-unknown/release/nyxa_gamma.wasm" --quick >/dev/null 2>&1; then echo "MISSED $1"; missed=$((missed+1)); else echo "caught $1"; caught=$((caught+1)); fi; }
m "radius limit off by one" gate.rs 'r >= HIGH_RADIUS' 'r > HIGH_RADIUS'
m "age limit exclusive" gate.rs '(0.0..=STALE_EVIDENCE_MS)' '(0.0..STALE_EVIDENCE_MS)'
m "future evidence accepted" gate.rs '(0.0..=STALE_EVIDENCE_MS)' '(-1.0..=STALE_EVIDENCE_MS)'
m "mode compared the wrong way at equality" gate.rs 'c.mode < policy.minimum_mode' 'c.mode <= policy.minimum_mode'
m "estimate compared the wrong way at equality" gate.rs 'p.estimated < policy.capability' 'p.estimated <= policy.capability'
m "I3 without mandate" gate.rs 'Capability::I3 if !c.mandate => return I3RequiresMandate' 'Capability::I3 if c.degraded => return I3RequiresMandate'
m "expired grant accepted" gate.rs 'Grant::Expired => return GrantExpired' 'Grant::Expired => {}'
m "high risk ignored" gate.rs 'policy.risk == Risk::High' 'policy.risk == Risk::High && c.degraded'
m "Rust whitespace instead of JavaScript" gate.rs 'claim.source.chars().all(is_js_space)' 'claim.source.trim().is_empty()'
m "fractional radius accepted" gate.rs ' || r.fract() != 0.0' ''
m "C3 before C2" gate.rs 'if c.mode < policy.minimum_mode { return ModeBelowMinimum; }' 'if p.estimated < policy.capability { return IrreversibilityUnderestimated; } if c.mode < policy.minimum_mode { return ModeBelowMinimum; }'
m "wrong claim index" gate.rs '(0u32..).zip(claims)' '(1u32..).zip(claims)'
m "dot segments not removed" target.rs ' && *s != "."' ''
m "double slash not collapsed" target.rs '!s.is_empty() && ' ''
m "traversal treated as harmless" target.rs 'Split::Traversal => true' 'Split::Traversal => false'
m "root id of 65 characters" target.rs '(1..=64)' '(1..=65)'
m "line separator allowed in path" target.rs ", '\\u{2029}'" ''
m "one protected entry missing" target.rs '"src/srm/",' '"src/srn/",'
m "file prefix matched as whole name" target.rs 'return h.starts_with(w)' 'return h == w'
m "leap year rule" time.rs 'y % 400 == 0' 'y % 400 == 1'
m "milliseconds without the V8 quirk" time.rs 'digits[zeros..].iter().take(9)' 'digits.iter().take(9)'
m "wrong reason text" gate.rs '"human_grant_expired"' '"human_grant_invalid_"'
echo "$caught caught, $missed missed"; [ $missed = 0 ]
