#!/usr/bin/env python3
"""Digitalleria governed publisher (Server A, user deploy). Consolidates the verified per-article publish scripts into one
reviewed tool. No shell, no arbitrary paths: only an article package (DE/EN + cover) into one allow-listed category.

Modes:
  check    <pkg>                         validate + duplicate/target check, prints digest (read-only)
  publish  <pkg> --grant G --subject S   Human Gate grant bound to the package digest + target (one-time ledger)
  publish  <pkg> --owner-instruction REF manual owner-authorised publication (interactive deploy session only; recorded)
  verify   <pkg>                         public HTTP verification of both languages (title, sections, sources, hero, OG, language switch)
  rollback <pkg> --receipt R             moves exactly the files this publisher created into a rollback dir (hash-checked)
  receive                                executor transport (ssh forced command): JSON on stdin -> publish -> verify -> JSON receipt
"""
import argparse, fcntl, hashlib, html, json, os, re, socket, sys, tempfile, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import article_package as AP
import grant_verify as GV

HOST = os.environ.get("DGL_PUBLISH_HOST", "")  # host identity comes from the install-time env file (not in the public repo)
SITE = "https://news.digitalleria.com"
PAGES = Path(os.environ.get("DGL_PAGES_ROOT", "/var/www/news.digitalleria.com/user/pages"))
LOCK = Path(os.environ.get("DGL_LOCK", "/home/deploy/.digitalleria-news-publish.lock"))  # the existing shared publishing lock
STATE = Path(os.environ.get("DGL_STATE", "/home/deploy/.digitalleria-publisher"))
GATE_PUB = Path(os.environ.get("DGL_GATE_PUBLIC_KEY", "/home/deploy/.digitalleria-publisher/human-gate-public.pem"))
sha = lambda b: hashlib.sha256(b).hexdigest()

class Refused(Exception):
    pass

def _safe_dir(p: Path):
    if p.is_symlink() or not p.is_dir() or p.resolve() != p: raise Refused(f"unsafe_dir:{p}")

INSTALL = Path(__file__).resolve().parent

def preflight(m, *, strict=False):
    if not HOST: raise Refused("publish_host_not_configured")
    skip = os.environ.get("DGL_SKIP_HOST_CHECK") == "1" and not strict     # never skippable on the executor transport
    if not skip and (socket.gethostname() != HOST or os.geteuid() != int(os.environ.get("DGL_PUBLISH_UID", "-1"))): raise Refused("wrong_host_or_user")
    cat = PAGES / m["category"]; _safe_dir(PAGES); _safe_dir(cat)
    dest = cat / m["slug"]
    if dest.exists() or dest.is_symlink(): raise Refused("target_exists")
    for lang in AP.LANGS:
        t = m["lang"][lang]["title"]; forms = {f'title: "{t}"', f"title: {AP._q(t)}", f"title: '{t}'", f"title: {t}\n"}
        for p in PAGES.rglob("*.md"):   # whole site, raw and rendered forms
            if p.is_file() and not p.is_symlink():
                txt = p.read_text(encoding="utf-8", errors="ignore")[:4000]
                if any(fm in txt for fm in forms): raise Refused(f"duplicate_title:{lang}")
    return dest

def check(pkg, *, strict=False):
    sn = AP.snapshot(pkg); m, findings = AP.validate(sn)
    if findings: raise Refused("validation:" + ",".join(findings))
    preflight(m, strict=strict); return sn, m, AP.digest(sn)

def _ledger(key):
    (STATE / "ledger").mkdir(parents=True, exist_ok=True, mode=0o700)
    try: fd = os.open(STATE / "ledger" / key, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError: raise Refused("already_executed")
    os.write(fd, str(int(time.time())).encode()); os.fsync(fd); os.close(fd)

def _receipt(obj):
    (STATE / "receipts").mkdir(parents=True, exist_ok=True, mode=0o700)
    p = STATE / "receipts" / f"{int(time.time())}-{obj.get('digest', 'x')[:16]}-{os.urandom(4).hex()}.json"
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, json.dumps(obj, indent=1).encode()); os.close(fd); return str(p)

def publish(pkg, *, authorization, grant=None, subject=None, now=None, transport=False):
    """pkg: directory or AP.Snap. Everything is read ONCE (snapshot) and rendered in memory before any ledger entry."""
    now = int(time.time()) if now is None else now
    with open(LOCK, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)                       # serialises with every other Digitalleria publisher
        sn, m, d = check(pkg, strict=transport)               # validation, digest and rendering use the same bytes
        target = GV.target_for(HOST, m["category"], m["slug"])
        out = {f"digitalleria-article.{lang}.md": AP.render(m, sn, lang) for lang in AP.LANGS}; out[m["image"]["file"]] = sn.files[m["image"]["file"]]
        if authorization == "grant":
            from cryptography.hazmat.primitives import serialization
            pub = (INSTALL / "state" / "human-gate-public.pem") if transport else GATE_PUB   # fixed trust anchor on the transport
            c = GV.verify(grant, subject, package_digest=d, target=target, public_key=serialization.load_pem_public_key(pub.read_bytes()), now=now)
            _ledger(f"grant-{c['grant_id']}"); _ledger(f"nonce-{c['nonce']}"); auth = {"grant_id": c["grant_id"], "subject_sha256": GV.sha(GV.canonical(subject).encode())}
        elif authorization.startswith("owner-instruction:") and not transport:
            # deploy-level manual publication (same trust as the existing per-article scripts); recorded, never reachable via the executor
            auth = {"owner_instruction": authorization.split(":", 1)[1][:200], "mode": "manual_deploy_session"}
        else: raise Refused("authorization_missing")
        _ledger(f"package-{d}")                                # idempotency: the same content is never published twice
        dest = preflight(m, strict=transport); cat = dest.parent
        staged = Path(tempfile.mkdtemp(prefix=f".{m['slug'][:40]}-stage-", dir=cat)); created = {}
        try:
            for name, data in out.items():
                with open(staged / name, "xb") as f: f.write(data)
                os.chmod(staged / name, 0o644); created[name] = sha(data)
            os.chmod(staged, 0o755)
            if dest.exists() or dest.is_symlink(): raise Refused("target_appeared_concurrently")
            os.rename(staged, dest)
        except BaseException:
            for p in staged.glob("*"): p.unlink(missing_ok=True)
            staged.rmdir() if staged.exists() else None; raise
        r = {"schema": "nyxa-digitalleria-publish-receipt-v1", "status": "PUBLISHED", "digest": d, "target": target, "dest": str(dest),
             "routes": AP.routes(m), "files": created, "authorization": auth, "at": now}
        r["receipt"] = _receipt(r); return r

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "digitalleria-publisher-verify/1"})
    with urllib.request.urlopen(req, timeout=20) as resp: return resp.status, resp.read().decode("utf-8", "replace"), resp.headers.get("content-type", "")

def check_html(lang, page, m, r):
    """Checks one rendered article page. Returns a list of findings (empty = pass)."""
    f = []; L = m["lang"][lang]; h = page
    if f'<h1 class="dg-title">{html.escape(L["title"], quote=False)}' not in h and f">{L['title']}<" not in h: f.append(f"{lang}:title_missing")
    if "approval_status" in h or "\n---\n" in h[:200]: f.append(f"{lang}:raw_frontmatter")
    if AP.CHAT_MARKERS.search(re.sub(r"<script.*?</script>", "", h, flags=re.S)): f.append(f"{lang}:chat_markers")
    for s in m["sources"]:
        if html.escape(s["url"]) not in h and s["url"] not in h: f.append(f"{lang}:source_missing:{s['url'][:60]}")
    og = re.findall(r'<meta property="og:image" content="([^"]+)"', h)
    want_img = SITE + r["image"]
    if not og or html.unescape(og[-1]) != want_img or "hero-heilbronn" in og[-1]: f.append(f"{lang}:og_image:{og[-1] if og else None}")
    if not re.search(r'<meta (?:name|property)="twitter:card" content="summary_large_image"', h): f.append(f"{lang}:twitter_card")
    i_h1 = h.find('<h1 class="dg-title">'); i_hero = h.find('class="dg-hero-cover"')
    if not (0 <= i_hero < i_h1): f.append(f"{lang}:hero_not_above_title")
    mm = re.search(r'<div class="dg-lang"><a class="[^"]*" href="([^"]+)">DE</a><a class="[^"]*" href="([^"]+)">EN</a>', h)
    sw = {"de": mm.group(1), "en": mm.group(2)} if mm else {}
    if sw.get("de") != r["de"] or sw.get("en") != r["en"]: f.append(f"{lang}:language_switch:{sw}")
    if f'hreflang="en" href="{SITE}{r["en"]}"' not in h or f'hreflang="de" href="{SITE}{r["de"]}"' not in h: f.append(f"{lang}:hreflang")
    return f

def verify(pkg, fetch=_get):
    m, _ = AP.validate(AP.snapshot(pkg)); r = AP.routes(m); findings = []
    for lang in AP.LANGS:
        st, body, _ = fetch(SITE + r[lang])
        if st != 200: findings.append(f"{lang}:http_{st}"); continue
        findings += check_html(lang, body, m, r)
    st, _, ct = fetch(SITE + r["image"])
    if st != 200 or not ct.startswith("image/"): findings.append(f"image:http_{st}:{ct}")
    return {"verified": not findings, "findings": findings, "routes": {k: SITE + v for k, v in r.items()}}

def rollback(pkg, receipt_path):
    """Only receipts written by this publisher (STATE/receipts, status PUBLISHED, package in the ledger); only unchanged files."""
    rp = Path(receipt_path).resolve()
    if rp.parent != (STATE / "receipts").resolve() or rp.is_symlink(): raise Refused("receipt_not_from_this_publisher")
    rc = json.loads(rp.read_text()); m, _ = AP.validate(AP.snapshot(pkg))
    if rc.get("status") != "PUBLISHED" or not (STATE / "ledger" / f"package-{rc.get('digest')}").exists() or rc.get("digest") != AP.digest(pkg): raise Refused("receipt_invalid")
    with open(LOCK, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        dest = Path(rc["dest"])
        if dest != PAGES / m["category"] / m["slug"]: raise Refused("receipt_target_mismatch")
        present = {p.name: sha(p.read_bytes()) for p in dest.iterdir() if p.is_file()}
        if present != rc["files"]: raise Refused("files_changed_since_publish_manual_review_required")  # never remove foreign edits
        out = STATE / "rollback" / f"{int(time.time())}-{m['slug']}"; out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.rename(dest, out); return {"status": "ROLLED_BACK", "moved_to": str(out), "receipt": _receipt({"status": "ROLLED_BACK", "digest": rc["digest"], "from": str(dest), "to": str(out)})}

def receive(stdin=sys.stdin):
    """Executor transport: {package:{name: base64}, grant, subject}. Untrusted; kept in memory; the grant decides."""
    import base64
    raw = stdin.read(8_000_001)
    if len(raw) > 8_000_000: raise Refused("request_too_large")
    req = json.loads(raw)
    if not isinstance(req, dict) or set(req) != {"package", "grant", "subject"} or not isinstance(req["package"], dict) or len(req["package"]) > 4: raise Refused("request_invalid")
    files = {}
    for name, b64 in req["package"].items():
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", name) or name.startswith("."): raise Refused("package_file_name")
        files[name] = base64.b64decode(b64, validate=True)
    try: sn = AP.from_memory(files)
    except (AP.PackageError, ValueError, KeyError, TypeError) as e: raise Refused(f"package_invalid:{e}")
    r = publish(sn, authorization="grant", grant=req["grant"], subject=req["subject"], transport=True)
    time.sleep(2); r["verification"] = verify(sn); return r

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("mode", choices=["check", "publish", "verify", "rollback", "receive"]); a.add_argument("pkg", nargs="?")
    a.add_argument("--grant"); a.add_argument("--subject"); a.add_argument("--owner-instruction"); a.add_argument("--receipt"); n = a.parse_args()
    try:
        if n.mode == "check": m, d = check(n.pkg); out = {"ok": True, "digest": d, "target": GV.target_for(HOST, m["category"], m["slug"]), "routes": AP.routes(m)}
        elif n.mode == "publish":
            if n.grant: out = publish(n.pkg, authorization="grant", grant=json.load(open(n.grant)), subject=json.load(open(n.subject)))
            elif n.owner_instruction: out = publish(n.pkg, authorization="owner-instruction:" + n.owner_instruction)
            else: raise Refused("authorization_missing")
        elif n.mode == "verify": out = verify(n.pkg)
        elif n.mode == "rollback": out = rollback(n.pkg, n.receipt)
        else: out = receive()
        print(json.dumps(out, ensure_ascii=False)); sys.exit(0 if out.get("verified", True) else 3)
    except (Refused, GV.Denied) as e:
        print(json.dumps({"ok": False, "refused": str(e)})); sys.exit(2)
