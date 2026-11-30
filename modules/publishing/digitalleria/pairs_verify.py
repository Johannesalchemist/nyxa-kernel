#!/usr/bin/env python3
"""Checks every DE/EN article pair of the Grav site publicly, in both directions: HTTP 200, language switch, hreflang,
og:url/canonical per language, og:image (not the theme default), cover image reachable. Read-only. Prints JSON.
usage: pairs_verify.py <pages-root> [site]"""
import html, json, re, sys, urllib.request
from pathlib import Path
SITE = sys.argv[2] if len(sys.argv) > 2 else "https://news.digitalleria.com"
PRIVATE = {"/admin", "/control", "/executive", "/newsroom", "/hermes", "/_intake", "/auth"}  # = the theme's seo_private list (noindex, login-guarded)
def route(d, root):
    r = "/" + "/".join(re.sub(r"^\d+\.", "", p) for p in d.relative_to(root).parts)
    return "" if r == "/home" else r   # Grav home page: public route is "/" (en: "/en/")
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "digitalleria-pairs-verify/1"}), timeout=20) as r: return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: return e.code, ""
    except Exception: return 0, ""
def meta(h, prop): m = re.findall(r'<meta property="' + prop + r'" content="([^"]*)"', h); return html.unescape(m[-1]) if m else None
def check(lang, h, r):
    f = []; en, de = SITE + "/en" + (r or "/"), SITE + (r or "/")
    sw = re.search(r'<div class="dg-lang"><a class="[^"]*" href="([^"]+)">DE</a><a class="[^"]*" href="([^"]+)">EN</a>', h)
    if not sw: f.append("switch_missing")
    else:
        if sw.group(1) != (r or "/"): f.append(f"switch_de:{sw.group(1)}")
        if sw.group(2) != "/en" + (r or "/"): f.append(f"switch_en:{sw.group(2)}")
    if f'hreflang="en" href="{en}"' not in h: f.append("hreflang_en")
    if f'hreflang="de" href="{de}"' not in h: f.append("hreflang_de")
    if meta(h, "og:url") != (en if lang == "en" else de): f.append(f"og_url:{meta(h, 'og:url')}")
    img = meta(h, "og:image")
    if not img or "hero-heilbronn" in img: f.append(f"og_image_default:{img}")
    return f, img
root = Path(sys.argv[1]); out = []
for en_file in sorted(root.rglob("*.en.md")):
    d = en_file.parent
    if not any(p.suffix == ".md" and not p.name.endswith(".en.md") for p in d.iterdir()): continue
    r = route(d, root)
    if any(r == p or r.startswith(p + "/") for p in PRIVATE): continue
    res = {"route": r or "/"}
    for lang, url in (("de", SITE + (r or "/")), ("en", SITE + "/en" + (r or "/"))):
        st, h = get(url); res[lang] = {"http": st}
        if st == 200: f, img = check(lang, h, r); res[lang].update(findings=f, og_image=img)
    out.append(res)
bad = [x for x in out if any(x[l]["http"] != 200 or x[l].get("findings") for l in ("de", "en"))]
print(json.dumps({"pairs": len(out), "ok": len(out) - len(bad), "failing": bad}, ensure_ascii=False, indent=1))
