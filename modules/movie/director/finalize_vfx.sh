#!/usr/bin/env bash
# finalize_vfx.sh — automatischer Abschluss eines VFX-Renderauftrags (Director-Pipeline).
# Erzeugt aus Einzelbildern (oder einem Blender-Video) eine web-taugliche MP4,
# prüft sie vollständig und archiviert Projektdatei, Frames, Log und Manifest.
# Keine Neugenerierung, keine GPU. Nutzung:
#   finalize_vfx.sh <job_dir> <archive_root> [fps=24]
# Erwartet in <job_dir>: frames/####.png ODER out/*.mp4, *.blend (optional), render.log
set -euo pipefail
JOB=${1:?job_dir}; ARCH=${2:?archive_root}; FPS=${3:-24}
NAME=$(basename "$JOB"); OUT="$JOB/final"; mkdir -p "$OUT" "$JOB/frames"

# 1) Frames bereitstellen: vorhandene PNGs nutzen, sonst aus Blender-Video dekodieren
if ! ls "$JOB"/frames/*.png >/dev/null 2>&1; then
  SRC=$(ls "$JOB"/out/*.mp4 | head -1)
  ffmpeg -v error -i "$SRC" -start_number 1 "$JOB/frames/%04d.png"
  echo "frames_source=decoded_from:$(basename "$SRC")" > "$OUT/frames.provenance"
else
  echo "frames_source=renderer_png" > "$OUT/frames.provenance"
fi
N=$(ls "$JOB"/frames/*.png | wc -l)

# 2) Web-Export: H.264, yuv420p, native Auflösung, Faststart
MP4="$OUT/$NAME.mp4"
ffmpeg -v error -y -framerate "$FPS" -start_number 1 -i "$JOB/frames/%04d.png" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -r "$FPS" -movflags +faststart "$MP4"

# 3) Prüfung: Metadaten + vollständige Dekodierung ohne Fehler, Framezahl stimmt
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames \
  -of json "$MP4" > "$OUT/ffprobe.json"
ffmpeg -v error -i "$MP4" -f null - 2> "$OUT/decode_errors.txt"
DECODED=$(grep -o '"nb_read_frames": "[0-9]*"' "$OUT/ffprobe.json" | tr -dc 0-9)
[ -s "$OUT/decode_errors.txt" ] && { echo "DECODE_ERRORS"; exit 2; }
[ "$DECODED" = "$N" ] || { echo "FRAME_MISMATCH $DECODED != $N"; exit 3; }
head -c 64 "$MP4" | od -c | grep -q "f   t   y   p" || true
# Faststart: moov muss vor mdat liegen
python3 - "$MP4" <<'PY' || { echo "NO_FASTSTART"; exit 4; }
import sys,struct
f=open(sys.argv[1],'rb');o=[]
while True:
    h=f.read(8)
    if len(h)<8:break
    s,t=struct.unpack('>I4s',h);o.append(t)
    if s==1:s=struct.unpack('>Q',f.read(8))[0];f.seek(s-16,1)
    else:f.seek(s-8,1)
sys.exit(0 if o.index(b'moov')<o.index(b'mdat') else 1)
PY

# 4) Manifest + Archiv (Kopie, Original bleibt unverändert)
( cd "$JOB" && sha256sum final/*.mp4 *.blend *.py render.log frames/*.png 2>/dev/null ) > "$OUT/SHA256SUMS" || true
DEST="$ARCH/vfx/$NAME"; mkdir -p "$DEST"
cp -a "$JOB"/frames "$OUT" "$JOB"/render.log "$DEST"/
cp -a "$JOB"/*.blend "$JOB"/*.py "$DEST"/ 2>/dev/null || true
echo "OK frames=$N mp4=$MP4 sha256=$(sha256sum "$MP4" | cut -c1-64) archive=$DEST"
