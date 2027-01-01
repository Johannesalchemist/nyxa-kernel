#!/usr/bin/env python3
"""Server B side of governed Digitalleria publishing (runs as root via the existing admin path units; no own timer).
  stage : agent-submitted package dirs (untrusted) -> validated, content-addressed root-owned copy -> publish request for the
          EXISTING publisher worker (operation nyxa-digitalleria-publish-v1, binding shows titles + full package SHA)
  ship  : for every Human Gate grant with action digitalleria_article_publish: recompute the staged package digest, reserve the
          grant once (O_EXCL ledger), send package + grant + signed subject to Server A over the ssh forced command
          (publisher.py receive). Server A verifies the grant itself; the transport is untrusted. Receipt per attempt.
"""
import base64, json, os, shutil, stat, subprocess, sys, time, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import article_package as AP, grant_verify as GV

PUBLISH_HOST = os.environ.get("DGL_PUBLISH_HOST", "")  # set by the install-time config, never hard-coded

def _read_untrusted(p, limit: int, dir_fd=None) -> bytes:
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid == 0 or st.st_size > limit: raise ValueError("untrusted_file")
        with os.fdopen(os.dup(fd), "rb") as f: return f.read(limit + 1)
    finally: os.close(fd)

def stage(outbox: Path, store: Path, publish_inbox: Path):
    if not PUBLISH_HOST: raise SystemExit("publish_host_not_configured")
    out = []
    for sub in sorted(p for p in outbox.iterdir() if p.is_dir() and not p.is_symlink() and (p / "READY").exists()):
        work = Path(store) / f".in-{uuid.uuid4().hex}"
        try:
            work.mkdir(mode=0o755); dfd = os.open(sub, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            names = {"manifest.json"}; m = json.loads(_read_untrusted("manifest.json", 20000, dfd))
            names |= {m["lang"]["de"]["body_file"], m["lang"]["en"]["body_file"], m["image"]["file"]}
            for n in names:
                if "/" in n or n.startswith("."): raise ValueError("file_name")
                (work / n).write_bytes(_read_untrusted(n, AP.MAX_IMAGE, dfd)); os.chmod(work / n, 0o644)
            os.close(dfd)
            mm, findings = AP.validate(work)
            if findings: raise ValueError("validation:" + ",".join(findings)[:300])
            d = AP.digest(work); dst = Path(store) / d
            if dst.exists(): shutil.rmtree(work)
            else: os.rename(work, dst)
            rid = str(uuid.uuid4()); ist = os.stat(publish_inbox)
            req = {"request_id": rid, "operation": GV.OPERATION, "artifact_sha256": d, "artifact_path": str(dst),
                   "target": GV.target_for(PUBLISH_HOST, mm["category"], mm["slug"]), "display": f"{mm['lang']['de']['title']} / {mm['lang']['en']['title']}"}
            fd = os.open(Path(publish_inbox) / f"{rid}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
            with os.fdopen(fd, "w") as f:
                os.fchmod(f.fileno(), 0o640)
                if os.geteuid() == 0: os.fchown(f.fileno(), ist.st_uid, ist.st_gid)
                json.dump(req, f)
            out.append({"package": d, "request_id": rid, "target": req["target"]})
        except Exception as e:
            shutil.rmtree(work, ignore_errors=True); out.append({"submission": sub.name, "error": str(e)[:200]})
        finally:
            shutil.rmtree(sub, ignore_errors=True)
    return out

def _ssh(payload: bytes, cfg) -> bytes:
    r = subprocess.run(["/usr/bin/ssh", "-i", cfg["ssh_key"], "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={cfg['known_hosts']}",
                        "-o", "ConnectTimeout=10", cfg["ssh_target"]], input=payload, capture_output=True, timeout=180)  # forced command on A ignores any remote command
    return r.stdout

def ship(grants_issued: Path, subjects: Path, ledger: Path, receipts: Path, store: Path, cfg, transport=_ssh):
    done = []
    for g in sorted(Path(grants_issued).glob("*.json")):
        try: env = json.loads(g.read_text())
        except Exception: continue
        c = env.get("claims") or {}
        if c.get("action") != GV.ACTION: continue
        gid = str(c.get("grant_id"))
        if not GV.UUID.fullmatch(gid) or (Path(ledger) / f"publish-{gid}").exists(): continue
        receipt = {"schema": "nyxa-digitalleria-ship-receipt-v1", "grant_id": gid, "at": int(time.time()), "target": c.get("target")}
        try:
            fd = os.open(Path(ledger) / f"publish-{gid}", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600); os.close(fd)  # at most once
            pkg = Path(store) / str(c.get("artifact_sha256"))
            if not GV.HEX.fullmatch(str(c.get("artifact_sha256"))) or not pkg.is_dir() or AP.digest(pkg) != c["artifact_sha256"]: raise ValueError("staged_package_mismatch")
            subject = json.loads((Path(subjects) / f"{gid}.json").read_text())
            files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in pkg.iterdir() if p.is_file()}
            out = transport(json.dumps({"package": files, "grant": env, "subject": subject}).encode(), cfg)
            res = json.loads(out.decode() or "{}"); receipt.update(status=res.get("status") or ("REFUSED" if res.get("refused") else "UNKNOWN"), publisher=res)
        except Exception as e:
            receipt.update(status="FAILED", reason=str(e)[:200])
        Path(receipts).mkdir(parents=True, exist_ok=True)
        p = Path(receipts) / f"{receipt['at']}-{gid}.json"; p.write_text(json.dumps(receipt, indent=1)); os.chmod(p, 0o640); done.append(receipt)
    return done

if __name__ == "__main__":
    mode, cfgp = sys.argv[1], sys.argv[2]; c = json.loads(Path(cfgp).read_text())
    if mode == "stage": print(json.dumps(stage(Path(c["outbox"]), Path(c["store"]), Path(c["publish_inbox"]))))
    else: print(json.dumps(ship(Path(c["grants_issued"]), Path(c["subjects"]), Path(c["ledger"]), Path(c["receipts"]), Path(c["store"]), c)))
