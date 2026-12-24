#!/usr/bin/env python3
"""Tracking-Genauigkeit gegen synthetische Kamerabewegung mit bekannter Wahrheit."""
import json, os, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp()
run = lambda *c: subprocess.run(c, check=True)
run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=1:duration=1", "-frames:v", "1", f"{T}/s.png")
def mk(name, z, x):
    run("ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "24", "-i", f"{T}/s.png", "-vf",
        f"scale=1280:720,zoompan=z='{z}':x='{x}':y='ih/2-(ih/zoom/2)':d=1:s=320x180:fps=24", "-frames:v", "48", f"{T}/{name}.mp4")
    out = subprocess.run([sys.executable, f"{H}/enhance_plate.py", f"{T}/{name}.mp4", f"{T}/{name}_b.mp4", "--off",
                          "firelight,haze,dust,bloom,grade"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)["track_final"]
ok = []
s, tx, ty = mk("zoom", "1+0.004*in", "iw/2-(iw/zoom/2)"); ok.append(abs(s - 1.188) < 0.01 and abs(tx) < 2); print("zoom", s, tx, ok[-1])
s, tx, ty = mk("pan", "1.1", "iw/2-(iw/zoom/2)+in*2"); ok.append(abs(s - 1.0) < 0.01 and abs(tx + 16) < 2); print("pan", s, tx, ok[-1])
print(f"{sum(ok)}/{len(ok)} passed"); sys.exit(0 if all(ok) else 1)
