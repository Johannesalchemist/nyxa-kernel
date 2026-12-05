#!/usr/bin/env bash
# render_vfx.sh — VFX-Renderauftrag mit Vorprüfung (Director-Pipeline, Schritt "Rendering").
#   render_vfx.sh <job_dir> <scene_script.py> [preflight_frame]
# Ablauf: 1) Einzelframe rendern  2) qc_media.py frame  3) bei FAIL: Abbruch (Exit 10), kein Vollrender
#         4) Vollrender als PNG-Sequenz  5) finalize_vfx.sh (Export, QC, Archiv, Registrierung)
# Umgebung: BLENDER (Pfad zur geprüften Blender-Binary), LD_LIBRARY_PATH optional, THREADS (Default 3),
#           ARCHIVE (Default /home/jo/nyxa-archive), QC (Pfad zu qc_media.py), SPEC (QC-Spezifikation JSON)
# Das Szenen-Skript muss PNG nach $JOB/frames/ schreiben und darf Frame-Range/Ausgabe über
# die Umgebungsvariablen VFX_FRAME_START/VFX_FRAME_END/VFX_OUT überschreiben lassen.
set -euo pipefail
JOB=${1:?job_dir}; SCRIPT=${2:?scene_script}; PF=${3:-}
HERE=$(cd "$(dirname "$0")" && pwd)
BLENDER=${BLENDER:?BLENDER muss auf eine verifizierte Blender-Binary zeigen}
QC=${QC:-$HERE/../qc/qc_media.py}; THREADS=${THREADS:-3}
mkdir -p "$JOB/frames" "$JOB/preflight"
log(){ echo "$(date -u +%FT%TZ) $*" | tee -a "$JOB/pipeline.log"; }

log "engine $("$BLENDER" --version 2>/dev/null | head -1)"
# 1+2) Preflight
PF=${PF:-1}
VFX_FRAME_START=$PF VFX_FRAME_END=$PF VFX_OUT="$JOB/preflight/" \
  nice -n 15 "$BLENDER" -b -t "$THREADS" -P "$SCRIPT" > "$JOB/preflight/render.log" 2>&1 || { log "PREFLIGHT_RENDER_ERROR"; exit 10; }
PNG=$(ls "$JOB"/preflight/*.png 2>/dev/null | head -1 || true)
[ -n "$PNG" ] || { log "PREFLIGHT_NO_OUTPUT"; exit 10; }
if ! python3 "$QC" frame "$PNG" > "$JOB/preflight/qc.json"; then
  log "PREFLIGHT_FAIL $(tr -d ' \n' < "$JOB/preflight/qc.json")"; exit 10
fi
log "PREFLIGHT_PASS frame=$PF"
# 4) Vollrender
TIMER=""; [ -x /usr/bin/time ] && TIMER="/usr/bin/time -v"
VFX_OUT="$JOB/frames/" nice -n 15 $TIMER "$BLENDER" -b -t "$THREADS" -P "$SCRIPT" > "$JOB/render.log" 2>&1 \
  || { log "RENDER_ERROR"; exit 11; }
log "RENDER_DONE frames=$(ls "$JOB"/frames/*.png | wc -l)"
# 5) Abschluss
bash "$HERE/finalize_vfx.sh" "$JOB" "${ARCHIVE:-/home/jo/nyxa-archive}" "${FPS:-24}"
