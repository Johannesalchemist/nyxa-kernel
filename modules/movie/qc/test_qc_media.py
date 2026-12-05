#!/usr/bin/env python3
"""Positiv- und Negativtests für qc_media.py mit absichtlich fehlerhaften Medien (ffmpeg lavfi)."""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qc_media as q

T = tempfile.mkdtemp(prefix="qc-")
EXP = {"expect": {"width": 640, "height": 360, "fps": 24, "frames": 48, "codec": "h264", "pix_fmt": "yuv420p"}}

def mk(name, vf_src, extra=None, out_opts=None):
    p = os.path.join(T, name)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", vf_src]
    cmd += (extra or [])
    cmd += out_opts or ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    subprocess.run(cmd + [p], check=True)
    return p

MOVING = "testsrc2=size=640x360:rate=24:duration=2"
def codes(r): return sorted({i["code"] for i in r["issues"]})

results = []
def check(name, cond, r):
    results.append((name, cond))
    print(("PASS " if cond else "FAIL ") + name, codes(r))

good = mk("good.mp4", MOVING)
r = q.analyze(good, EXP); check("good video passes", r["verdict"] == "PASS", r)

black = mk("black.mp4", "color=c=black:size=640x360:rate=24:duration=2")
r = q.analyze(black, EXP); check("full black fails BLACK_FULL", "BLACK_FULL" in codes(r), r)

# beabsichtigtes Schwarz (Abblende 1.5-2.0 s) wird nicht als Fehler gewertet
fade = mk("fadeout.mp4", MOVING, ["-vf", "fade=t=out:st=1.3:d=0.2"])
r = q.analyze(fade, {**EXP, "intended_black": [[1.45, 2.0]]})
check("intended fade-to-black passes", r["verdict"] == "PASS", r)
r = q.analyze(fade, EXP); check("same fade without spec fails BLACK_SEGMENT", "BLACK_SEGMENT" in codes(r), r)

frozen = mk("frozen.mp4", "testsrc2=size=640x360:rate=24:duration=2", ["-vf", "trim=end_frame=1,loop=loop=47:size=1:start=0,setpts=N/24/TB"])
r = q.analyze(frozen, EXP); check("frozen video fails FREEZE", "FREEZE" in codes(r), r)
r = q.analyze(frozen, {**EXP, "intended_freeze": [[0, 2.0]]}); check("intended freeze passes", "FREEZE" not in codes(r), r)

wrongfps = mk("wrongfps.mp4", "testsrc2=size=640x360:rate=30:duration=2")
r = q.analyze(wrongfps, EXP); check("wrong fps fails", "WRONG_FPS" in codes(r), r)

wrongres = mk("wrongres.mp4", "testsrc2=size=1890x1080:rate=24:duration=2")
r = q.analyze(wrongres, EXP); check("wrong resolution fails", "WRONG_WIDTH" in codes(r), r)

nofs = mk("nofaststart.mp4", MOVING, out_opts=["-c:v", "libx264", "-pix_fmt", "yuv420p"])
r = q.analyze(nofs, EXP); check("missing faststart fails", "NO_FASTSTART" in codes(r), r)

# einzelner weißer Glitch-Frame in dunklem, bewegtem Material
glitch = mk("glitch.mp4", "testsrc2=size=640x360:rate=24:duration=2",
            ["-vf", "eq=brightness=-0.35,geq=lum='if(eq(N,24),235,lum(X,Y))':cb='cb(X,Y)':cr='cr(X,Y)'"])
r = q.analyze(glitch, EXP); check("single corrupt frame detected", "CORRUPT_FRAME" in codes(r), r)

trunc = os.path.join(T, "truncated.mp4")
data = open(good, "rb").read(); open(trunc, "wb").write(data[: len(data) // 2])
r = q.analyze(trunc, EXP); check("truncated file fails", r["verdict"] == "FAIL", r)

garbage = os.path.join(T, "garbage.mp4"); open(garbage, "wb").write(os.urandom(4096))
r = q.analyze(garbage, EXP); check("garbage file fails UNDECODABLE", "UNDECODABLE" in codes(r), r)

# Preflight-Einzelframe
png_black = os.path.join(T, "b.png"); png_ok = os.path.join(T, "ok.png")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:size=64x36", "-frames:v", "1", png_black], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=64x36", "-frames:v", "1", png_ok], check=True)
r = q.frame_check(png_black); check("preflight black frame fails", "BLACK_FRAME" in codes(r), r)
r = q.frame_check(png_ok); check("preflight good frame passes", r["verdict"] == "PASS", r)

failed = [n for n, c in results if not c]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
