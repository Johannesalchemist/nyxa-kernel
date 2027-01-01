#!/usr/bin/env python3
"""qc_media.py — technische Qualitätskontrolle für Renderergebnisse (Movie Factory).

Grundsatz: Ein dekodierbares Video ist noch kein erfolgreicher Render.
Geprüft werden Dekodierbarkeit, Auflösung, Framerate, Framezahl/Dauer, Schwarzbilder,
unbeabsichtigte Standbilder, beschädigte Frames und Faststart. Beabsichtigte
dramaturgische Schwarz-/Standbereiche werden über die Spezifikation (intended_black,
intended_freeze, in Sekunden) von Renderfehlern unterschieden.

Nutzung:
  qc_media.py video <file.mp4> [--spec spec.json]   -> JSON-Bericht, Exit 0=PASS, 1=FAIL
  qc_media.py frame <file.png> [--min-mean 20]        -> Einzelframe-Vorprüfung (Preflight)
Nur Standardbibliothek + ffmpeg/ffprobe.
"""
import json, re, struct, subprocess, sys

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr

def probe(path):
    rc, out, err = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                        "-show_entries", "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames:format=duration",
                        "-of", "json", path])
    if rc != 0:
        return None, err.strip()
    j = json.loads(out)
    if not j.get("streams"):
        return None, "no_video_stream"
    s = j["streams"][0]
    num, den = (s.get("r_frame_rate") or "0/1").split("/")
    return {
        "codec": s.get("codec_name"), "pix_fmt": s.get("pix_fmt"),
        "width": s.get("width"), "height": s.get("height"),
        "fps": round(int(num) / max(int(den), 1), 3),
        "frames": int(s.get("nb_read_frames") or 0),
        "duration": round(float(j.get("format", {}).get("duration") or 0), 3),
    }, None

def faststart(path):
    try:
        order = []
        with open(path, "rb") as f:
            while True:
                h = f.read(8)
                if len(h) < 8:
                    break
                size, typ = struct.unpack(">I4s", h)
                order.append(typ)
                if size == 1:
                    size = struct.unpack(">Q", f.read(8))[0]; f.seek(size - 16, 1)
                elif size == 0:
                    break
                else:
                    f.seek(size - 8, 1)
        return b"moov" in order and b"mdat" in order and order.index(b"moov") < order.index(b"mdat")
    except Exception:
        return False

def intervals(stderr, start_key, end_key):
    starts = [float(x) for x in re.findall(start_key + r"[:=]\s*([0-9.]+)", stderr)]
    ends = [float(x) for x in re.findall(end_key + r"[:=]\s*([0-9.]+)", stderr)]
    return [(s, ends[i] if i < len(ends) else None) for i, s in enumerate(starts)]

def covered(iv, allowed, dur, tol=0.05):
    s, e = iv
    e = dur if e is None else e
    return any(s >= a - tol and e <= b + tol for a, b in allowed)

def analyze(path, spec):
    issues, info = [], {}
    meta, err = probe(path)
    if meta is None:
        return {"verdict": "FAIL", "issues": [{"code": "UNDECODABLE", "detail": err}], "meta": None}
    info.update(meta)
    rc, _, derr = run(["ffmpeg", "-v", "error", "-i", path, "-f", "null", "-"])
    if rc != 0 or derr.strip():
        issues.append({"code": "DECODE_ERRORS", "detail": derr.strip()[:400]})
    exp = spec.get("expect", {})
    for k in ("width", "height", "codec", "pix_fmt"):
        if k in exp and meta[k] != exp[k]:
            issues.append({"code": "WRONG_" + k.upper(), "detail": f"{meta[k]} != {exp[k]}"})
    if "fps" in exp and abs(meta["fps"] - exp["fps"]) > 0.01:
        issues.append({"code": "WRONG_FPS", "detail": f"{meta['fps']} != {exp['fps']}"})
    if "frames" in exp and meta["frames"] != exp["frames"]:
        issues.append({"code": "FRAME_COUNT", "detail": f"{meta['frames']} != {exp['frames']}"})
    if "duration" in exp and abs(meta["duration"] - exp["duration"]) > 1.0 / max(meta["fps"], 1) + 0.01:
        issues.append({"code": "WRONG_DURATION", "detail": f"{meta['duration']} != {exp['duration']}"})
    if spec.get("require_faststart", True) and path.lower().endswith((".mp4", ".mov")) and not faststart(path):
        issues.append({"code": "NO_FASTSTART"})
    dur = meta["duration"]
    # Schwarzbilder (blackdetect) – nur beabsichtigte Bereiche sind erlaubt
    _, _, bl = run(["ffmpeg", "-v", "info", "-i", path, "-vf",
                    f"blackdetect=d={spec.get('black_min_s', 0.04)}:pix_th={spec.get('black_pix_th', 0.10)}",
                    "-an", "-f", "null", "-"])
    blacks = intervals(bl, "black_start", "black_end")
    info["black_intervals"] = blacks
    allowed_b = [tuple(x) for x in spec.get("intended_black", [])]
    for iv in blacks:
        if not covered(iv, allowed_b, dur):
            whole = iv[0] <= 0.05 and (iv[1] is None or iv[1] >= dur - 0.05)
            issues.append({"code": "BLACK_FULL" if whole else "BLACK_SEGMENT", "detail": iv})
    # Unbeabsichtigte Standbilder (freezedetect)
    fd = spec.get("freeze_min_s", 0.5)
    _, _, fz = run(["ffmpeg", "-v", "info", "-i", path, "-vf",
                    f"freezedetect=n={spec.get('freeze_noise', 0.001)}:d={fd}", "-an", "-f", "null", "-"])
    freezes = intervals(fz, "lavfi.freezedetect.freeze_start", "lavfi.freezedetect.freeze_end")
    info["freeze_intervals"] = freezes
    allowed_f = [tuple(x) for x in spec.get("intended_freeze", [])]
    for iv in freezes:
        if not covered(iv, allowed_f, dur):
            issues.append({"code": "FREEZE", "detail": iv})
    # Beschädigte Frames: Ausreißer-Sprünge in der Luma zwischen Nachbarframes (Einzelframe-Glitch)
    _, _, ss = run(["ffmpeg", "-v", "info", "-i", path, "-vf",
                    "signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-an", "-f", "null", "-"])
    y = [float(v) for v in re.findall(r"lavfi\.signalstats\.YAVG=([0-9.]+)", ss)]
    info["luma_mean"] = round(sum(y) / len(y), 2) if y else None
    thr = spec.get("glitch_luma_jump", 40.0)
    for i in range(1, len(y) - 1):
        if abs(y[i] - y[i - 1]) > thr and abs(y[i] - y[i + 1]) > thr:
            issues.append({"code": "CORRUPT_FRAME", "detail": {"frame": i, "yavg": y[i]}})
    return {"verdict": "FAIL" if issues else "PASS", "issues": issues, "meta": info}

def frame_check(path, min_mean=20.0, min_std=2.0):  # YAVG 16 = Video-Schwarz (limited range)
    """Preflight: ein Einzelframe muss Bildinhalt haben (nicht schwarz, nicht flach)."""
    _, _, ss = run(["ffmpeg", "-v", "info", "-i", path, "-vf",
                    "signalstats,metadata=print", "-f", "null", "-"])
    def g(k):
        m = re.search(r"lavfi\.signalstats\." + k + r"=([0-9.]+)", ss)
        return float(m.group(1)) if m else None
    yavg, ymin, ymax = g("YAVG"), g("YMIN"), g("YMAX")
    issues = []
    if yavg is None:
        issues.append({"code": "UNREADABLE_FRAME"})
    else:
        if yavg < min_mean:
            issues.append({"code": "BLACK_FRAME", "detail": yavg})
        if ymax - ymin < min_std:
            issues.append({"code": "FLAT_FRAME", "detail": [ymin, ymax]})
    return {"verdict": "FAIL" if issues else "PASS", "issues": issues,
            "meta": {"yavg": yavg, "ymin": ymin, "ymax": ymax}}

def main(argv):
    if len(argv) < 3 or argv[1] not in ("video", "frame"):
        print(__doc__); return 2
    spec = {}
    if "--spec" in argv:
        spec = json.load(open(argv[argv.index("--spec") + 1]))
    if argv[1] == "video":
        r = analyze(argv[2], spec)
    else:
        mm = float(argv[argv.index("--min-mean") + 1]) if "--min-mean" in argv else 20.0
        r = frame_check(argv[2], mm)
    print(json.dumps(r, indent=1))
    return 0 if r["verdict"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
