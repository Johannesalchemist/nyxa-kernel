#!/usr/bin/env python3
"""final_review.py — Final Quality Control eines zusammenhängenden Films (EDL aus Shots).

EDL (JSON): {"title": "...", "profile": "web", "fps": 24,
  "shots": [{"id": "S12", "file": "a.mp4", "intended_black": [[a,b]], "intended_silence": [[a,b]], "locked": true}, ...]}
Prüft je Shot: Bild (qc_media), Audio (audio_qc, falls Tonspur), danach über die Schnittfolge:
  Kontinuität an Schnitten (Sprung in Helligkeit/Farbtemperatur/Format), fps/Auflösung einheitlich.
Ausgabe: zeitcodegenauer Bericht (Film-Timecode) mit gezielten Reparaturaufträgen pro Segment.
"locked": freigegebene Szene → Reparaturen werden nur als VORSCHLAG mit Nutzennachweis-Pflicht erzeugt.
Das Ergebnis ersetzt NICHT die abschließende menschliche Gesamtsichtung; es markiert sie als PENDING.
  final_review.py <edl.json> <out_report.json>
"""
import json, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, "..", "audio"))
import qc_media as q
import audio_qc as aq

def has_audio(p):
    return "audio" in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", p],
                                     capture_output=True, text=True).stdout

def edge_color(p, which):
    """mittlere Farbe (R,G,B) der ersten bzw. letzten 3 Frames."""
    sel = "select=lt(n\\,3)" if which == "head" else "reverse,select=lt(n\\,3)"
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-vf", sel + ",scale=32:18", "-frames:v", "3", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True).stdout
    if not b:
        return None
    n = len(b) // 3
    return [sum(b[i::3]) / n for i in range(3)]

def main(a):
    edl = json.load(open(a[1])); fps = edl.get("fps", 24); prof = edl.get("profile", "web")
    t = 0.0; findings, shots = [], []
    base = None
    for s in edl["shots"]:
        r = q.analyze(s["file"], {"intended_black": s.get("intended_black", []), "intended_freeze": s.get("intended_freeze", []),
                                  "require_faststart": False})
        m = r["meta"] or {}
        dur = m.get("duration") or 0
        base = base or (m.get("width"), m.get("height"), m.get("fps"))
        if (m.get("width"), m.get("height"), m.get("fps")) != base:
            findings.append({"tc": aq.tc(t, fps), "shot": s["id"], "code": "FORMAT_MISMATCH", "detail": [m.get("width"), m.get("height"), m.get("fps")],
                             "repair": f"Shot {s['id']} auf {base} konformieren (scale/fps), keine Neugenerierung"})
        for i in r["issues"]:
            off = i["detail"][0] if isinstance(i.get("detail"), (list, tuple)) and i["detail"] and isinstance(i["detail"][0], (int, float)) else 0
            findings.append({"tc": aq.tc(t + off, fps), "shot": s["id"], "code": i["code"], "detail": i.get("detail"),
                             "repair": f"Segment in {s['id']} gezielt reparieren ({i['code']})"})
        if has_audio(s["file"]):
            ar = aq.check(s["file"], prof, [tuple(x) for x in s.get("intended_silence", [])], fps)
            for i in ar["issues"]:
                if i["code"] in ("LOUDNESS_OFF_TARGET", "TRUE_PEAK_OVER", "LRA_TOO_WIDE"):
                    continue  # Lautheit wird am Gesamtmaster bewertet
                findings.append({"tc": aq.tc(t + i.get("t", 0), fps), "shot": s["id"], "code": i["code"], "repair": i["repair"]})
        else:
            findings.append({"tc": aq.tc(t, fps), "shot": s["id"], "code": "NO_AUDIO", "repair": "Sound-Design-Plan für Shot anlegen (sound_design.py)"})
        shots.append({"id": s["id"], "start_tc": aq.tc(t, fps), "dur": dur, "head": edge_color(s["file"], "head"), "tail": edge_color(s["file"], "tail"),
                      "locked": bool(s.get("locked"))})
        t += dur
    for p, n in zip(shots, shots[1:]):
        if p["tail"] and n["head"]:
            dl = abs(sum(n["head"]) - sum(p["tail"])) / 3
            dtemp = abs((n["head"][0] - n["head"][2]) - (p["tail"][0] - p["tail"][2]))
            if dl > 45 or dtemp > 40:
                findings.append({"tc": n["start_tc"], "shot": f"{p['id']}→{n['id']}", "code": "CONTINUITY_JUMP",
                                 "detail": {"luma": round(dl, 1), "warm_cool": round(dtemp, 1)},
                                 "repair": f"Farbangleichung am Schnitt {p['id']}→{n['id']} (Grade-Match), bei Absicht als Stilbruch deklarieren"})
    locked = {s["id"] for s in shots if s["locked"]}
    for f in findings:
        if f["shot"] in locked:
            f["status"] = "VORSCHLAG_LOCKED"; f["requires"] = "A/B-Nachweis des Nutzens vor Änderung freigegebener Szene"
    rep = {"title": edl.get("title"), "duration_tc": aq.tc(t, fps), "shots": shots, "findings": findings,
           "automatic_verdict": "FAIL" if any(f.get("status") != "VORSCHLAG_LOCKED" for f in findings) else "PASS",
           "final_screening": "PENDING_HUMAN_FULL_VIEWING"}
    json.dump(rep, open(a[2], "w"), indent=1)
    print(json.dumps({"verdict": rep["automatic_verdict"], "findings": len(findings), "duration": rep["duration_tc"]}))
    return 0 if rep["automatic_verdict"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv))
