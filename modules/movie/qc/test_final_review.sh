#!/usr/bin/env bash
# Endabnahme: Stille in S2 (Film-TC 00:00:02:12±1), Farbsprung S1→S2, Formatfehler in gesperrtem S3 nur als VORSCHLAG.
set -euo pipefail; H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); cd "$T"
ffmpeg -v error -y -f lavfi -i "testsrc2=size=320x180:rate=24:duration=2" -f lavfi -i "anoisesrc=c=pink:a=0.1:d=2" -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac s1.mp4
ffmpeg -v error -y -f lavfi -i "testsrc2=size=320x180:rate=24:duration=2" -f lavfi -i "anoisesrc=c=pink:a=0.1:d=2" -vf "colorchannelmixer=rr=0.3:gg=0.3:bb=1.2" -af "volume=enable='between(t,0.5,1.5)':volume=0" -shortest -c:v libx264 -pix_fmt yuv420p -c:a aac s2.mp4
ffmpeg -v error -y -f lavfi -i "testsrc2=size=320x180:rate=30:duration=2" -c:v libx264 -pix_fmt yuv420p s3.mp4
echo '{"title":"t","shots":[{"id":"S1","file":"s1.mp4"},{"id":"S2","file":"s2.mp4"},{"id":"S3","file":"s3.mp4","locked":true}]}' > edl.json
python3 "$H/final_review.py" edl.json fr.json >/dev/null || true
python3 - <<'PY'
import json; f=json.load(open("fr.json"))["findings"]
c=lambda code,shot: [x for x in f if x["code"]==code and x["shot"]==shot]
ok=[bool(c("UNINTENDED_SILENCE","S2")) and c("UNINTENDED_SILENCE","S2")[0]["tc"] in ("00:00:02:12","00:00:02:13"),
    bool(c("CONTINUITY_JUMP","S1→S2")),
    bool(c("FORMAT_MISMATCH","S3")) and c("FORMAT_MISMATCH","S3")[0]["status"]=="VORSCHLAG_LOCKED",
    all("repair" in x for x in f), not c("FORMAT_MISMATCH","S1")]
print(f"{sum(ok)}/{len(ok)} passed"); raise SystemExit(0 if all(ok) else 1)
PY
