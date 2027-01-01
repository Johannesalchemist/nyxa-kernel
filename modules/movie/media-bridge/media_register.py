#!/usr/bin/env python3
"""media_register.py — Registrierung von Medien für die NYXA Media Bridge.

Ein Eintrag pro Version: id, logischer Name, Version, Pfad, sha256, Größe, ffprobe-Metadaten,
Szene, Produktionsherkunft (provenance), Kanonstatus (canon: canonical | candidate |
technical_test | reference_unverified), Zeitstempel. Gleicher Name + neuer Hash => neue Version;
gleicher Hash => idempotent (kein Duplikat). Die Datei ist append-only JSONL, der Index wird
beim Lesen gebildet; Änderungen bestehender Einträge gibt es nicht (Versionierung statt Überschreiben).

  media_register.py add <file> [--name N] [--kind K] [--scene S] [--provenance P] [--canon C]
  media_register.py list
Registry: $MEDIA_REGISTRY (Default /home/jo/nyxa-archive/media-registry.jsonl)
"""
import hashlib, json, os, subprocess, sys, time, fcntl

REG = os.environ.get("MEDIA_REGISTRY", "/home/jo/nyxa-archive/media-registry.jsonl")
CANON = {"canonical", "candidate", "technical_test", "reference_unverified"}

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def probe(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt:format=duration,format_name",
                              "-of", "json", path], capture_output=True, text=True, timeout=60).stdout
        j = json.loads(out or "{}")
        v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
        a = any(s.get("codec_type") == "audio" for s in j.get("streams", []))
        return {"container": j.get("format", {}).get("format_name"),
                "duration": float(j.get("format", {}).get("duration") or 0) or None,
                "codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"),
                "fps": v.get("r_frame_rate"), "pix_fmt": v.get("pix_fmt"), "audio": a}
    except Exception as e:
        return {"probe_error": str(e)[:200]}

def load():
    if not os.path.exists(REG):
        return []
    with open(REG) as f:
        return [json.loads(l) for l in f if l.strip()]

def add(path, name=None, kind="media", scene="unassigned", provenance="unknown", canon="candidate"):
    if canon not in CANON:
        raise SystemExit(f"canon must be one of {sorted(CANON)}")
    path = os.path.abspath(path)
    digest = sha256(path)
    name = name or os.path.splitext(os.path.basename(path))[0]
    os.makedirs(os.path.dirname(REG), exist_ok=True)
    with open(REG, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        entries = [json.loads(l) for l in f if l.strip()]
        for e in entries:
            if e["sha256"] == digest:
                return e  # idempotent
        version = 1 + max([e["version"] for e in entries if e["name"] == name] or [0])
        e = {"id": digest[:16], "name": name, "version": version, "path": path,
             "sha256": digest, "bytes": os.path.getsize(path), "kind": kind, "scene": scene,
             "provenance": provenance, "canon": canon, "media": probe(path),
             "registered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        f.write(json.dumps(e, sort_keys=True) + "\n")
        return e

def main(a):
    if len(a) >= 3 and a[1] == "add":
        opt = lambda k, d: a[a.index(k) + 1] if k in a else d
        e = add(a[2], opt("--name", None), opt("--kind", "media"), opt("--scene", "unassigned"),
                opt("--provenance", "unknown"), opt("--canon", "candidate"))
        print(json.dumps(e, indent=1)); return 0
    if len(a) >= 2 and a[1] == "list":
        for e in load():
            print(e["id"], f'v{e["version"]}', e["canon"], e["scene"], e["name"])
        return 0
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv))
