#!/usr/bin/env python3
"""short_factory.py — wiederverwendbarer Social-Short-Workflow (MF-01) der Movie Factory.

Eine Spezifikation (specs/<figur>.json) beschreibt Quellen, Zeitleiste, Texte je Sprache und Lizenzangaben.
Die Fabrik erzeugt daraus je Sprache ein 9:16-MP4 (H.264/AAC, faststart) und prüft es mit den vorhandenen Werkzeugen:
  1. stage   Quellen unter ORIGINALNAMEN nach <out>/sources/ kopieren, sha256 festhalten (Quellen werden nie verändert)
  2. video   Zeitleiste mit echter Bewegung (zoompan) und weichen Überblendungen (xfade) -> base_video.mp4 (ohne Text)
  3. audio   Originalstimme + prozedurale Klangfläche (Ducking) -> ../audio/audio_qc.py master (Profil aus der Spec)
  4. render  je Sprache ASS-Untertitel/Karten einbrennen, mit Ton muxen
  5. qc      ../qc/qc_media.py video + ../audio/audio_qc.py check; jede Datei wird vollständig dekodiert
  6. register ../media-bridge/media_register.py (Registry per MEDIA_REGISTRY; Standard hier: <out>/media-registry.jsonl)
  7. manifest <out>/manifest.json: Quellen (sha256, Herkunft, Lizenz), Befehle, Kosten, QC-Ergebnisse
Neue Figur (Ayesha, Seraphiel, Nora): nur eine neue Spec; Dateien behalten ihre Originalnamen (Ayesha-Dateien mit „Aisha"
im Namen gehören Ayesha und werden nicht umbenannt). Kein bezahlter Dienst, keine Veröffentlichung.
  short_factory.py <spec.json> <out_dir> [--lang en,de]
"""
import hashlib, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
MOVIE = os.path.dirname(HERE)
QC = os.path.join(MOVIE, "qc", "qc_media.py")
AQC = os.path.join(MOVIE, "audio", "audio_qc.py")
REG = os.path.join(MOVIE, "media-bridge", "media_register.py")
FONTDIR = "/usr/share/fonts/truetype/dejavu"


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise SystemExit(f"FAILED rc={p.returncode}: {' '.join(cmd)[:300]}\n{p.stderr[-1200:]}")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def probe_dur(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout)


def plan(spec):
    """Startzeiten der Zeitleiste (Überblendung xf verkürzt jeden Übergang) und Gesamtlänge."""
    xf, t, items = spec["xfade"], 0.0, []
    for i, it in enumerate(spec["timeline"]):
        dur = it["dur"] if it["type"] == "still" else it["out"] - it["in"]
        start = 0.0 if i == 0 else t - xf
        items.append(dict(it, dur=dur, start=round(start, 3)))
        t = start + dur
    return items, round(t, 3)


def stage(spec, out):
    os.makedirs(f"{out}/sources", exist_ok=True)
    staged, names = {}, set()
    for key, s in spec["sources"].items():
        name = os.path.basename(s["path"])           # Originalname bleibt erhalten
        if name in names:
            raise SystemExit(f"duplicate source filename {name}")
        names.add(name)
        dst = f"{out}/sources/{name}"
        if not os.path.exists(dst) or sha(dst) != sha(s["path"]):
            shutil.copyfile(s["path"], dst)
        staged[key] = {"file": dst, "original_name": name, "original_path": s["path"], "sha256": sha(dst),
                       "origin": s.get("origin"), "license": s.get("license")}
    return staged


def zoom(motion, n):
    return {"push_in": f"1+0.10*on/{n}", "pull_out": f"1.10-0.10*on/{n}", "push_in_slow": f"1+0.05*on/{n}"}[motion]


def base_video(spec, items, total, staged, out):
    W, H = spec["size"]; R = spec["fps"]; xf = spec["xfade"]
    cmd, flt = ["ffmpeg", "-v", "error", "-y"], []
    for i, it in enumerate(items):
        f = staged[it["src"]]["file"]; n = max(int(round(it["dur"] * R)), 1)
        z = f"z='{zoom(it['motion'], n)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={R}"
        if it["type"] == "still":
            cmd += ["-loop", "1", "-framerate", str(R), "-t", f"{it['dur']:.3f}", "-i", f]
            flt.append(f"[{i}:v]scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},zoompan={z},setsar=1,format=yuv420p[v{i}]")
        else:
            cmd += ["-ss", f"{it['in']:.3f}", "-t", f"{it['dur']:.3f}", "-i", f]
            flt.append(f"[{i}:v]fps={R},scale={int(W*1.5)}:{int(H*1.5)}:flags=lanczos,zoompan={z},setsar=1,format=yuv420p[v{i}]")
    cur = "v0"
    for i in range(1, len(items)):
        flt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={xf}:offset={items[i]['start']:.3f}[x{i}]")
        cur = f"x{i}"
    flt.append(f"[{cur}]eq=contrast=1.03:saturation=1.04,vignette=angle=PI/6,format=yuv420p[vout]")
    dst = f"{out}/base_video.mp4"
    run(cmd + ["-filter_complex", ";".join(flt), "-map", "[vout]", "-r", str(R), "-an", "-c:v", "libx264", "-crf", "17",
               "-preset", "medium", "-pix_fmt", "yuv420p", "-t", f"{total:.3f}", dst])
    return dst


def audio(spec, items, total, staged, out):
    v = spec["voice"]; vstart = next(i for i in items if i["id"] == v["after"])["start"]
    d = int(round(vstart * 1000)); m = spec["music"]
    g0, g1 = 10 ** (m['bed_db'] / 20), 10 ** (m['swell_db'] / 20)   # Bett unter der Stimme, Anschwellen nach ihrem Ende
    sw0 = vstart + (v['out'] - v['in']) - 0.3
    pad = ("aevalsrc='(0.5*sin(2*PI*110*t)+0.3*sin(2*PI*164.81*t)+0.2*sin(2*PI*220.5*t))*(0.65+0.35*sin(2*PI*0.18*t))"
           "|(0.5*sin(2*PI*110.4*t)+0.3*sin(2*PI*165.1*t)+0.2*sin(2*PI*219.7*t))*(0.65+0.35*sin(2*PI*0.21*t))'"
           f":s=48000:d={total:.3f}")
    flt = (f"[0:a]aresample=48000,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={d}|{d},asplit=2[v1][v2];"
           f"[1:a]volume='{g0}+({g1}-{g0})*clip((t-{sw0:.3f})/{m['swell_s']},0,1)':eval=frame,afade=t=in:d=1.5,afade=t=out:st={total-m['fade_out_s']:.3f}:d={m['fade_out_s']},aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[m];"
           f"[v2]apad=whole_dur={total:.3f},aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[key];[m][key]sidechaincompress=threshold={m.get('duck_threshold', 0.03)}:ratio={m.get('duck_ratio', 6)}:attack=30:release={m.get('duck_release_ms', 500)}[md];"
           f"[v1][md]amix=inputs=2:normalize=0:duration=longest,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[mix]")
    raw, mas = f"{out}/mix_raw.wav", f"{out}/mix_master.wav"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{v['in']:.3f}", "-t", f"{v['out']-v['in']:.3f}", "-i", staged[v["src"]]["file"],
         "-f", "lavfi", "-i", pad, "-filter_complex", flt, "-map", "[mix]", "-c:a", "pcm_s16le", "-ar", "48000", raw])
    rep = json.loads(run(["python3", AQC, "master", raw, mas, "--profile", spec["audio_profile"]]).stdout)
    return mas, rep


def ts(t):
    cs = int(round(t * 100)); h, r = divmod(cs, 360000); m, r = divmod(r, 6000); s, c = divmod(r, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def ass(spec, lang, items, total, out):
    W, H = spec["size"]; c = spec["cards"][lang]
    head = next(i for i in items if i["type"] == "clip"); off = head["start"]; end = items[-1]
    esc = lambda s: s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")
    lines = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n",
             "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,"
             "StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
             "Style: Sub,DejaVu Sans,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,80,80,380,1",
             "Style: Title,DejaVu Sans,128,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,5,2,2,60,60,620,1",
             "Style: TitleSub,DejaVu Sans,58,&H00E6F0FF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,3,0,1,3,1,2,60,60,520,1",
             "Style: End,DejaVu Sans,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,2,60,60,560,1",
             "Style: Credit,DejaVu Sans,44,&H00E6F0FF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,6,0,1,3,1,2,60,60,470,1",
             "\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
    ev = lambda a, b, st, tx, fad="\\fad(350,350)": f"Dialogue: 0,{ts(a)},{ts(b)},{st},,0,0,0,,{{{fad}}}{esc(tx)}"
    lines += [ev(0.30, off - 0.10, "Title", c["title"]), ev(0.55, off - 0.10, "TitleSub", c["subtitle"])]
    for a, b, tx in spec["subs"][lang]:
        lines.append(ev(off + a, off + b, "Sub", tx, "\\fad(120,120)"))
    lines += [ev(end["start"] + 0.35, total - 0.15, "End", c["end"]), ev(end["start"] + 0.65, total - 0.15, "Credit", c["credit"])]
    path = f"{out}/subs_{lang}.ass"
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return path


def render(spec, lang, base, wav, out, items, total):
    ass(spec, lang, items, total, out)
    dst = f"{out}/{spec['id']}_{lang}_9x16.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", "base_video.mp4", "-i", "mix_master.wav",
         "-vf", f"ass=subs_{lang}.ass:fontsdir={FONTDIR}", "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(spec["fps"]),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", os.path.basename(dst)], cwd=out)
    return dst


def qc(spec, path, total):
    W, H = spec["size"]
    qs = {"expect": {"width": W, "height": H, "codec": "h264", "pix_fmt": "yuv420p", "fps": spec["fps"], "duration": round(total, 3)},
          "intended_black": [], "intended_freeze": []}
    sp = path + ".qcspec.json"; json.dump(qs, open(sp, "w"))
    v = subprocess.run(["python3", QC, "video", path, "--spec", sp], capture_output=True, text=True)
    a = subprocess.run(["python3", AQC, "check", path, "--profile", spec["audio_profile"]], capture_output=True, text=True)
    pj = lambda s: json.loads(s) if s.strip().startswith("{") else {"raw": s[-400:]}
    return {"video_qc": pj(v.stdout), "video_rc": v.returncode, "audio_qc": pj(a.stdout), "audio_rc": a.returncode}


def main(a):
    if len(a) < 3:
        print(__doc__); return 2
    spec = json.load(open(a[1])); out = os.path.abspath(a[2]); os.makedirs(out, exist_ok=True)
    langs = a[a.index("--lang") + 1].split(",") if "--lang" in a else list(spec["cards"])
    t0 = time.time()
    items, total = plan(spec)
    if not 20.0 <= total <= 26.0:
        raise SystemExit(f"duration {total}s outside 20-26s")
    staged = stage(spec, out)
    base = base_video(spec, items, total, staged, out)
    wav, arep = audio(spec, items, total, staged, out)
    results, files = {}, {}
    env = dict(os.environ, MEDIA_REGISTRY=os.environ.get("MEDIA_REGISTRY", f"{out}/media-registry.jsonl"))
    for lang in langs:
        f = render(spec, lang, base, wav, out, items, total); files[lang] = f
        results[lang] = qc(spec, f, total)
        reg = subprocess.run(["python3", REG, "add", f, "--name", f"{spec['id']}_{lang}", "--kind", "social_short",
                              "--scene", spec["character"], "--provenance", f"short_factory.py {os.path.basename(a[1])}",
                              "--canon", "candidate"], capture_output=True, text=True, env=env)
        results[lang]["registered"] = reg.returncode == 0
    man = {"id": spec["id"], "character": spec["character"], "concept": spec["concept"], "duration_s": total,
           "timeline": [{"id": i["id"], "type": i["type"], "start_s": i["start"], "dur_s": round(i["dur"], 3),
                         "motion": i["motion"], "source": i["src"]} for i in items],
           "sources": staged, "audio": {"music": spec["music"], "voice": spec["voice"], "master": arep},
           "subs_timing_note": spec.get("subs_timing_note"), "audio_note": spec.get("audio_note"),
           "outputs": {l: {"file": os.path.basename(p), "sha256": sha(p), "bytes": os.path.getsize(p)} for l, p in files.items()},
           "qc": results, "cost_eur": {"paid_generation": 0, "expected": spec.get("expected_cost_eur", 0),
                                        "note": "local ffmpeg only; original HeyGen credits for the 2026-11-12 intro are not recorded here"},
           "render_seconds": round(time.time() - t0, 1), "published": False}
    json.dump(man, open(f"{out}/manifest.json", "w"), indent=1, ensure_ascii=False)
    ok = all(r["video_rc"] == 0 and r["audio_rc"] == 0 for r in results.values())
    print(json.dumps({"verdict": "PASS" if ok else "FAIL", "duration_s": total, "outputs": man["outputs"],
                      "qc": {l: [r["video_qc"].get("verdict"), r["audio_qc"].get("verdict")] for l, r in results.items()}}, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
