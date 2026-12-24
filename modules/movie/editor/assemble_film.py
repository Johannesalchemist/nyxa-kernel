#!/usr/bin/env python3
"""assemble_film.py — editierbare Timeline (JSON) -> abspielbarer Film (MP4 H.264/AAC, yuv420p, faststart).

Timeline: {"title": "...", "width": 1280, "height": 720, "fps": 24, "profile": "web",
  "items": [ {"id": "ACT-I-II", "type": "clip", "file": "...", "locked": true, "label": "..."},
             {"id": "S12", "type": "still", "file": "x.jpg", "dur": 6, "label": "..."},
             {"id": "S15", "type": "gap", "dur": 3, "label": "S15 Aisha – Material fehlt"} ]}
Jedes Item wird auf gemeinsames Format konformiert (scale+pad, fps, Stereo 48 kHz; fehlender Ton = Stille),
Clips erhalten kurze Ein-/Ausblendung (0.25 s) – gesperrte Items (locked) bleiben inhaltlich unverändert,
nur Format-Konform (kein Schnitt, keine Farbe). Lücken werden als sichtbare Tafel markiert, nie mit Ersatzmaterial gefüllt.
Ausgabe: <out>/film.mp4, <out>/segments/*.mp4, <out>/scene_matrix.json (Film-Timecode je Item, Quelle, sha256).
  assemble_film.py <timeline.json> <out_dir>
"""
import hashlib, json, os, subprocess, sys

def sh(*c):
    subprocess.run(c, check=True)

def probe(p):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                                   "-of", "json", p], capture_output=True, text=True).stdout)
    return float(o["format"].get("duration", 0)), any(s["codec_type"] == "audio" for s in o.get("streams", []))

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def tc(t, fps):
    f = int(round(t * fps)); s, fr = divmod(f, fps); m, s = divmod(s, 60); h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}:{fr:02d}"

def main(a):
    tl = json.load(open(a[1])); out = a[2]; os.makedirs(f"{out}/segments", exist_ok=True)
    W, H, R = tl.get("width", 1280), tl.get("height", 720), tl.get("fps", 24)
    conform = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={R},format=yuv420p"
    venc = ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"]
    aenc = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    lab = lambda t: ("drawtext=text='" + t.replace("'", "").replace(":", "\\:") +
                     "':x=(w-tw)/2:y=(h-th)/2:fontsize=40:fontcolor=white@0.9")
    segs, matrix, t = [], [], 0.0
    for i, it in enumerate(tl["items"]):
        seg = f"{out}/segments/{i:02d}_{it['id']}.mp4"
        if it["type"] == "clip":
            dur, has_a = probe(it["file"])
            fade = "" if it.get("locked") else f",fade=t=in:d=0.25,fade=t=out:st={max(0, dur - 0.25):.3f}:d=0.25"
            ain = ["-i", it["file"]] if has_a else ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
            amap = "0:a:0" if has_a else "1:a"
            if has_a:
                sh("ffmpeg", "-v", "error", "-y", "-i", it["file"], "-vf", conform + fade,
                   "-af", "aresample=48000,aformat=channel_layouts=stereo", "-map", "0:v:0", "-map", "0:a:0",
                   *venc, *aenc, "-t", f"{dur:.3f}", seg)
            else:
                sh("ffmpeg", "-v", "error", "-y", "-i", it["file"], *ain, "-vf", conform + fade,
                   "-map", "0:v:0", "-map", amap, *venc, *aenc, "-t", f"{dur:.3f}", seg)
            src = {"file": it["file"], "sha256": sha(it["file"])}
        elif it["type"] == "still":
            dur = float(it.get("dur", 5)); n = int(dur * R)
            kb = f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},zoompan=z='1+0.08*on/{n}':d={n}:s={W}x{H}:fps={R}"
            sh("ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", it["file"], "-f", "lavfi", "-t", f"{dur:.3f}",
               "-i", "anullsrc=r=48000:cl=stereo", "-vf", kb + f",fade=t=in:d=0.5,fade=t=out:st={dur-0.5:.3f}:d=0.5,format=yuv420p",
               "-map", "0:v", "-map", "1:a", *venc, *aenc, "-t", f"{dur:.3f}", seg)
            src = {"file": it["file"], "sha256": sha(it["file"])}
        else:  # gap: sichtbare Markierung, kein Ersatzmaterial
            dur = float(it.get("dur", 3))
            sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", f"{dur:.3f}", "-i", f"color=c=0x111111:s={W}x{H}:r={R}",
               "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
               "-vf", lab(it.get("label", it["id"])) + ",format=yuv420p", "-map", "0:v", "-map", "1:a", *venc, *aenc, seg)
            src = None
        d, _ = probe(seg)
        matrix.append({"id": it["id"], "type": it["type"], "label": it.get("label"), "locked": bool(it.get("locked")),
                       "start_tc": tc(t, R), "dur": round(d, 3), "source": src, "segment": seg})
        segs.append(seg); t += d
    with open(f"{out}/concat.txt", "w") as f:
        f.writelines(f"file '{os.path.abspath(s)}'\n" for s in segs)
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{out}/concat.txt",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{out}/film.mp4")
    rep = {"title": tl.get("title"), "duration_tc": tc(t, R), "film": f"{out}/film.mp4", "film_sha256": sha(f"{out}/film.mp4"),
           "items": matrix, "gaps": [m["id"] for m in matrix if m["type"] == "gap"]}
    json.dump(rep, open(f"{out}/scene_matrix.json", "w"), indent=1)
    print(json.dumps({"film": rep["film"], "sha256": rep["film_sha256"], "duration": rep["duration_tc"], "gaps": rep["gaps"]}))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
