#!/usr/bin/env python3
"""enhance_plate.py — VFX/Compositing-Verbesserung eines vorhandenen (KI-generierten) Plates. CPU, numpy + ffmpeg.

Verfahren (jede Stufe einzeln abschaltbar über --off name,name für Ablationen):
  track   2D-Kameratracking (Ähnlichkeit: Zoom + Verschiebung) per Grobsuche auf verkleinerten Frames.
          Alle eingefügten Elemente werden mit der gemessenen Kamerabewegung mitgeführt (perspektivische Integration).
  firelight  Lichtwechselwirkung: Intensität aus dem gemessenen Flackern des Feuers IM Plate (getrackte Region),
          Abfall mit Entfernung, multipliziert mit der Plate-Farbe (Albedo-Näherung → dunkle Kleidung reflektiert weniger,
          Verdeckung/Schatten des Plates bleiben erhalten, da nur vorhandene Oberflächen aufgehellt werden).
  haze    Atmosphäre: niederfrequenter, langsam driftender Dunst, an Helligkeit des Plates gekoppelt (sichtbar im Licht).
  dust    Staubpartikel mit Tiefe/Parallaxe (nahe Partikel skalieren stärker mit dem Kamerazoom), nur im Licht sichtbar,
          Bewegungsunschärfe durch Subframe-Akkumulation.
  bloom   Lichthof um Spitzlichter (Feuer, Fenster).
  grade   Farbkorrektur: sanfte S-Kurve, Split-Toning (kühle Schatten, warme Lichter), Filmkorn.
Nutzung: enhance_plate.py <in.mp4> <out.mp4> [--off stage,...] [--strength 1.0] [--report report.json]
"""
import json, subprocess, sys, time
import numpy as np

def probe(p):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,r_frame_rate", "-of", "json", p], capture_output=True, text=True).stdout)["streams"][0]
    n, d = o["r_frame_rate"].split("/")
    return o["width"], o["height"], int(n) / int(d), o["r_frame_rate"]

def frames(p, w, h):
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = pr.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    pr.wait()

def down(img, k):
    h, w = img.shape[:2]
    return img[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, *img.shape[2:]).mean(axis=(1, 3))

def up(a, k, h, w):
    u = np.repeat(np.repeat(a, k, 0), k, 1)
    return np.pad(u, [(0, max(0, h - u.shape[0])), (0, max(0, w - u.shape[1]))] + [(0, 0)] * (u.ndim - 2), mode="edge")[:h, :w]

def box_blur(a, r):
    """separabler Boxblur via kumulativer Summen (2 Durchgänge ≈ Gauß)."""
    for _ in range(2):
        for ax in (0, 1):
            c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax)
            a = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return a

def warp_similarity(img, s, tx, ty):
    """Bild um Bildmitte skalieren (s) und verschieben (tx,ty in Pixeln dieses Bildes), bilinear."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = ((xx - w / 2 - tx) / s + w / 2).clip(0, w - 1.001)
    sy = ((yy - h / 2 - ty) / s + h / 2).clip(0, h - 1.001)
    x0, y0 = sx.astype(int), sy.astype(int); fx, fy = sx - x0, sy - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)

def track(prev_small, cur_small, s0, t0):
    """Inkrementelle Ähnlichkeitssuche relativ zum Referenzframe (Grobgitter, dann fein)."""
    best = (1e18, s0, t0[0], t0[1])
    for ds in (-0.008, -0.004, -0.002, 0, 0.002, 0.004, 0.008):
        for dx in (-1, -0.5, -0.2, 0, 0.2, 0.5, 1):
            for dy in (-1, -0.5, -0.2, 0, 0.2, 0.5, 1):
                s, tx, ty = s0 + ds, t0[0] + dx, t0[1] + dy
                ref = warp_similarity(prev_small, s, tx, ty)
                m = 8
                e = np.mean((ref[m:-m, m:-m] - cur_small[m:-m, m:-m]) ** 2)
                if e < best[0]:
                    best = (e, s, tx, ty)
    return best[1], (best[2], best[3]), best[0]

def main(a):
    src, dst = a[1], a[2]
    off = set(a[a.index("--off") + 1].split(",")) if "--off" in a else set()
    k = float(a[a.index("--strength") + 1]) if "--strength" in a else 1.0
    rep_path = a[a.index("--report") + 1] if "--report" in a else None
    w, h, fps, rate = probe(src)
    rng = np.random.default_rng(11)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", rate,
                            "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?", "-c:a", "copy", "-c:v", "libx264", "-preset", "slow",
                            "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst], stdin=subprocess.PIPE)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    S = 4  # Tracking-Auflösung 1/4
    ref_small = None; s_cum, t_cum = 1.0, (0.0, 0.0)
    fire_xy, fire_box, fire_hist = None, None, []
    # Staub: x,y in Referenzbildkoordinaten, Tiefe 0..1 (1 = nah), Geschwindigkeit
    N = 260
    P = np.stack([rng.uniform(0, w, N), rng.uniform(0, h, N), rng.uniform(0, 1, N)], 1).astype(np.float32)
    V = np.stack([rng.normal(0.25, 0.25, N), rng.normal(-0.15, 0.2, N)], 1).astype(np.float32)
    haze_seed = box_blur(rng.random((h // 16 + 8, w // 16 + 8)).astype(np.float32), 3)
    log = {"track": [], "fire": []}
    t0 = time.time(); i = 0
    for fr in frames(src, w, h):
        img = fr.astype(np.float32) / 255.0
        lum = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        small = down(lum, S)
        if ref_small is None:
            ref_small = small
            # Feuer automatisch finden: hell, rot>grün>blau, gesättigt, untere Bildhälfte
            fire = (img[..., 0] > 0.75) & (img[..., 0] - img[..., 2] > 0.35) & (yy > h * 0.45)
            if fire.sum() > 50 and "firelight" not in off:
                fire_xy = (float(xx[fire].mean()), float(yy[fire].mean()))
                fy, fx = np.where(fire)
                fire_box = (int(fx.min()), int(fy.min()), int(fx.max()) + 1, int(fy.max()) + 1)
        elif "track" not in off:
            s_cum, t_cum, err = track(ref_small, small, s_cum, t_cum)
        log["track"].append([round(s_cum, 4), round(t_cum[0] * S, 1), round(t_cum[1] * S, 1)])
        sF, txF, tyF = s_cum, t_cum[0] * S, t_cum[1] * S
        proj = lambda x, y, d=0.0: ((x - w / 2) * sF ** (1 + d) + w / 2 + txF, (y - h / 2) * sF ** (1 + d) + h / 2 + tyF)
        out = img.copy()
        # Feuerlicht
        if fire_xy is not None:
            x0, y0, x1, y1 = fire_box
            cx0, cy0 = proj(x0, y0); cx1, cy1 = proj(x1, y1)
            reg = lum[int(max(cy0, 0)):int(min(cy1, h)), int(max(cx0, 0)):int(min(cx1, w))]
            fl = float(reg.mean()) if reg.size else 0.0
            fire_hist.append(fl)
            base = np.mean(fire_hist[-48:])
            flick = np.clip(1.0 + 3.0 * (fl - base), 0.6, 1.6)
            log["fire"].append(round(fl, 4))
            fx_, fy_ = proj(*fire_xy)
            d2 = ((xx - fx_) ** 2 + (yy - fy_) ** 2) / (0.45 * w * sF) ** 2
            fall = np.exp(-d2)[..., None]
            warm = np.array([1.0, 0.55, 0.22], np.float32)
            out += k * 0.22 * flick * fall * img * warm
        # Dunst
        if "haze" not in off:
            hz = haze_seed[(np.arange(h) // 16 + int(i * 0.05)) % haze_seed.shape[0]][:, (np.arange(w) // 16 + int(i * 0.08)) % haze_seed.shape[1]]
            hz = (hz - hz.mean()) / (hz.std() + 1e-6)
            light = box_blur(down(lum, 8), 6)
            light = up(light, 8, h, w)
            out += k * 0.035 * (0.6 + 0.4 * hz)[..., None] * (light ** 1.5)[..., None] * np.array([1.0, 0.93, 0.82], np.float32)
        # Staub mit Parallaxe + Bewegungsunschärfe
        if "dust" not in off:
            acc = np.zeros((h, w), np.float32)
            for sub in (0.0, 0.33, 0.66):
                Pp = P[:, :2] + V * (i + sub)
                Pp[:, 0] %= w; Pp[:, 1] %= h
                px, py = proj(Pp[:, 0], Pp[:, 1], P[:, 2] * 0.8)
                ok = (px >= 1) & (px < w - 1) & (py >= 1) & (py < h - 1)
                ix, iy = px[ok].astype(int), py[ok].astype(int)
                np.add.at(acc, (iy, ix), (0.4 + P[ok, 2]) / 3)
            acc = box_blur(acc, 1)
            out += k * 1.6 * (acc * np.clip(lum - 0.35, 0, 1) * 2.5)[..., None] * np.array([1.0, 0.95, 0.85], np.float32)
        # Bloom
        if "bloom" not in off:
            hi = np.clip(out - 0.82, 0, None)
            b = box_blur(down(hi, 4), 5)
            b = up(b, 4, h, w)
            out += k * 0.6 * b
        # Grade + Korn
        if "grade" not in off:
            o = np.clip(out, 0, 1.5)
            o = o / (1 + 0.25 * o)  # weiche Schulter
            o = o / o.max() if o.max() > 1 else o
            l = o @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            o += k * ((1 - l)[..., None] * np.array([-0.012, 0.0, 0.018]) + l[..., None] * np.array([0.02, 0.006, -0.018]))
            o = 0.5 + (o - 0.5) * (1 + 0.06 * k)
            o += k * rng.normal(0, 0.012, (h, w, 1)).astype(np.float32)
            out = o
        enc.stdin.write((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
        i += 1
    enc.stdin.close(); enc.wait()
    rep = {"input": src, "output": dst, "frames": i, "seconds": round(time.time() - t0, 1), "off": sorted(off), "strength": k,
           "fire_xy": fire_xy, "track_final": log["track"][-1] if log["track"] else None,
           "fire_flicker_range": [min(log["fire"]), max(log["fire"])] if log["fire"] else None}
    if rep_path:
        json.dump({**rep, "track": log["track"], "fire": log["fire"]}, open(rep_path, "w"))
    print(json.dumps(rep))
    return 0 if enc.returncode == 0 else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
