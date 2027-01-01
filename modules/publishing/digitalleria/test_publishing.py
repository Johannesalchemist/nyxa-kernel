"""Digitalleria governed publishing: isolated tests (temp pages root, test Ed25519 key, synthetic rendered HTML)."""
import base64, io, json, os, re, struct, subprocess, sys, tempfile, threading, time, unittest, uuid, zlib
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

HERE = Path(__file__).resolve().parent
T = Path(tempfile.mkdtemp(prefix="dgl-test-")); (T / "pages" / "digitalleria-dialogues").mkdir(parents=True)
os.environ.update(DGL_PAGES_ROOT=str(T / "pages"), DGL_LOCK=str(T / "lock"), DGL_STATE=str(T / "state"), DGL_GATE_PUBLIC_KEY=str(T / "gate.pem"), DGL_SKIP_HOST_CHECK="1", DGL_PUBLISH_HOST="test-host-a")
sys.path.insert(0, str(HERE))
import article_package as AP, grant_verify as GV, publisher as P, theme_patch as TP

KEY = Ed25519PrivateKey.generate()
(T / "gate.pem").write_bytes(KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
SRC = [{"title": "Shtetl-Optimized", "url": "https://scottaaronson.blog/?m=202611"}, {"title": "THE DECODER", "url": "https://the-decoder.de/"}]

def png(n=40000):
    raw = b"".join(b"\x00" + os.urandom(300) for _ in range(n // 300))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 100, len(raw) // 301, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 0)) + chunk(b"IEND", b"")

def make_pkg(slug="die-entdeckung-der-entdeckungsmaschine", **over):
    d = Path(tempfile.mkdtemp(dir=T)); body = lambda lang: (f"Teaser {lang}.\n\n===\n\n" + ("Absatz mit Inhalt. " * 120) +
        f"\n\n## Quellen\n\n- [{SRC[0]['title']}]({SRC[0]['url']})\n- [{SRC[1]['title']}]({SRC[1]['url']})\n")
    (d / "de.md").write_text(over.pop("de_body", body("de"))); (d / "en.md").write_text(body("en")); (d / "cover.png").write_bytes(png())
    m = {"schema": AP.SCHEMA, "slug": slug, "category": "digitalleria-dialogues", "date": "2026-11-28 16:00", "author": "Johannes Süss", "kicker": "DIGITALLERIA NEWS · DEEP DIVE",
         "image": {"file": "cover.png", "alt": {"de": "Frau mit Rucksack vor einem blau-goldenen mathematischen Kosmos", "en": "Woman with a backpack before a blue-gold mathematical cosmos"}},
         "sources": SRC, "lang": {"de": {"title": "Die Entdeckung der Entdeckungsmaschine", "subtitle": "Wem gehört die wissenschaftliche Erkenntnis von morgen?", "description": "Deutsche Beschreibung.", "body_file": "de.md"},
                                  "en": {"title": "The Discovery of the Discovery Machine", "subtitle": "Who Owns the Scientific Knowledge of Tomorrow?", "description": "English description.", "body_file": "en.md"}}}
    if slug != "die-entdeckung-der-entdeckungsmaschine" and not over.pop("same_title", False):
        for l in ("de", "en"): m["lang"][l]["title"] += f" {slug}"
    m.update(over); (d / "manifest.json").write_text(json.dumps(m, ensure_ascii=False)); return d

def grant_for(pkg, *, target=None, now=None, key=KEY, ttl=300, **claims):
    m, _ = AP.validate(pkg); d = AP.digest(pkg); now = int(time.time()) if now is None else now
    target = target or GV.target_for(P.HOST, m["category"], m["slug"])
    subject = {"operation_id": GV.OPERATION, "action": GV.ACTION, "target": target, "artifact_sha256": d, "artifact_path": f"/var/lib/nyxa-publishing/packages/{d}",
               "display": "Digitalleria: publish DE/EN", "ttl_seconds": 300, "proposal_id": str(uuid.uuid4()), "proposal_expires_at": now * 1000 + 900000}
    c = {"schema": "nyxa-human-authority-grant-v2", "grant_id": str(uuid.uuid4()), "issuer": "webauthn://auth.future24.eu", "principal": "nyxa-owner", "credential_fingerprint": "a" * 64,
         "action": GV.ACTION, "target": target, "artifact_sha256": d, "artifact_path": subject["artifact_path"], "nonce": base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("="),
         "issued_at": now, "expires_at": now + ttl, "max_executions": 1, "audit_correlation": "t", "transaction_digest": GV.sha(GV.canonical(subject).encode()),
         "user_verification": True, "origin": "https://auth.future24.eu", "rp_id": "auth.future24.eu"}; c.update(claims)
    return {"algorithm": "Ed25519", "claims": c, "signature": base64.urlsafe_b64encode(key.sign(GV.canonical(c).encode())).decode().rstrip("=")}, subject

def rendered(m, lang, r, *, switch_en=None, og=None, hero=True):
    L = m["lang"][lang]; en = switch_en or r["en"]
    return (f'<link rel="alternate" hreflang="de" href="{P.SITE}{r["de"]}" /><link rel="alternate" hreflang="en" href="{P.SITE}{r["en"]}" />'
            f'<meta property="og:image" content="{og or P.SITE + r["image"]}" /><meta name="twitter:card" content="summary_large_image" />'
            f'<div class="dg-lang"><a class="active" href="{r["de"]}">DE</a><a class="" href="{en}">EN</a></div>'
            + ('<figure class="dg-hero-cover"><img src="x"></figure>' if hero else "") + f'<h1 class="dg-title">{L["title"]}</h1>'
            + "".join(f'<a href="{s["url"]}">{s["title"]}</a>' for s in m["sources"]))

class Publishing(unittest.TestCase):
    def test_01_validate_and_render(self):
        pkg = make_pkg(); m, f = AP.validate(pkg); self.assertEqual(f, [])
        de = AP.render(m, pkg, "de").decode()
        for k in ("hero_above_title: true", "lang_pair: true", 'share_image: "/digitalleria-dialogues/die-entdeckung-der-entdeckungsmaschine/cover.png"', "approval_status: approved", '"twitter:card"'): self.assertIn(k, de)
        self.assertEqual(AP.routes(m)["en"], "/en/digitalleria-dialogues/die-entdeckung-der-entdeckungsmaschine")

    def test_02_validation_refuses_bad_input(self):
        self.assertIn("de_chat_markers", AP.validate(make_pkg(slug="a-b", de_body="x\n\n===\n\n" + "Inhalt " * 400 + " citeturn0search1 " + " ".join(s["url"] for s in SRC)))[1])
        self.assertIn("slug_invalid", AP.validate(make_pkg(slug="../etc"))[1])
        self.assertIn("category_not_allowed", AP.validate(make_pkg(slug="cat-test", category="../../config"))[1])
        bad = make_pkg(slug="img-test"); (bad / "cover.png").write_bytes(b"GIF89a" + b"0" * 20000); self.assertIn("image_type_not_jpeg_or_png", AP.validate(bad)[1])
        ref = make_pkg(slug="ref-test", image={"file": "../secret", "alt": {"de": "x" * 20, "en": "y" * 20}}); self.assertTrue(AP.validate(ref)[1][0].startswith("package_unreadable"))

    def test_03_missing_authorization(self):
        with self.assertRaises(P.Refused): P.publish(make_pkg(slug="no-auth"), authorization="")

    def test_04_grant_publish_once_then_replay_denied(self):
        pkg = make_pkg(slug="grant-ok"); g, s = grant_for(pkg)
        r = P.publish(pkg, authorization="grant", grant=g, subject=s); self.assertEqual(r["status"], "PUBLISHED")
        dest = T / "pages" / "digitalleria-dialogues" / "grant-ok"; self.assertEqual(sorted(p.name for p in dest.iterdir()), ["cover.png", "digitalleria-article.de.md", "digitalleria-article.en.md"])
        with self.assertRaises(P.Refused): P.publish(pkg, authorization="grant", grant=g, subject=s)  # target exists / replay

    def test_05_expired_wrong_host_tampered_forged(self):
        pkg = make_pkg(slug="grant-bad")
        g, s = grant_for(pkg, now=int(time.time()) - 1000);                        self.assertRaisesRegex(GV.Denied, "expired", P.publish, pkg, authorization="grant", grant=g, subject=s)
        g, s = grant_for(pkg, target="digitalleria:other-host:/digitalleria-dialogues/grant-bad"); self.assertRaisesRegex(GV.Denied, "target_mismatch", P.publish, pkg, authorization="grant", grant=g, subject=s)
        g, s = grant_for(pkg, key=Ed25519PrivateKey.generate());                   self.assertRaisesRegex(GV.Denied, "signature_invalid", P.publish, pkg, authorization="grant", grant=g, subject=s)
        g, s = grant_for(pkg); (pkg / "en.md").write_text((pkg / "en.md").read_text() + "\nmanipulated after approval\n")
        self.assertRaisesRegex(GV.Denied, "content_changed_after_approval", P.publish, pkg, authorization="grant", grant=g, subject=s)
        self.assertFalse((T / "pages" / "digitalleria-dialogues" / "grant-bad").exists())

    def test_06_duplicate_title_refused(self):
        a = make_pkg(slug="dup-a"); P.publish(a, authorization="owner-instruction:test")
        b = make_pkg(slug="dup-b"); m = json.loads((b / "manifest.json").read_text()); m["lang"] = json.loads((a / "manifest.json").read_text())["lang"]; (b / "manifest.json").write_text(json.dumps(m))
        with self.assertRaisesRegex(P.Refused, "duplicate_title"): P.publish(b, authorization="owner-instruction:test")

    def test_07_parallel_jobs_serialised_exactly_one_wins(self):
        pkgs = [make_pkg(slug="race", same_title=True) for _ in range(4)]; res = []
        def go(p):
            try: res.append(P.publish(p, authorization="owner-instruction:race")["status"])
            except P.Refused as e: res.append(str(e))
        ts = [threading.Thread(target=go, args=(p,)) for p in pkgs]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(res.count("PUBLISHED"), 1, res)

    def test_08_failure_during_publish_leaves_nothing(self):
        pkg = make_pkg(slug="fail-mid"); orig = AP.render
        def boom(m, p, lang):
            if lang == "en": raise IOError("disk")
            return orig(m, p, lang)
        P.AP.render = boom
        try: self.assertRaises(IOError, P.publish, pkg, authorization="owner-instruction:x")
        finally: P.AP.render = orig
        cat = T / "pages" / "digitalleria-dialogues"; self.assertFalse((cat / "fail-mid").exists()); self.assertEqual([p for p in cat.iterdir() if p.name.startswith(".fail-mid")], [])

    def test_09_executor_transport_rejects_path_manipulation_and_owner_mode(self):
        req = {"package": {"../x": "AA=="}, "grant": {}, "subject": {}}
        self.assertRaisesRegex(P.Refused, "package_file_name", P.receive, io.StringIO(json.dumps(req)))
        self.assertRaisesRegex(P.Refused, "authorization_missing|wrong_host", P.publish, make_pkg(slug="via-exec"), authorization="owner-instruction:spoof", transport=True)

    def test_10_verify_language_switch_og_hero(self):
        pkg = make_pkg(slug="verify-me"); m, _ = AP.validate(pkg); r = AP.routes(m)
        good = lambda url: (200, rendered(m, "en" if "/en/" in url else "de", r), "text/html") if not url.endswith(".png") else (200, "", "image/png")
        self.assertEqual(P.verify(pkg, fetch=good)["findings"], [])
        home = lambda url: (200, rendered(m, "de", r, switch_en="/en"), "text/html") if not url.endswith(".png") else (200, "", "image/png")
        self.assertTrue(any("language_switch" in x for x in P.verify(pkg, fetch=home)["findings"]))       # DE->EN to homepage = fail
        default_og = lambda url: (200, rendered(m, "de", r, og=P.SITE + "/user/themes/quark2/images/hero-heilbronn.jpg"), "text/html") if not url.endswith(".png") else (200, "", "image/png")
        self.assertTrue(any("og_image" in x for x in P.verify(pkg, fetch=default_og)["findings"]))
        nohero = lambda url: (200, rendered(m, "de", r, hero=False), "text/html") if not url.endswith(".png") else (200, "", "image/png")
        self.assertTrue(any("hero_not_above_title" in x for x in P.verify(pkg, fetch=nohero)["findings"]))
        broken_img = lambda url: (404, "", "text/html") if url.endswith(".png") else good(url)
        self.assertTrue(any(x.startswith("image:") for x in P.verify(pkg, fetch=broken_img)["findings"]))

    def test_11_audit_receipt_and_rollback(self):
        pkg = make_pkg(slug="roll-me"); r = P.publish(pkg, authorization="owner-instruction:audit")
        rc = json.loads(Path(r["receipt"]).read_text()); self.assertEqual(rc["authorization"], {"owner_instruction": "audit", "mode": "manual_deploy_session"}); self.assertEqual(len(rc["files"]), 3)
        dest = Path(rc["dest"]); (dest / "foreign.txt").write_text("edit by someone else")
        self.assertRaisesRegex(P.Refused, "files_changed", P.rollback, pkg, r["receipt"]); (dest / "foreign.txt").unlink()
        out = P.rollback(pkg, r["receipt"]); self.assertEqual(out["status"], "ROLLED_BACK"); self.assertFalse(dest.exists())

    def test_12_same_content_never_published_twice_even_after_rollback(self):
        pkg = make_pkg(slug="idem"); r = P.publish(pkg, authorization="owner-instruction:i"); P.rollback(pkg, r["receipt"])
        self.assertRaisesRegex(P.Refused, "already_executed", P.publish, pkg, authorization="owner-instruction:i")

    def test_13_grant_canonical_matches_admin_executor(self):
        sys.path.insert(0, str(HERE.parent.parent / "authority" / "admin-executor")); import admin_executor as X
        v = {"b": [1, {"ä": None, "a": True}], "display": "Entdeckungsmaschine · DE/EN", "n": 300}; self.assertEqual(GV.canonical(v), X.canonical(v))

    def test_14_theme_patch_on_live_template_shapes(self):
        base = ("{% extends 'partials/base.html.twig' %}\n{% set dg_article_no_en = page.template in ['digitalleria-article','digitalleria-dialogues'] and grav.language.getLanguage != 'en' and page.route not in ['/x'] %}\n"
                "<link rel=\"alternate\" hreflang=\"en\" href=\"{{ dg_article_no_en ? 'https://news.digitalleria.com/en' : 'https://news.digitalleria.com/en' ~ seo_route }}\" />\n<meta property=\"og:url\" content=\"https://news.digitalleria.com{{ page.route == '/x' and grav.language.getLanguage == 'en' ? '/en' ~ seo_route : seo_route }}\" />\n"
                "<div class=\"dg-lang\"><a class=\"{{ grav.language.getLanguage != 'en' ? 'active' : '' }}\" href=\"{{ dg_route ?: '/' }}\">DE</a><a class=\"{{ grav.language.getLanguage == 'en' ? 'active' : '' }}\" href=\"{{ page.template == 'digitalleria-article' and grav.language.getLanguage != 'en' and page.route != '/y' ? '/en' : dg_en_target }}\">EN</a></div></div></header>")
        art = "<header>{{ x }}<h1 class=\"dg-title\">{{ page.title }}</h1></header>"
        d = Path(tempfile.mkdtemp(dir=T)); (d / "digitalleria-base.html.twig").write_text(base); (d / "digitalleria-article.html.twig").write_text(art)
        rec = TP.apply(d, d / "st"); nb = (d / "digitalleria-base.html.twig").read_text(); na = (d / "digitalleria-article.html.twig").read_text()
        self.assertIn("and not " + TP.HAS_EN, nb); self.assertIn("? (" + TP.HAS_EN + " ? '/en' ~ page.route : '/en') : dg_en_target", nb)
        self.assertIn("{{ grav.language.getLanguage == 'en' ? '/en' ~ seo_route : seo_route }}", nb); self.assertNotIn("page.route == '/x'", nb)
        self.assertNotIn("page.route not in", nb); self.assertNotIn("page.route != '/y'", nb)  # hand-maintained lists replaced
        self.assertLess(na.index("dg-hero-cover"), na.index('<h1 class="dg-title">')); self.assertRaises(SystemExit, TP.apply, d, d / "st2")  # idempotent refusal
        self.assertEqual(set(TP.revert(d, d / "st").values()), {"reverted"}); self.assertEqual((d / "digitalleria-base.html.twig").read_text(), base)
        twisted = base.replace("dg_route ?: '/'", "dg_route"); (d / "digitalleria-base.html.twig").write_text(twisted.replace('">DE</a><a', '">DE</a> <a'))
        self.assertRaises(SystemExit, TP.apply, d, d / "st3")  # unexpected shape (concurrent edit) -> refuse

    def test_15_theme_v3_translated_section_pages_link_their_translation(self):
        head = ("{% set dg_route = page.route == '/home' ? '' : page.route %}\n{% set dg_en_target = \"/en\" ~ dg_route %}\n"
                "{% if page.route starts with \"/sapio/\" %}{% set dg_en_target = \"/en/sapio\" %}{% endif %}\n<header class=\"dg-header\">EN</header>")
        d = Path(tempfile.mkdtemp(dir=T)); f = d / "digitalleria-base.html.twig"; f.write_text(head)
        self.assertRaises(SystemExit, TP.apply, d, d / "s0", TP.FILES_V3, "r3.json")           # requires v1 already applied
        f.write_text(TP.MARK + "\n" + head); before = f.read_text()
        TP.apply(d, d / "st", TP.FILES_V3, "r3.json"); nb = f.read_text()
        i_sec, i_self, i_hdr = nb.index('"/en/sapio"'), nb.index(TP.SELF_EN.strip().split("{#")[0]), nb.index("<header")
        self.assertTrue(i_sec < i_self < i_hdr)                                                  # override after the section list
        self.assertIn("dg_route and " + TP.HAS_EN, nb)                                           # only translated, non-home pages
        self.assertRaises(SystemExit, TP.apply, d, d / "st2", TP.FILES_V3, "r3.json")          # idempotent refusal
        self.assertEqual(set(TP.revert(d, d / "st", "r3.json").values()), {"reverted"}); self.assertEqual(f.read_text(), before)
        f.write_text(TP.MARK + "\n" + head + '\n<header class="dg-header">'); self.assertRaises(SystemExit, TP.apply, d, d / "st4", TP.FILES_V3, "r3.json")

if __name__ == "__main__":
    unittest.main()
