import io, json, os, socket, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); (self.tmp / "pages" / "hilarious-in-hilarion").mkdir(parents=True)
        os.environ.update(HDP_PAGES_ROOT=str(self.tmp / "pages"), HDP_STATE=str(self.tmp / "state"), HDP_LOCK=str(self.tmp / "lock"),
                          HDP_HOST=socket.gethostname(), HDP_UID=str(os.geteuid()))
        sys.path.insert(0, str(HERE))
        import importlib, dialog_publisher; self.P = importlib.reload(dialog_publisher)
        self.src = self.tmp / "src"; (self.src / "assets").mkdir(parents=True)
        (self.src / "digitalleria-category.md").write_text("---\ntitle: Der Dialog\n---\n# Hallo\n")
        (self.src / "reise.html").write_text("<!doctype html><title>x</title>")
        (self.src / "assets" / "tunnel.mp4").write_bytes(b"\x00" * 100)

    def req(self, raw, man, bundle="a" * 64, op="publish"):
        h = {"schema": self.P.SCHEMA, "op": op, "release": self.P.sha(raw), "files": man, "bundle_sha256": bundle}
        return io.BytesIO(json.dumps(h).encode() + b"\n" + raw)

    def test_publish_and_rollback(self):
        raw, man = self.P.build_release(self.src)
        r = self.P.receive(self.req(raw, man)); self.assertEqual(r["status"], "PUBLISHED")
        live = self.P.target(); self.assertEqual((live / "reise.html").read_text(), "<!doctype html><title>x</title>")
        (self.src / "reise.html").write_text("<!doctype html><title>v2</title>"); raw2, man2 = self.P.build_release(self.src)
        r2 = self.P.receive(self.req(raw2, man2, bundle="b" * 64)); bid = r2["previous"]["backup"]
        self.assertIn("v2", (live / "reise.html").read_text())
        h = {"schema": self.P.SCHEMA, "op": "rollback", "backup": bid, "bundle_sha256": "c" * 64}
        r3 = self.P.receive(io.BytesIO(json.dumps(h).encode() + b"\n")); self.assertEqual(r3["status"], "ROLLED_BACK")
        self.assertIn("<title>x</title>", (live / "reise.html").read_text())

    def test_replay_bundle_refused(self):
        raw, man = self.P.build_release(self.src); self.P.receive(self.req(raw, man))
        with self.assertRaisesRegex(self.P.Refused, "already_executed"): self.P.receive(self.req(raw, man))

    def test_tampered_payload_refused(self):
        raw, man = self.P.build_release(self.src); bad = raw[:-600] + b"X" + raw[-599:]
        h = {"schema": self.P.SCHEMA, "op": "publish", "release": self.P.sha(raw), "files": man, "bundle_sha256": "a" * 64}
        with self.assertRaisesRegex(self.P.Refused, "release_hash_mismatch"): self.P.receive(io.BytesIO(json.dumps(h).encode() + b"\n" + bad))

    def test_manifest_mismatch_refused(self):
        raw, man = self.P.build_release(self.src); man = dict(man); man["reise.html"] = "0" * 64
        with self.assertRaisesRegex(self.P.Refused, "manifest_mismatch"): self.P.receive(self.req(raw, man))

    def test_forbidden_files(self):
        for name, data, why in [("x.php", b"<?php", "extension_not_allowed"), (".htaccess", b"x", "path_invalid"),
                                ("a/../b.html", b"x", "path_invalid"), ("page.yaml", b"x", "extension_not_allowed"),
                                ("Reise.html", b"x", "path_invalid")]:
            with self.assertRaisesRegex(self.P.Refused, why): self.P.validate_tree({"digitalleria-category.md": b"---\n---", name: data})

    def test_twig_processing_refused(self):
        for md in [b"---\nprocess:\n  twig: true\n---\n", b"---\ntitle: x\n---\n{{ config.system }}", b"---\n---\n{% include 'x' %}"]:
            with self.assertRaisesRegex(self.P.Refused, "server_side_template"): self.P.validate_tree({"digitalleria-category.md": md})

    def test_category_required(self):
        with self.assertRaisesRegex(self.P.Refused, "category_page_missing"): self.P.validate_tree({"reise.html": b"x"})

    def test_symlink_member_refused(self):
        import tarfile
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:") as tf:
            ti = tarfile.TarInfo("reise.html"); ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"; tf.addfile(ti)
        with self.assertRaisesRegex(self.P.Refused, "non_regular_member"): self.P.read_tar(buf.getvalue())

    def test_wrong_host_refused(self):
        os.environ["HDP_HOST"] = "other-host"; raw, man = self.P.build_release(self.src)
        with self.assertRaisesRegex(self.P.Refused, "wrong_host_or_user"): self.P.receive(self.req(raw, man))

    def test_target_symlink_refused(self):
        (self.tmp / "elsewhere").mkdir(); os.symlink(self.tmp / "elsewhere", self.P.target())
        raw, man = self.P.build_release(self.src)
        with self.assertRaisesRegex(self.P.Refused, "target_not_a_directory|unsafe_dir"): self.P.receive(self.req(raw, man))

    def test_extra_header_field_refused(self):
        raw, man = self.P.build_release(self.src)
        h = {"schema": self.P.SCHEMA, "op": "publish", "release": self.P.sha(raw), "files": man, "bundle_sha256": "a" * 64, "dest": "/etc"}
        with self.assertRaisesRegex(self.P.Refused, "request_invalid"): self.P.receive(io.BytesIO(json.dumps(h).encode() + b"\n" + raw))

    def test_backup_id_traversal_refused(self):
        h = {"schema": self.P.SCHEMA, "op": "rollback", "backup": "../../etc", "bundle_sha256": "c" * 64}
        with self.assertRaisesRegex(self.P.Refused, "backup_id_invalid"): self.P.receive(io.BytesIO(json.dumps(h).encode() + b"\n"))

    def test_root_owned_previous_kept_as_copy(self):
        # simulate a previous dir we cannot move across parents: monkeypatch os.rename to fail for that move
        raw, man = self.P.build_release(self.src); t = self.P.target(); t.mkdir(); (t / "old.html").write_text("old")
        real = os.rename
        def fake(a, b):
            if ".dialog-prev-" in str(a) and "backups" in str(b): raise PermissionError("cross-owner")
            return real(a, b)
        self.P.os.rename = fake
        try: r = self.P.receive(self.req(raw, man))
        finally: self.P.os.rename = real
        self.assertEqual(r["previous"]["where"], "copied_hidden_sibling_kept")
        self.assertTrue((Path(os.environ["HDP_STATE"]) / "backups" / r["previous"]["backup"] / "old.html").exists())


if __name__ == "__main__":
    unittest.main()
