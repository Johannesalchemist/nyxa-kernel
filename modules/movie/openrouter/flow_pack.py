#!/usr/bin/env python3
"""Google-Flow-Uebergabe fuer die Movie Factory (Entwicklungsstand, ohne Netz, ohne Konto, ohne Kosten).

Zwei Schritte, beide lokal:
  pack    shots.json -> flow_pack.json + flow_pack.md   (Prompts zum Einfuegen in Flow, Johannes erzeugt die Clips selbst)
  verify  flow_pack.json + Ordner mit gelieferten Clips -> delivery.json (ffprobe-Pruefung, sha256, Spec-Fragment)

Flow wird NICHT automatisiert: kein Login, keine Browser-Steuerung, keine Credits aus diesem Skript. Die Clips entstehen im
Konto des Eigentuemers; Lizenz/Nutzungsbedingungen bleiben UNVERIFIED, bis sie geprueft sind.
Laengen laut Google-Support-Seite zu Flow: 4, 6, 8 oder 10 s (Veo 3.1, 16:9 und 9:16); vor dem Einsatz dort gegenpruefen.
"""
import argparse, hashlib, json, os, subprocess, sys

ALLOWED_SECONDS = (4, 6, 8, 10)
TARGET_MIN, TARGET_MAX = 20.0, 26.0  # wie WORKFLOW.md der Factory (Kurzfilm 20-26 s)
LICENSE = "UNVERIFIED: Google Flow (Veo) output under the owner's account/plan terms; commercial-use terms not re-checked"
DUR_TOL, ASPECT, XFADE = 0.35, 9 / 16, 0.6  # XFADE wie specs/meet-sophia.json


class PackError(Exception):
    pass


def make_pack(shots, title):
    if not isinstance(shots, list) or not shots:
        raise PackError("shots leer")
    seen, total, out = set(), 0.0, []
    for s in shots:
        sid, prompt, sec = s.get("id"), s.get("prompt"), s.get("seconds")
        if not (isinstance(sid, str) and sid.replace("_", "").replace("-", "").isalnum()):
            raise PackError(f"ungueltige id: {sid!r}")
        if sid in seen:
            raise PackError(f"doppelte id: {sid}")
        if not (isinstance(prompt, str) and prompt.strip()):
            raise PackError(f"{sid}: prompt fehlt")
        if sec not in ALLOWED_SECONDS:
            raise PackError(f"{sid}: seconds muss {ALLOWED_SECONDS} sein")
        seen.add(sid); total += sec
        out.append({"id": sid, "prompt": prompt.strip(), "seconds": sec, "aspect": "9:16", "file": f"{sid}.mp4"})
    final = round(total - XFADE * (len(out) - 1), 3)  # Ueberblendungen verkuerzen die Gesamtlaenge
    if not (TARGET_MIN <= final <= TARGET_MAX):
        raise PackError(f"Gesamtlaenge nach Ueberblendung {final}s ausserhalb {TARGET_MIN}-{TARGET_MAX}s")
    return {"title": title, "model_hint": "Veo 3.1 in Flow (Qualitaet/Fast waehlt der Eigentuemer; Credits siehe Flow-Kontoseite)",
            "owner_action_required": True, "paid_or_credit_use": True, "total_seconds": total, "final_seconds_after_xfade": final, "shots": out}


def render_md(pack):
    L = [f"# Flow-Paket: {pack['title']}", "",
         "Von Johannes in Google Flow zu erzeugen (verbraucht Flow-Credits seines Kontos). Format 9:16.",
         "Jeden Clip als `<id>.mp4` in einen Ordner legen; danach `flow_pack.py verify`.", ""]
    for i, s in enumerate(pack["shots"], 1):
        L += [f"## {i}. {s['id']} ({s['seconds']} s, 9:16) -> `{s['file']}`", "", s["prompt"], ""]
    return "\n".join(L)


def ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,codec_name:format=duration",
                        "-of", "json", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise PackError(f"ffprobe fehlgeschlagen: {os.path.basename(path)}")
    j = json.loads(r.stdout)
    st = (j.get("streams") or [{}])[0]
    return {"width": st.get("width"), "height": st.get("height"), "codec": st.get("codec_name"), "duration": float(j["format"]["duration"])}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify(pack, folder, probe=ffprobe):
    res, ok = [], True
    for s in pack["shots"]:
        p = os.path.join(folder, s["file"]); r = {"id": s["id"], "file": s["file"], "ok": False}
        if not os.path.isfile(p):
            r["problem"] = "Datei fehlt"
        else:
            m = probe(p); r.update(m); r["sha256"] = sha(p); probs = []
            if abs(m["duration"] - s["seconds"]) > DUR_TOL:
                probs.append(f"Dauer {m['duration']:.2f}s statt {s['seconds']}s")
            if not m["width"] or abs(m["width"] / m["height"] - ASPECT) > 0.01:
                probs.append(f"Format {m['width']}x{m['height']} nicht 9:16")
            r["ok"] = not probs
            if probs:
                r["problem"] = "; ".join(probs)
        ok &= r["ok"]; res.append(r)
    frag = None
    if ok:
        frag = {"sources": {s["id"]: {"path": os.path.abspath(os.path.join(folder, s["file"])),
                                      "origin": "Google Flow (manual generation by owner), prompt in flow_pack.json", "license": LICENSE}
                            for s in pack["shots"]},
                "timeline": [{"id": s["id"], "type": "clip", "src": s["id"], "in": 0.0, "out": float(s["seconds"]), "motion": "none"}
                             for s in pack["shots"]]}
    return {"all_ok": ok, "results": res, "spec_fragment": frag}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pack"); a.add_argument("shots"); a.add_argument("outdir"); a.add_argument("--title", default="untitled")
    b = sub.add_parser("verify"); b.add_argument("pack"); b.add_argument("folder"); b.add_argument("--out")
    ns = p.parse_args(argv)
    try:
        if ns.cmd == "pack":
            with open(ns.shots, encoding="utf-8") as f:
                pk = make_pack(json.load(f), ns.title)
            os.makedirs(ns.outdir, exist_ok=True)
            with open(os.path.join(ns.outdir, "flow_pack.json"), "w", encoding="utf-8") as f:
                json.dump(pk, f, ensure_ascii=False, indent=2)
            with open(os.path.join(ns.outdir, "flow_pack.md"), "w", encoding="utf-8") as f:
                f.write(render_md(pk))
            print(json.dumps({"written": ns.outdir, "shots": len(pk["shots"]), "total_seconds": pk["total_seconds"]}))
            return 0
        with open(ns.pack, encoding="utf-8") as f:
            res = verify(json.load(f), ns.folder)
        if ns.out:
            with open(ns.out, "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False, indent=2)
        print(json.dumps({"all_ok": res["all_ok"], "problems": [r for r in res["results"] if not r["ok"]]}, ensure_ascii=False))
        return 0 if res["all_ok"] else 1
    except PackError as e:
        print(f"ABGEBROCHEN: {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main())
