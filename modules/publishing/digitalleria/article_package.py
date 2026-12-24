#!/usr/bin/env python3
"""Digitalleria article package (DE/EN pair + cover image + sources), 2026-11-28 Europe/Berlin. Owner: Johannes Suess.
Generated with Claude Code. Standard library only (runs on Server A as deploy, like the existing publish scripts).

A package is a directory:
  manifest.json   {schema, slug, category, date, author, kicker, image:{file, alt:{de,en}}, sources:[{title,url}],
                   lang:{de:{title, subtitle, description, og_title?, og_description?, body_file}, en:{...}}}
  de.md / en.md   article body (Markdown, teaser before the Grav separator ===, no frontmatter)
  <image file>    cover image (JPEG or PNG; used as hero above the title AND as og:image)
The package digest = sha256(canonical manifest + sha256 of every referenced file). A Human Gate grant binds to it.
"""
import hashlib, json, os, re, stat
from pathlib import Path

SCHEMA = "nyxa-digitalleria-article-package-v1"
CATEGORIES = {"digitalleria-dialogues", "future-signals", "news", "forschungswelten"}
SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,98}[a-z0-9])$")
DATE = re.compile(r"^20\d\d-[01]\d-[0-3]\d [0-2]\d:[0-5]\d$")
CHAT_MARKERS = re.compile(r"(cite|turn\d+(search|view|news)|writing-block|【|】||||<\|)", re.I)
MAX_IMAGE = 3_000_000
LANGS = ("de", "en")

class PackageError(Exception):
    pass

class Snap:
    """Immutable in-memory package: validation, digest, rendering and writing all use these exact bytes (no TOCTOU)."""
    def __init__(self, manifest, files): self.manifest, self.files = manifest, files

IMAGE_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}\.(jpg|jpeg|png)$")
SINGLE_LINE = re.compile(r"^[^\x00-\x1f\x7f]*$")
BODY_FORBIDDEN = re.compile(r"<\s*(script|iframe|object|embed|style|form|meta|link)\b|javascript:|\son[a-z]+\s*=|\{\{|\{%", re.I)

def _read_once(base: Path, name: str, limit: int) -> bytes:
    if not isinstance(name, str) or "/" in name or name.startswith(".") or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", name): raise PackageError("file_name_invalid")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=base)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit: raise PackageError(f"file_untrusted:{name}")
        with os.fdopen(os.dup(fd), "rb") as f: return f.read(limit + 1)
    finally: os.close(fd)

def snapshot(pkg_dir) -> Snap:
    if isinstance(pkg_dir, Snap): return pkg_dir
    p = Path(pkg_dir)
    if p.is_symlink() or not p.is_dir(): raise PackageError("package_dir_untrusted")
    dfd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        raw = _read_once(dfd, "manifest.json", 50_000); m = json.loads(raw.decode("utf-8"))
        files = {"manifest.json": raw}
        for n in (m["lang"]["de"]["body_file"], m["lang"]["en"]["body_file"]): files[n] = _read_once(dfd, n, 400_000)
        files[m["image"]["file"]] = _read_once(dfd, m["image"]["file"], MAX_IMAGE)
    finally: os.close(dfd)
    return Snap(m, files)

def from_memory(files: dict) -> Snap:
    """Executor transport: the package arrives in memory and is never written before authorisation."""
    if "manifest.json" not in files: raise PackageError("manifest_missing")
    m = json.loads(files["manifest.json"].decode("utf-8"))
    names = {"manifest.json", m["lang"]["de"]["body_file"], m["lang"]["en"]["body_file"], m["image"]["file"]}
    if set(files) != names: raise PackageError("package_file_set")
    for n in names:
        if "/" in n or n.startswith(".") or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", n): raise PackageError("file_name_invalid")
    return Snap(m, dict(files))

def canonical(v):
    if isinstance(v, list): return "[" + ",".join(canonical(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical(v[k]) for k in sorted(v)) + "}"
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

sha = lambda b: hashlib.sha256(b).hexdigest()

def image_kind(data: bytes):
    if data[:3] == b"\xff\xd8\xff": return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "image/png"
    return None

def digest(pkg) -> str:
    sn = snapshot(pkg)
    return sha(canonical({"manifest": sn.manifest, "files": {n: sha(b) for n, b in sn.files.items()}}).encode())

def validate(pkg_dir):
    """Returns (manifest, findings). Any finding blocks publication (fail-closed)."""
    f = []
    try: sn = snapshot(pkg_dir); m = sn.manifest
    except (PackageError, KeyError, ValueError, TypeError, OSError) as e: return None, [f"package_unreadable:{e}"]
    req = {"schema", "slug", "category", "date", "author", "kicker", "image", "sources", "lang"}
    if set(m) - req - {"sources_note"} or req - set(m): f.append("manifest_keys")
    if m.get("schema") != SCHEMA: f.append("schema")
    if not SLUG.fullmatch(str(m.get("slug", ""))): f.append("slug_invalid")
    if m.get("category") not in CATEGORIES: f.append("category_not_allowed")
    if not DATE.fullmatch(str(m.get("date", ""))): f.append("date_invalid")
    srcs = m.get("sources") or []
    if not srcs or any(not re.fullmatch(r"https://[^\s\"'<>]{4,300}", s.get("url", "")) or not s.get("title") for s in srcs): f.append("sources_invalid")
    img = sn.files[m["image"]["file"]]; kind = image_kind(img)
    if not kind: f.append("image_type_not_jpeg_or_png")
    ext = m["image"]["file"].rsplit(".", 1)[-1]
    if not IMAGE_NAME.fullmatch(m["image"]["file"]) or (kind == "image/png") != (ext == "png"): f.append("image_name_or_extension")
    for k in ("author", "kicker"):
        if not isinstance(m.get(k), str) or not 2 <= len(m[k]) <= 120 or not SINGLE_LINE.fullmatch(m[k]) or '"' in m[k] or "\\" in m[k]: f.append(f"{k}_invalid")
    if len(img) > MAX_IMAGE or len(img) < 10_000: f.append("image_size")
    if set(m["image"].get("alt", {})) != set(LANGS) or any(not isinstance(a, str) or not 10 <= len(a) <= 200 or not SINGLE_LINE.fullmatch(a) or '"' in a or "\\" in a for a in m["image"]["alt"].values()): f.append("image_alt")
    titles = set()
    for lang in LANGS:
        L = m["lang"].get(lang) or {}
        if set(L) - {"title", "subtitle", "description", "og_title", "og_description", "body_file"}: f.append(f"{lang}_keys")
        for k in ("title", "subtitle", "description", "og_title", "og_description"):
            v = L.get(k)
            if v is None and k.startswith("og_"): continue
            if not isinstance(v, str) or not v.strip() or len(v) > (200 if k == "title" else 400): f.append(f"{lang}_{k}")
            elif not SINGLE_LINE.fullmatch(v) or '"' in v or "\\" in v or v.strip() == "---": f.append(f"{lang}_{k}_chars")
        titles.add(L.get("title"))
        body = sn.files[L["body_file"]].decode("utf-8")
        if BODY_FORBIDDEN.search(body): f.append(f"{lang}_body_active_content")
        if body.startswith("---"): f.append(f"{lang}_body_has_frontmatter")
        if "\n===\n" not in body: f.append(f"{lang}_teaser_separator_missing")
        if CHAT_MARKERS.search(body) or CHAT_MARKERS.search(canonical(L)): f.append(f"{lang}_chat_markers")
        if len(re.sub(r"\s+", " ", body)) < 1500: f.append(f"{lang}_body_too_short")
        if not all(s["url"] in body for s in srcs): f.append(f"{lang}_sources_not_linked_in_body")
        if re.search(r"\]\((?!https://|/)", body): f.append(f"{lang}_relative_link")
    if len(titles) != 2: f.append("de_en_titles_must_differ")
    return m, f

def _q(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

def render(m, pkg, lang):
    """Frontmatter + body exactly in the shape of the existing, verified Digitalleria articles, plus
    hero_above_title (cover above the heading) and lang_pair (language switch targets the sibling)."""
    L = m["lang"][lang]; body = snapshot(pkg).files[L["body_file"]].decode("utf-8")
    img_url = f"/{m['category']}/{m['slug']}/{m['image']['file']}"
    head = "\n".join([
        "---", f"title: {_q(L['title'])}", f"date: {m['date']}", "template: digitalleria-article",
        "published: true", "visible: true", "routable: true", "approval_status: approved",
        "content_type: editorial", "commercial_status: noncommercial", f"author: {_q(m['author'])}",
        f"kicker: {_q(m['kicker'])}", f"subtitle: {_q(L['subtitle'])}",
        f"hero_image: {_q(img_url)}", f"hero_alt: {_q(m['image']['alt'][lang])}", "hero_above_title: true", "lang_pair: true",
        f"share_image: {_q(img_url)}", "metadata:", f"  description: {_q(L['description'])}", '  robots: "index,follow"',
        f"  \"og:title\": {_q(L.get('og_title') or L['title'] + ' | Digitalleria News')}",
        f"  \"og:description\": {_q(L.get('og_description') or L['description'])}",
        f"  \"twitter:card\": \"summary_large_image\"",
        f"  \"twitter:image\": {_q('https://news.digitalleria.com' + img_url)}",
        "---", "", ""])
    return (head + body).encode("utf-8")

def routes(m):
    base = f"/{m['category']}/{m['slug']}"
    return {"de": base, "en": "/en" + base, "image": base + "/" + m["image"]["file"]}
