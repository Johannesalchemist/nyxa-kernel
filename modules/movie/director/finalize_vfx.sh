#!/usr/bin/env bash
# finalize_vfx.sh — automatischer Abschluss eines VFX-Renderauftrags (Director-Pipeline).
#   finalize_vfx.sh <job_dir> <archive_root> [fps=24]
# 1) Frames (Renderer-PNG; sonst aus Blender-Video dekodiert, Herkunft wird vermerkt)
# 2) Web-Export H.264/yuv420p/native Auflösung/Faststart
# 3) Technische QC (qc_media.py): Decode, Auflösung, fps, Framezahl, Dauer, Schwarz, Standbild,
#    beschädigte Frames, Faststart. Spezifikation optional in <job_dir>/qc_spec.json
#    (z. B. intended_black/intended_freeze für dramaturgische Absicht). FAIL => Exit 5, kein "erfolgreich".
# 4) Prüfsummen, Archivkopie, Registrierung in der Media Bridge (media_register.py), falls vorhanden.
# Keine Neugenerierung, keine GPU.
set -euo pipefail
JOB=${1:?job_dir}; ARCH=${2:?archive_root}; FPS=${3:-24}
HERE=$(cd "$(dirname "$0")" && pwd)
QC=${QC:-$HERE/../qc/qc_media.py}
REG=${REG:-$HERE/../media-bridge/media_register.py}
NAME=$(basename "$JOB"); OUT="$JOB/final"; mkdir -p "$OUT" "$JOB/frames"

if ! ls "$JOB"/frames/*.png >/dev/null 2>&1; then
  SRC=$(ls "$JOB"/out/*.mp4 | head -1)
  ffmpeg -v error -i "$SRC" -start_number 1 "$JOB/frames/%04d.png"
  echo "frames_source=decoded_from:$(basename "$SRC")" > "$OUT/frames.provenance"
else
  echo "frames_source=renderer_png" > "$OUT/frames.provenance"
fi
N=$(ls "$JOB"/frames/*.png | wc -l)
FIRST=$(ls "$JOB"/frames/*.png | head -1 | xargs basename | tr -dc 0-9 | sed 's/^0*//')
W=$(ffprobe -v error -show_entries stream=width -of csv=p=0 "$(ls "$JOB"/frames/*.png | head -1)")
H=$(ffprobe -v error -show_entries stream=height -of csv=p=0 "$(ls "$JOB"/frames/*.png | head -1)")

MP4="$OUT/$NAME.mp4"
ffmpeg -v error -y -framerate "$FPS" -start_number "${FIRST:-1}" -i "$JOB/frames/%04d.png" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -r "$FPS" -movflags +faststart "$MP4"

# Erwartungen aus dem Auftrag + optionale Dramaturgie-Spezifikation zusammenführen
python3 - "$JOB/qc_spec.json" "$OUT/qc_spec.effective.json" "$W" "$H" "$FPS" "$N" <<'PY'
import json, os, sys
src, dst, w, h, fps, n = sys.argv[1:]
spec = json.load(open(src)) if os.path.exists(src) else {}
exp = spec.setdefault("expect", {})
exp.update({"width": int(w), "height": int(h), "fps": float(fps), "frames": int(n),
            "codec": "h264", "pix_fmt": "yuv420p", "duration": round(int(n) / float(fps), 3)})
json.dump(spec, open(dst, "w"), indent=1)
PY
if ! python3 "$QC" video "$MP4" --spec "$OUT/qc_spec.effective.json" > "$OUT/qc.json"; then
  echo "QC_FAIL $(python3 -c "import json,sys;print([i['code'] for i in json.load(open(sys.argv[1]))['issues']])" "$OUT/qc.json")"
  exit 5
fi

( cd "$JOB" && sha256sum final/*.mp4 *.blend *.py render.log frames/*.png 2>/dev/null ) > "$OUT/SHA256SUMS" || true
DEST="$ARCH/vfx/$NAME"; mkdir -p "$DEST"
cp -a "$JOB"/frames "$OUT" "$DEST"/
cp -a "$JOB"/render.log "$JOB"/pipeline.log "$JOB"/*.blend "$JOB"/*.py "$DEST"/ 2>/dev/null || true
SHA=$(sha256sum "$MP4" | cut -c1-64)
if [ -f "$REG" ]; then
  python3 "$REG" add "$DEST/final/$NAME.mp4" --kind render --scene "${SCENE:-unassigned}" \
    --provenance "${PROVENANCE:-vfx-pipeline:$NAME}" --canon "${CANON:-technical_test}" >/dev/null && echo "REGISTERED"
fi
echo "OK frames=$N mp4=$MP4 sha256=$SHA qc=PASS archive=$DEST"
