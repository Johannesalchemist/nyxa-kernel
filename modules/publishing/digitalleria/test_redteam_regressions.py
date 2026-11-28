"""Regression tests for the independent red-team findings (2026-11-28); one test per finding."""
import base64, io, json, os, shutil, tempfile, time, unittest
from pathlib import Path
import test_publishing as TPUB
import article_package as AP, publisher as P, grant_verify as GV, theme_patch as TP

def manifest(pkg, **upd):
    m = json.loads((pkg / "manifest.json").read_text())
    for k, v in upd.items():
        cur = m
        *path, last = k.split("__")
        for x in path: cur = cur[x]
        cur[last] = v
    (pkg / "manifest.json").write_text(json.dumps(m, ensure_ascii=False)); return pkg

class RedTeam(unittest.TestCase):
    def test_f1_html_cover_with_png_magic_refused(self):
        pkg = TPUB.make_pkg(slug="rt-xss"); (pkg / "cover.html").write_bytes(TPUB.png() + b"<script>alert(1)</script>")
        manifest(pkg, image__file="cover.html"); self.assertIn("image_name_or_extension", AP.validate(pkg)[1])
        manifest(pkg, image__file="cover.jpg"); (pkg / "cover.jpg").write_bytes(TPUB.png()); self.assertIn("image_name_or_extension", AP.validate(pkg)[1])  # png bytes as .jpg

    def test_f2_toctou_swap_after_digest_publishes_only_approved_bytes(self):
        pkg = TPUB.make_pkg(slug="rt-toctou"); g, s = TPUB.grant_for(pkg); approved = AP.render(AP.validate(pkg)[0], pkg, "de")
        orig = AP.digest
        def swap(x):
            d = orig(x); (pkg / "de.md").write_text("UNAPPROVED " * 400); return d
        P.AP.digest = swap
        try: r = P.publish(pkg, authorization="grant", grant=g, subject=s)
        finally: P.AP.digest = orig
        self.assertEqual((Path(r["dest"]) / "digitalleria-article.de.md").read_bytes(), approved)

    def test_f3_display_and_target_come_from_the_staged_manifest(self):
        import importlib.util, uuid
        spec = importlib.util.spec_from_file_location("pw", Path(__file__).parent.parent.parent / "authority" / "human-authority-lifecycle" / "publish_worker.py"); PW = importlib.util.module_from_spec(spec); spec.loader.exec_module(PW)
        t = Path(tempfile.mkdtemp(dir=TPUB.T)); [(t / d).mkdir() for d in ("lc", "lc/inbox", "lc/outbox", "frames", "frames/nyxa-digitalleria-publish-v1", "store")]
        src = TPUB.make_pkg(slug="rt-display"); d = AP.digest(src); shutil.copytree(src, t / "store" / d); os.chmod(t / "store" / d, 0o755)
        class Pub:
            def publish(self, dd, op, now): return {"proposal_id": "p", "operation_id": op}
        PW.load_publisher = lambda p: Pub(); (t / "pins.json").write_text("[]")
        def req(target, display):
            f = t / "lc/inbox" / f"{uuid.uuid4()}.json"; f.write_text(json.dumps({"request_id": f.stem, "operation": "nyxa-digitalleria-publish-v1", "artifact_sha256": d,
                "artifact_path": str(t / "store" / d), "display": display, "target": target}))
            return PW.run(t / "lc", "x", t / "frames", t / "pins.json", admin_store="-", admin_owner_uid=os.geteuid(), publish_store=str(t / "store"))[0]
        bad = req("digitalleria:host-a:/digitalleria-dialogues/harmless-weather", "Wetterbericht Montag"); self.assertEqual(bad["reason"], "publish_target_not_from_package")
        ok = req("digitalleria:host-a:/digitalleria-dialogues/rt-display", "Wetterbericht Montag"); self.assertTrue(ok["ok"], ok)
        disp = json.loads((t / "frames/nyxa-digitalleria-publish-v1/binding.json").read_text())["display"]
        self.assertNotIn("Wetterbericht", disp); self.assertIn("Die Entdeckung der Entdeckungsmaschine rt-display", disp); self.assertIn(d, disp)

    def test_f4_transport_cannot_use_owner_mode_or_skip_host_check(self):
        req = {"package": {"manifest.json": base64.b64encode(b"{}").decode()}, "grant": {}, "subject": {}, "owner_instruction": "x"}
        self.assertRaisesRegex(P.Refused, "request_invalid", P.receive, io.StringIO(json.dumps(req)))
        pkg = TPUB.make_pkg(slug="rt-strict"); self.assertRaisesRegex(P.Refused, "wrong_host_or_user", P.check, pkg, strict=True)  # DGL_SKIP_HOST_CHECK ignored

    def test_f5_forged_receipt_refused(self):
        pkg = TPUB.make_pkg(slug="rt-forge"); r = P.publish(pkg, authorization="owner-instruction:x")
        fake = Path(tempfile.mkdtemp(dir=TPUB.T)) / "r.json"; fake.write_text(Path(r["receipt"]).read_text())
        self.assertRaisesRegex(P.Refused, "receipt_not_from_this_publisher", P.rollback, pkg, str(fake))
        other = TPUB.make_pkg(slug="rt-forge"); (other / "en.md").write_text((other / "en.md").read_text() + "\nx\n")
        self.assertRaisesRegex(P.Refused, "receipt_invalid", P.rollback, other, r["receipt"])  # receipt bound to the published digest

    def test_f6_frontmatter_breakers_and_active_content_refused(self):
        f = AP.validate(manifest(TPUB.make_pkg(slug="rt-nl"), lang__de__title="Titel\n---\nfoo: bar"))[1]; self.assertIn("de_title_chars", f)
        self.assertIn("author_invalid", AP.validate(manifest(TPUB.make_pkg(slug="rt-author"), author=["x"]))[1])
        self.assertIn("de_title_chars", AP.validate(manifest(TPUB.make_pkg(slug="rt-bs"), lang__de__title="Back\\slash"))[1])
        body = "T\n\n===\n\n" + "Text " * 400 + "<script>x()</script> " + " ".join(s["url"] for s in TPUB.SRC)
        self.assertIn("de_body_active_content", AP.validate(TPUB.make_pkg(slug="rt-js", de_body=body))[1])
        body2 = body.replace("<script>x()</script>", "{{ grav.config }}"); self.assertIn("de_body_active_content", AP.validate(TPUB.make_pkg(slug="rt-twig", de_body=body2))[1])

    def test_f7_receive_keeps_untrusted_data_in_memory(self):
        before = set((TPUB.T / "state").glob("pkg-*")) if (TPUB.T / "state").exists() else set()
        self.assertRaisesRegex(P.Refused, "request_too_large", P.receive, io.StringIO("x" * 8_000_001))
        pkg = TPUB.make_pkg(slug="rt-mem"); files = {p.name: base64.b64encode(p.read_bytes()).decode() for p in pkg.iterdir()}
        self.assertRaises((P.Refused, GV.Denied), P.receive, io.StringIO(json.dumps({"package": files, "grant": {}, "subject": {}})))
        os.environ.pop("DGL_TRANSPORT", None); self.assertEqual(set((TPUB.T / "state").glob("pkg-*")), before)

    def test_f8_grant_parity_checks(self):
        pkg = TPUB.make_pkg(slug="rt-parity")
        g, s = TPUB.grant_for(pkg, credential_fingerprint="not-hex"); self.assertRaisesRegex(GV.Denied, "grant_scope_invalid", P.publish, pkg, authorization="grant", grant=g, subject=s)
        g, s = TPUB.grant_for(pkg, now=int(time.time()) - 400, ttl=600); self.assertRaisesRegex(GV.Denied, "time_invalid", P.publish, pkg, authorization="grant", grant=g, subject=s)

    def test_f8b_grant_replay_after_rollback_refused_by_ledger(self):
        pkg = TPUB.make_pkg(slug="rt-replay"); g, s = TPUB.grant_for(pkg); r = P.publish(pkg, authorization="grant", grant=g, subject=s); P.rollback(pkg, r["receipt"])
        self.assertFalse(Path(r["dest"]).exists()); self.assertRaisesRegex(P.Refused, "already_executed", P.publish, pkg, authorization="grant", grant=g, subject=s)

    def test_f11_theme_patch_both_or_nothing(self):
        d = Path(tempfile.mkdtemp(dir=TPUB.T)); base = Path(__file__).parent / "test_publishing.py"
        b = ("{% set dg_article_no_en = x %}\n<div class=\"dg-lang\"><a class=\"{{ grav.language.getLanguage != 'en' ? 'active' : '' }}\" href=\"{{ dg_route ?: '/' }}\">DE</a><a class=\"{{ grav.language.getLanguage == 'en' ? 'active' : '' }}\" href=\"{{ y ? '/en' : dg_en_target }}\">EN</a></div>")
        (d / "digitalleria-base.html.twig").write_text(b); (d / "digitalleria-article.html.twig").write_text("<h1 class=\"dg-title\">t</h1>")
        orig = TP.patch_article
        def concurrent(t):  # another session edits the base template while we prepare
            (d / "digitalleria-base.html.twig").write_text(b + "<!-- edited -->"); return orig(t)
        TP.FILES["digitalleria-article.html.twig"] = concurrent
        try: self.assertRaises(SystemExit, TP.apply, d, d / "st")
        finally: TP.FILES["digitalleria-article.html.twig"] = orig
        self.assertEqual((d / "digitalleria-article.html.twig").read_text(), "<h1 class=\"dg-title\">t</h1>")  # nothing replaced

if __name__ == "__main__": unittest.main()
