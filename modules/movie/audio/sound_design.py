#!/usr/bin/env python3
"""sound_design.py — szenenbezogene Soundplanung → getrennte, synchrone Stems → Mix → Master → Mux.

Plan (JSON): { "scene": "...", "space": {"type": "room", "rt60": 0.6},
  "stems": [ {"name": "atmo", "role": "atmosphere", "source": "procedural:roomtone", "gain_db": -32},
             {"name": "fire", "role": "foley", "source": "procedural:fire", "drive": "<report.json mit fire-Liste>", "gain_db": -24},
             {"name": "dialog", "role": "dialog", "source": "file:<pfad>", "license": "..."},
             {"name": "music", "role": "music", "source": "file:<pfad>", "license": "...", "duck_under": "dialog"} ],
  "profile": "web" }
Alle Stems: 48 kHz, Stereo, exakt Videolänge (Sample-genau) → Synchronität per Konstruktion.
Raumakustik: gemeinsamer Hall (aecho-Näherung aus rt60) auf Foley/Dialog, nicht auf Atmo/Musik.
Lizenz: jeder Stem trägt eine Lizenzangabe; "procedural" = selbst erzeugt, keine Drittrechte. Fehlende Lizenz => Abbruch.
  sound_design.py <plan.json> <video.mp4> <out_dir>
"""
import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio_qc as q
SR = 48000

def vdur(v):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v],
                                capture_output=True, text=True).stdout)

def write_wav(path, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-channel_layout", "stereo", "-i", "-", path],
                   input=np.ascontiguousarray(x, np.float32).tobytes(), check=True)

def roomtone(n, rng):
    w = rng.normal(0, 1, (n, 2)).astype(np.float32)
    # rosa-ähnlich: kaskadierte Tiefpässe, dann Brumm-freier Raumton
    y = np.zeros_like(w); a = 0.995
    for c in range(2):
        acc = 0.0; col = w[:, c]; out = y[:, c]
        out[:] = np.convolve(col, np.ones(64) / 64, mode="same")
    return y / (np.abs(y).max() + 1e-9)

def fire(n, rng, drive, fps):
    """Knistern: Poisson-Impulse, Rate und Pegel folgen dem gemessenen Feuerflackern im Bild (Frame-genau)."""
    t = np.arange(n) / SR
    if drive:
        d = np.asarray(drive, np.float32); d = (d - d.min()) / (np.ptp(d) + 1e-9)
        env = np.interp(t * fps, np.arange(len(d)), d)
    else:
        env = np.full(n, 0.5, np.float32)
    rate = 6 + 40 * env  # Knackser pro Sekunde
    hits = rng.random(n) < rate / SR
    x = np.zeros(n, np.float32)
    idx = np.flatnonzero(hits)
    for i in idx:
        L = int(SR * rng.uniform(0.002, 0.02)); seg = rng.normal(0, 1, L) * np.exp(-np.linspace(0, 6, L))
        e = min(n, i + L); x[i:e] += seg[: e - i] * rng.uniform(0.3, 1.0)
    roar = np.convolve(rng.normal(0, 1, n), np.ones(400) / 400, mode="same") * (0.3 + 0.7 * env)
    y = 0.7 * x + 0.6 * roar / (np.abs(roar).max() + 1e-9)
    pan = 0.15  # Feuer leicht rechts (Kamin rechts im Bild)
    return np.stack([y * (1 - pan), y * (1 + pan)], 1) / (np.abs(y).max() + 1e-9)

def from_file(path, n):
    x = q.pcm(path, 2)
    return np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]

def main(a):
    plan = json.load(open(a[1])); video = a[2]; out = a[3]; os.makedirs(f"{out}/stems", exist_ok=True)
    fps = 24.0
    n = int(round(vdur(video) * SR)); rng = np.random.default_rng(5)
    stems, manifest = {}, {"scene": plan.get("scene"), "video": video, "samples": n, "sr": SR, "stems": []}
    for s in plan["stems"]:
        src = s["source"]; lic = s.get("license") or ("procedural (selbst erzeugt, keine Drittrechte)" if src.startswith("procedural") else None)
        if not lic:
            raise SystemExit(f"LICENSE_MISSING stem={s['name']}")
        if src == "procedural:roomtone":
            x = roomtone(n, rng)
        elif src == "procedural:fire":
            drive = json.load(open(s["drive"]))["fire"] if s.get("drive") else None
            x = fire(n, rng, drive, fps)
        elif src.startswith("file:"):
            x = from_file(src[5:], n)
        else:
            raise SystemExit(f"unknown source {src}")
        x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * 10 ** (s.get("gain_db", -24) / 20)  # RMS-Gain
        if s["role"] in ("foley", "dialog") and plan.get("space"):
            rt = plan["space"].get("rt60", 0.5); d = int(SR * 0.023); g = 10 ** (-3 * 0.023 / rt)
            y = x.copy()
            for k in range(1, 8):
                y[k * d:] += x[: n - k * d] * g ** k * 0.5
            x = y
        stems[s["name"]] = x.astype(np.float32)
        p = f"{out}/stems/{s['name']}.wav"; write_wav(p, x)
        manifest["stems"].append({"name": s["name"], "role": s["role"], "source": src, "license": lic, "path": p, "samples": len(x)})
    # Ducking: Musik unter Dialog
    for s in plan["stems"]:
        if s.get("duck_under") in stems:
            dia = np.abs(stems[s["duck_under"]]).mean(1); env = np.convolve(dia, np.ones(SR // 10) / (SR // 10), mode="same")
            stems[s["name"]] *= (1 - 0.6 * (env / (env.max() + 1e-9)))[:, None]
    mix = sum(stems.values()); mix = mix / max(1.0, float(np.abs(mix).max()) / 0.9)
    write_wav(f"{out}/mix.wav", mix)
    q.master(f"{out}/mix.wav", f"{out}/master.wav", plan.get("profile", "web"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", f"{out}/master.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", f"{out}/with_sound.mp4"], check=True)
    manifest["sync"] = {"all_stems_equal_length": len({m["samples"] for m in manifest["stems"]}) == 1}
    manifest["qc"] = q.check(f"{out}/master.wav", plan.get("profile", "web"), [tuple(x) for x in plan.get("intended_silence", [])])
    json.dump(manifest, open(f"{out}/sound_manifest.json", "w"), indent=1)
    print(json.dumps({"stems": [m["name"] for m in manifest["stems"]], "sync": manifest["sync"], "qc": manifest["qc"]["verdict"],
                      "loudness": manifest["qc"]["loudness"]}))
    return 0 if manifest["qc"]["verdict"] == "PASS" and manifest["sync"]["all_stems_equal_length"] else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
