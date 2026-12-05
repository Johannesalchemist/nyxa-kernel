#!/usr/bin/env python3
"""compare_ab.py — Vergleichspaket Original (A) vs. optimiert (B) für unabhängige visuelle Bewertung.

Erzeugt in <out_dir>:
  side_by_side.mp4   A links | B rechts, beschriftet, gleicher Zeitcode
  wipe.mp4           animierte Trennlinie über dasselbe Bild (Detailvergleich)
  blind/X.mp4, blind/Y.mp4 + blind_key.json (Zuordnung getrennt, Bewertende sehen nur X/Y)
  report.json        technische QC beider Versionen, Kontinuitäts-/Stabilitätsmaße, Rechenaufwand
Objektive Maße sind KEIN Qualitätsurteil: die Abnahme erfolgt nur durch unabhängige Sichtung (Ari/Johannes).
  compare_ab.py <A.mp4> <B.mp4> <out_dir> [--b-cost-s 123]
"""
import json, os, random, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qc_media as q

def run(*c): subprocess.run(c, check=True)

def temporal_stats(p):
    """Mittlere Bild-zu-Bild-Helligkeitsänderung (Flackern) und Luma-Mittel/Kontrast je Frame."""
    _, _, s = q.run(["ffmpeg", "-v", "info", "-i", p, "-vf", "signalstats,metadata=print", "-an", "-f", "null", "-"])
    y = [float(v) for v in re.findall(r"lavfi\.signalstats\.YAVG=([0-9.]+)", s)]
    lo = [float(v) for v in re.findall(r"lavfi\.signalstats\.YLOW=([0-9.]+)", s)]
    hi = [float(v) for v in re.findall(r"lavfi\.signalstats\.YHIGH=([0-9.]+)", s)]
    d = [abs(b - a) for a, b in zip(y, y[1:])]
    return {"luma_mean": round(sum(y) / len(y), 2), "flicker_mean_delta": round(sum(d) / len(d), 3),
            "flicker_max_delta": round(max(d), 2), "contrast_p10_p90": round(sum(h - l for h, l in zip(hi, lo)) / len(hi), 2)}

def main(a):
    A, B, out = a[1], a[2], a[3]
    cost = float(a[a.index("--b-cost-s") + 1]) if "--b-cost-s" in a else None
    os.makedirs(f"{out}/blind", exist_ok=True)
    lab = "drawtext=text='{t}':x=12:y=12:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5"
    run("ffmpeg", "-v", "error", "-y", "-i", A, "-i", B, "-filter_complex",
        f"[0:v]{lab.format(t='A Original')}[a];[1:v]{lab.format(t='B VFX')}[b];[a][b]hstack=inputs=2,scale=1920:-2[v]",
        "-map", "[v]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{out}/side_by_side.mp4")
    run("ffmpeg", "-v", "error", "-y", "-i", A, "-i", B, "-filter_complex",
        "[1:v][0:v]blend=all_expr='if(lt(X,W*(0.5+0.4*sin(T*0.8))),A,B)'[v]",
        "-map", "[v]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", f"{out}/wipe.mp4")
    flip = random.SystemRandom().random() < 0.5
    X, Y = (B, A) if flip else (A, B)
    for k, src in (("X", X), ("Y", Y)):  # Remux mit neutralen Metadaten + Zufallsnonce: Hash/ID verrät die Zuordnung nicht
        run("ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0", "-c", "copy", "-map_metadata", "-1",
            "-metadata", f"comment=blind-{k}-{os.urandom(8).hex()}", "-movflags", "+faststart", f"{out}/blind/{k}.mp4")
    json.dump({"X": "B" if flip else "A", "Y": "A" if flip else "B"}, open(f"{out}/blind_key.json", "w"))
    os.chmod(f"{out}/blind_key.json", 0o600)
    rep = {"A": {"qc": q.analyze(A, {"require_faststart": False}), "stats": temporal_stats(A)},
           "B": {"qc": q.analyze(B, {}), "stats": temporal_stats(B)}, "b_compute_seconds": cost,
           "acceptance": "PENDING_INDEPENDENT_VISUAL_REVIEW",
           "rubric": ["Lichtintegration (Feuer wirkt auf Figuren/Raum)", "Atmosphäre ohne Schleier/Detailverlust",
                      "Partikel folgen Kamera (keine schwimmenden Elemente)", "Farbe/Kontrast filmischer ohne Hauttonverfälschung",
                      "keine neuen Artefakte (Flackern, Banding, Kanten)", "Gesamteindruck: X oder Y besser? (blind)"]}
    for k in ("A", "B"):
        rep[k]["qc"] = {"verdict": rep[k]["qc"]["verdict"], "issues": [i["code"] for i in rep[k]["qc"]["issues"]],
                        "meta": {m: rep[k]["qc"]["meta"].get(m) for m in ("width", "height", "fps", "frames", "duration")}}
    json.dump(rep, open(f"{out}/report.json", "w"), indent=1)
    print(json.dumps(rep, indent=1))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
