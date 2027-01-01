#!/usr/bin/env python3
"""Positiv-/Negativtests für audio_qc.py mit synthetischen, absichtlich fehlerhaften Signalen."""
import os, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import audio_qc as q
T = tempfile.mkdtemp(prefix="aqc-")
def ff(name, *args):
    p = os.path.join(T, name); subprocess.run(["ffmpeg", "-v", "error", "-y", *args, p], check=True); return p
res = []
def check(n, c, r=None):
    c = bool(c); res.append(c); print(("PASS " if c else "FAIL ") + n, "" if c else r)
codes = lambda r: {i["code"] for i in r["issues"]}

# Grundsignal: rosa Rauschen (Atmo) + Sprachähnliche Modulation, 8 s
base = ff("base.wav", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.08:d=8,volume=1", "-ac", "2", "-ar", "48000")
good = os.path.join(T, "good.wav"); q.master(base, good, "web")
r = q.check(good, "web"); check("mastered web file passes", r["verdict"] == "PASS", r)

clip = ff("clip.wav", "-i", base, "-af", "volume=30dB")
r = q.check(clip, "web"); check("clipping detected with timecode", "CLIPPING" in codes(r) and r["issues"][0]["tc"].count(":") == 3, r)

gap = ff("gap.wav", "-i", base, "-af", "volume=enable='between(t,3,4.5)':volume=0")
r = q.check(gap, "streaming"); s = [i for i in r["issues"] if i["code"] == "UNINTENDED_SILENCE"]
check("unintended silence detected at ~3 s", bool(s) and 2.9 <= s[0]["t"] <= 3.1, r)
r = q.check(gap, "streaming", [(3.0, 4.5)]); check("intended silence accepted", "UNINTENDED_SILENCE" not in codes(r), r)

jump = ff("jump.wav", "-i", base, "-af", "volume=enable='gte(t,4)':volume=18dB")
r = q.check(jump, "cinema"); check("level jump detected", "LEVEL_JUMP" in codes(r), r)

quiet = ff("quiet.wav", "-i", base, "-af", "volume=-20dB")
r = q.check(quiet, "web"); check("loudness off target (web)", "LOUDNESS_OFF_TARGET" in codes(r), r)
mob = os.path.join(T, "mob.wav"); q.master(quiet, mob, "mobile")
r = q.check(mob, "mobile"); check("master fixes loudness for mobile profile", "LOUDNESS_OFF_TARGET" not in codes(r), r)

# Sync: Klicks bei 1,2,3 s; einmal korrekt, einmal 120 ms verspätet
clicks = "aevalsrc='if(lt(mod(t,1),0.004),0.9,0)':d=4:s=48000"
v = ["-f", "lavfi", "-i", "color=black:s=64x36:r=24:d=4"]
ok = ff("sync_ok.mp4", *v, "-f", "lavfi", "-i", clicks, "-shortest", "-c:v", "libx264", "-c:a", "aac")
late = ff("sync_late.mp4", *v, "-f", "lavfi", "-i", clicks + ",adelay=120|120", "-shortest", "-c:v", "libx264", "-c:a", "aac")
r = q.sync(ok, [1, 2, 3]); check("sync ok passes", r["verdict"] == "PASS", r)
r = q.sync(late, [1, 2, 3]); check("120 ms offset detected", r["verdict"] == "FAIL" and 90 < r["median_ms"] < 150, r)

# Verständlichkeit: Sprachersatz = moduliertes Band-Rauschen 1–4 kHz; Musik laut vs. leise
dia = ff("dia.wav", "-f", "lavfi", "-i", "anoisesrc=c=white:a=0.3:d=6", "-af", "highpass=f=300,lowpass=f=4000,volume='0.5+0.5*sin(2*PI*3*t)':eval=frame", "-ac", "1", "-ar", "48000")
mus_soft = ff("mus_soft.wav", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.02:d=6", "-ac", "1", "-ar", "48000")
mus_loud = ff("mus_loud.wav", "-f", "lavfi", "-i", "anoisesrc=c=white:a=0.4:d=6", "-ac", "1", "-ar", "48000")
r = q.intelligibility(dia, mus_soft); check("clear dialog passes all devices", r["verdict"] == "PASS", r)
r = q.intelligibility(dia, mus_loud); check("masked dialog fails with repair order", r["verdict"] == "FAIL" and r["repair"], r)

print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
