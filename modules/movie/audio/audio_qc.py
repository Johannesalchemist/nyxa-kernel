#!/usr/bin/env python3
"""audio_qc.py — Sound-QC, Mastering-Profile und Dialogverständlichkeit (Movie Factory). numpy + ffmpeg.

  audio_qc.py check <file> [--profile web|streaming|cinema|mobile|broadcast] [--intended-silence a-b,...]
        Clipping (True-Peak/Sample-Clip), unbeabsichtigte Stille, Pegelsprünge (Kurzzeitlautheit),
        integrierte Lautheit/LRA/True Peak gegen Profil → zeitcodegenauer Bericht mit Reparaturaufträgen.
  audio_qc.py sync <video_with_audio> --events t1,t2,...   (A/V-Versatz anhand bekannter Ereignisse)
  audio_qc.py intelligibility <dialog_stem> <mix_or_background>
        Dialog-zu-Rest-Abstand im Sprachband nach Wiedergabesimulation (Kopfhörer, Laptop/TV-Lautsprecher, Handy).
  audio_qc.py master <in> <out> --profile P   (zweistufiges loudnorm, linear, True-Peak-Limit)
"""
import json, os, re, subprocess, sys
import numpy as np

PROFILES = {  # Ziel-Lautheit (LUFS), Toleranz, True-Peak-Grenze (dBTP), LRA-Obergrenze
    "cinema":    {"I": -24.0, "tol": 2.0, "TP": -2.0, "LRA": 20},  # Heimkino/Festival-Datei (Dialog-Anker)
    "broadcast": {"I": -23.0, "tol": 1.0, "TP": -1.0, "LRA": 15},  # EBU R128
    "streaming": {"I": -16.0, "tol": 1.0, "TP": -1.0, "LRA": 12},  # Plattform-typisch
    "web":       {"I": -14.0, "tol": 1.0, "TP": -1.0, "LRA": 10},  # YouTube/Social-Normalisierung
    "mobile":    {"I": -14.0, "tol": 1.0, "TP": -1.0, "LRA": 8},   # kleine Lautsprecher, wenig Dynamik
}
SR = 48000

def tc(t, fps=24):
    h, r = divmod(t, 3600); m, s = divmod(r, 60); f = int(round((s - int(s)) * fps))
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}:{min(f, fps - 1):02d}"

def pcm(path, ch=2, filt=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn"] + (["-af", filt] if filt else []) + \
          ["-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"]
    b = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, ch)

def ebur128(path):
    err = subprocess.run(["ffmpeg", "-nostats", "-v", "verbose", "-i", path, "-vn", "-af", "ebur128=peak=true:framelog=verbose",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [(float(t), float(m)) for t, m in re.findall(r"t:\s*([0-9.]+)\s+TARGET.*?M:\s*(-?[0-9.]+)", err.replace("-inf", "-120"))]
    summ = err[err.rfind("Summary:"):]
    g = lambda k: float(re.search(k + r":\s*(-?[0-9.]+|-inf)", summ).group(1).replace("-inf", "-120")) if re.search(k + r":\s*(-?[0-9.]+|-inf)", summ) else None
    return {"I": g("I"), "LRA": g("LRA"), "TP": g("Peak")}, st

def check(path, profile="web", intended_silence=(), fps=24):
    x = pcm(path)
    dur = len(x) / SR
    issues = []
    # Clipping: Läufe von >=3 Samples an/über 0.999
    a = np.abs(x).max(axis=1)
    clip = a >= 0.999
    if clip.any():
        idx = np.flatnonzero(np.diff(np.r_[0, clip.astype(int), 0]))
        for s, e in zip(idx[::2], idx[1::2]):
            if e - s >= 3:
                issues.append({"code": "CLIPPING", "tc": tc(s / SR, fps), "t": round(s / SR, 3), "dur_ms": round((e - s) / SR * 1000, 1),
                               "repair": "Gain-Staging vor Limiter korrigieren; betroffenes Segment neu mischen, nicht neu generieren"})
    # Stille: RMS in 50-ms-Fenstern < -60 dBFS über >= 0.5 s
    win = SR // 20
    n = len(a) // win
    rms = np.sqrt((x[: n * win] ** 2).mean(axis=1).reshape(n, win).mean(axis=1)) + 1e-12
    db = 20 * np.log10(rms)
    quiet = db < -60
    idx = np.flatnonzero(np.diff(np.r_[0, quiet.astype(int), 0]))
    for s, e in zip(idx[::2], idx[1::2]):
        t0, t1 = s * 0.05, e * 0.05
        if t1 - t0 >= 0.5 and not any(t0 >= i0 - 0.1 and t1 <= i1 + 0.1 for i0, i1 in intended_silence):
            issues.append({"code": "UNINTENDED_SILENCE", "tc": tc(t0, fps), "t": round(t0, 2), "dur_s": round(t1 - t0, 2),
                           "repair": "Atmo/Raumton-Bett unterlegen oder Lücke als beabsichtigt deklarieren"})
    # Lautheit + Pegelsprünge (Momentanlautheit M, 400 ms, 100-ms-Raster)
    summ, st = ebur128(path)
    s_vals = [(t, s) for t, s in st if s > -70]
    for (t0, s0), (t1, s1) in zip(s_vals, s_vals[1:]):
        if abs(s1 - s0) > 4.0 and t1 - t0 <= 0.15:
            issues.append({"code": "LEVEL_JUMP", "tc": tc(t1, fps), "t": round(t1, 2), "delta_db": round(s1 - s0, 1),
                           "repair": "Übergang mit Crossfade/Automation glätten (Segment-Reparatur)"})
    p = PROFILES[profile]
    if summ["I"] is not None and summ["I"] > -70 and abs(summ["I"] - p["I"]) > p["tol"]:
        issues.append({"code": "LOUDNESS_OFF_TARGET", "measured": summ["I"], "target": p["I"],
                       "repair": f"audio_qc.py master --profile {profile}"})
    if summ["TP"] is not None and summ["TP"] > p["TP"]:
        issues.append({"code": "TRUE_PEAK_OVER", "measured": summ["TP"], "limit": p["TP"], "repair": f"master --profile {profile}"})
    if summ["LRA"] is not None and summ["LRA"] > p["LRA"]:
        issues.append({"code": "LRA_TOO_WIDE", "measured": summ["LRA"], "limit": p["LRA"], "repair": "Dynamik für Zielmedium komprimieren"})
    # Dedupe Level-Jumps innerhalb 1 s
    out, last = [], {}
    for i in issues:
        k = i["code"]
        if k == "LEVEL_JUMP" and k in last and i["t"] - last[k] < 1.0:
            continue
        last[k] = i.get("t", 0); out.append(i)
    return {"file": path, "profile": profile, "duration_s": round(dur, 3), "loudness": summ,
            "verdict": "FAIL" if out else "PASS", "issues": out}

def sync(path, events, fps=24, tol_ms=45):
    """Bekannte Bildereignisse (Sek.) gegen Audio-Transienten: Versatz je Ereignis und Median."""
    x = pcm(path, 1)[:, 0]
    env = np.abs(x)
    hop = SR // 1000
    e = env[: len(env) // hop * hop].reshape(-1, hop).max(axis=1)  # 1-ms-Hüllkurve
    offs = []
    for t in events:
        lo, hi = int((t - 0.2) * 1000), int((t + 0.2) * 1000)
        seg = e[max(lo, 0):hi]
        if not len(seg):
            continue
        on = np.flatnonzero(seg > 0.5 * seg.max())
        offs.append((max(lo, 0) + on[0]) - t * 1000 if len(on) else None)
    good = [o for o in offs if o is not None]
    med = float(np.median(good)) if good else None
    bad = med is None or abs(med) > tol_ms
    return {"offsets_ms": offs, "median_ms": med, "tolerance_ms": tol_ms, "verdict": "FAIL" if bad else "PASS",
            "repair": None if not bad else f"Audio um {-(med or 0):.0f} ms verschieben (adelay/atrim), kein Neu-Rendering"}

DEVICES = {  # Wiedergabesimulation: Bandbegrenzung + Raum/Lautsprecher-Näherung
    "headphones": "highpass=f=20,lowpass=f=18000",
    "speakers":   "highpass=f=80,lowpass=f=14000,aecho=0.6:0.3:18:0.25",
    "mobile":     "highpass=f=350,lowpass=f=7000,acompressor=threshold=-20dB:ratio=3",
}

def band_rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)

def intelligibility(dialog, rest, min_db=10.0):
    """Sprachband-Abstand (1–4 kHz, Konsonanten) Dialog vs. Rest je Gerät. ≥10 dB gilt als gut verständlich (Faustregel)."""
    res = {}
    for dev, f in DEVICES.items():
        d = pcm(dialog, 1, f + ",highpass=f=1000,lowpass=f=4000")[:, 0]
        r = pcm(rest, 1, f + ",highpass=f=1000,lowpass=f=4000")[:, 0]
        n = min(len(d), len(r)); win = SR // 2
        k = n // win
        if k == 0:
            continue
        dr = np.sqrt((d[: k * win] ** 2).reshape(k, win).mean(1)) + 1e-9
        rr = np.sqrt((r[: k * win] ** 2).reshape(k, win).mean(1)) + 1e-9
        active = dr > dr.max() * 0.1  # nur Fenster mit Sprache
        snr = 20 * np.log10(dr[active] / rr[active]) if active.any() else np.array([0.0])
        worst = int(np.flatnonzero(active)[np.argmin(snr)]) if active.any() else 0
        res[dev] = {"median_db": round(float(np.median(snr)), 1), "min_db": round(float(snr.min()), 1),
                    "worst_tc": tc(worst * 0.5), "ok": bool(np.percentile(snr, 10) >= min_db)}
    fail = [d for d, v in res.items() if not v["ok"]]
    return {"devices": res, "verdict": "FAIL" if fail else "PASS", "failing": fail,
            "repair": None if not fail else "Dialog im Bereich 1–4 kHz anheben oder Musik/Atmo dort per Sidechain absenken (nur betroffene Abschnitte)"}

def master(src, dst, profile):
    p = PROFILES[profile]
    a = f"loudnorm=I={p['I']}:TP={p['TP']}:LRA={p['LRA']}"
    m = subprocess.run(["ffmpeg", "-v", "info", "-i", src, "-vn", "-af", a + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    j = json.loads(m[m.rfind("{"): m.rfind("}") + 1])
    a2 = (a + f":measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
          f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    # Pass 2: linear normalisieren, dann True-Peak-sicher begrenzen (4x Oversampling-Näherung), Pass 3: Feinkorrektur
    lim = 10 ** ((p["TP"] - 1.0) / 20)
    chain = (a2 + f",aformat=channel_layouts=stereo,aresample=192000,alimiter=limit={lim:.4f}:level=false:attack=1:release=50,"
             "aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-af", chain, dst], check=True)
    # Feinkorrektur iterativ: Limiter frisst bei impulsreichem Material (Knistern) Pegel → Gain kumulativ nachführen
    base = dst + ".base.wav"; os.replace(dst, base); gain = 0.0
    for _ in range(5):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base, "-af",
                        f"volume={gain:.2f}dB,aformat=channel_layouts=stereo,aresample=192000,alimiter=limit={lim:.4f}:level=false:attack=1:release=50,aresample=48000,"
                        "aformat=sample_rates=48000:channel_layouts=stereo", dst], check=True)
        summ, _ = ebur128(dst)
        if summ["I"] is None or abs(summ["I"] - p["I"]) <= p["tol"] * 0.4:
            break
        gain += p["I"] - summ["I"]
    os.remove(base)
    return {"profile": profile, "input": j, "output": ebur128(dst)[0]}

def main(a):
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[1] == "check":
        sil = [tuple(map(float, s.split("-"))) for s in opt("--intended-silence", "").split(",") if s]
        r = check(a[2], opt("--profile", "web"), sil)
    elif a[1] == "sync":
        r = sync(a[2], [float(v) for v in opt("--events").split(",")])
    elif a[1] == "intelligibility":
        r = intelligibility(a[2], a[3])
    elif a[1] == "master":
        r = master(a[2], a[3], opt("--profile", "web")); r["verdict"] = "PASS"
    else:
        print(__doc__); return 2
    print(json.dumps(r, indent=1))
    return 0 if r.get("verdict") == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
