#!/usr/bin/env bash
# End-to-End-Test der Produktionskette mit Mock-Engine (kein Blender, keine GPU):
#  good  -> Kette PASS_TECHNICAL, QC PASS, registriert, Critic PENDING
#  black -> Abbruch im Preflight (Exit 10), kein Vollrender, Lernvorschlag
#  frozen-> Preflight PASS (Einzelbild hat Inhalt), aber technische QC FAIL (Exit 5)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d)
cat > "$T/mock-blender" <<'EOF'
#!/usr/bin/env bash
[ "${1:-}" = "--version" ] && { echo "MockEngine 1.0"; exit 0; }
S=${VFX_FRAME_START:-1}; E=${VFX_FRAME_END:-48}; O=${VFX_OUT:?}
case "$MOCK_MODE" in
  good)   src="testsrc2=size=320x180:rate=24" ;;
  black)  src="color=c=black:size=320x180:rate=24" ;;
  frozen) src="testsrc2=size=320x180:rate=24" ; FRZ=1 ;;
esac
mkdir -p "$O"
for i in $(seq "$S" "$E"); do
  n=$i; [ -n "${FRZ:-}" ] && n=1
  ffmpeg -v error -y -f lavfi -i "$src" -vf "select=eq(n\,$((n-1)))" -frames:v 1 "$O/$(printf %04d "$i").png"
done
EOF
chmod +x "$T/mock-blender"
export BLENDER="$T/mock-blender" ARCHIVE="$T/archive" MEDIA_REGISTRY="$T/reg.jsonl"
pass=0; fail=0
run(){ # name mode expected_exit
  J="$T/job-$1"; echo "{\"job_dir\":\"$J\",\"shot_id\":\"TECHTEST\",\"scene_script\":\"/dev/null\",\"expect\":{\"width\":320,\"height\":180,\"fps\":24},\"canon\":\"technical_test\",\"provenance\":\"test\"}" > "$T/$1.json"
  MOCK_MODE=$2 node "$HERE/chain.mjs" "$T/$1.json" > "$T/$1.out" 2>&1; rc=$?
  if [ "$rc" = "$3" ]; then echo "PASS $1 (exit $rc)"; pass=$((pass+1)); else echo "FAIL $1 exit $rc != $3"; tail -20 "$T/$1.out"; fail=$((fail+1)); fi
}
run good good 0
grep -q '"verdict": "PASS_TECHNICAL"' "$T/good.out" && grep -q PENDING_INDEPENDENT_REVIEW "$T/good.out" && grep -q '"registered": true' "$T/good.out" \
  && { echo "PASS good: critic pending, registered"; pass=$((pass+1)); } || { echo "FAIL good details"; fail=$((fail+1)); }
run black black 10
[ ! -e "$T/job-black/frames/0002.png" ] && grep -q QC-PREFLIGHT "$T/black.out" \
  && { echo "PASS black: no full render, learning proposal"; pass=$((pass+1)); } || { echo "FAIL black details"; fail=$((fail+1)); }
run frozen frozen 5
echo "$pass passed, $fail failed"; rm -rf "$T"; [ "$fail" = 0 ]
