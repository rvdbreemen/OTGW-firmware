#!/usr/bin/env python3
"""TASK-3247: the stable release manifest step (scripts/release_stable_manifest.py), the gate of /release-2x step 4b.

The script wraps release_manifest.publish for the stable channel. Everything runs against a temporary directory that stands
in for the Pages branch; nothing talks to GitHub and nothing is pushed. Checks:
  1. The real files pass: manifest, images and channels.json are written and re-read (exit 0).
  2. A corrupted image (same size, other bytes), a truncated image and a missing image are refused (exit 2).
  3. --verify-only re-reads an already published tag: green on the real files, red on a corrupted image, red when
     channels.json names another release.
  4. Only a stable tag is accepted: a prerelease or beta tag, a tag without a 'v', and a missing git hash are refused.
  5. The script never calls git or a network function.
  6. TASK-3566: the language packs that are not on LittleFS are published with the release, as committed at its githash.
"""
import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "release_stable_manifest.py"
APP = b"stable app image bytes"
FS = b"stable fs image bytes!"


def load():
    spec = importlib.util.spec_from_file_location("release_stable_manifest", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["release_stable_manifest"] = mod
    spec.loader.exec_module(mod)
    return mod


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.pages = self.t / "pages"
        self.pages.mkdir()
        self.app = self.t / "app.ino.bin"
        self.fs = self.t / "fs.littlefs.bin"
        self.app.write_bytes(APP)
        self.fs.write_bytes(FS)
        self.mod = load()

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *extra, tag="v2.0.0", githash="abc1234", app=None, fs=None, pages=None):
        argv = ["--pages-dir", str(pages or self.pages), "--tag", tag, "--githash", githash,
                "--app", str(app or self.app), "--fs", str(fs or self.fs), "--partition-layout", "safeboot3", *extra]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = self.mod.main(argv)
        return rc, out.getvalue() + err.getvalue()

    def verify(self, tag="v2.0.0"):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = self.mod.main(["--pages-dir", str(self.pages), "--tag", tag, "--verify-only"])
        return rc, out.getvalue() + err.getvalue()


class Publish(Base):
    def test_real_files_pass_and_are_written(self):
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        rel = self.pages / "releases" / "v2.0.0"
        self.assertEqual((rel / "app.bin").read_bytes(), APP)
        self.assertEqual((rel / "fs.bin").read_bytes(), FS)
        self.assertTrue((rel / "manifest.json").is_file())
        self.assertIn('"stable"', (self.pages / "channels.json").read_text(encoding="utf-8"))

    def test_missing_image_is_refused(self):
        self.app.unlink()
        rc, out = self.run_script()
        self.assertEqual(rc, 2, out)
        self.assertFalse((self.pages / "releases").exists())

    def test_needs_usb_from_is_passed_through(self):
        rc, out = self.run_script("--needs-usb-from", "2.0.0-beta.100")
        self.assertEqual(rc, 0, out)
        self.assertIn("2.0.0-beta.100", (self.pages / "releases" / "v2.0.0" / "manifest.json").read_text(encoding="utf-8"))


class VerifyOnly(Base):
    def published(self):
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)

    def test_green_on_real_files(self):
        self.published()
        rc, out = self.verify()
        self.assertEqual(rc, 0, out)

    def test_corrupted_image_same_size_is_refused(self):
        self.published()
        p = self.pages / "releases" / "v2.0.0" / "app.bin"
        p.write_bytes(b"X" * len(APP))
        rc, out = self.verify()
        self.assertEqual(rc, 2, out)
        self.assertIn("sha256", out)

    def test_truncated_image_is_refused(self):
        self.published()
        p = self.pages / "releases" / "v2.0.0" / "fs.bin"
        p.write_bytes(FS[:-3])
        rc, out = self.verify()
        self.assertEqual(rc, 2, out)
        self.assertIn("size", out)

    def test_channels_naming_another_release_is_refused(self):
        self.published()
        ch = self.pages / "channels.json"
        ch.write_text(re.sub(r'"v2\.0\.0"', '"v2.0.1"', ch.read_text(encoding="utf-8")), encoding="utf-8")
        rc, out = self.verify()
        self.assertEqual(rc, 2, out)

    def test_unknown_tag_is_refused(self):
        self.published()
        rc, out = self.verify(tag="v9.9.9")
        self.assertEqual(rc, 2, out)


class StableOnly(Base):
    def test_prerelease_tags_are_refused(self):
        for tag in ("v2.0.0-beta.600", "v2.0.0-rc.1", "v2.0.0-alpha"):
            rc, out = self.run_script(tag=tag)
            self.assertEqual(rc, 2, tag + out)
        self.assertFalse((self.pages / "channels.json").exists())

    def test_tag_without_v_or_garbage_is_refused(self):
        for tag in ("2.0.0", "v2.0", "vx", "v2.0.0+abc"):
            rc, out = self.run_script(tag=tag)
            self.assertEqual(rc, 2, tag + out)

    def test_bad_githash_is_refused(self):
        rc, out = self.run_script(githash="NOTHEX")
        self.assertEqual(rc, 2, out)

    def test_missing_pages_dir_is_refused(self):
        rc, out = self.run_script(pages=self.t / "nope")
        self.assertEqual(rc, 2, out)


class LanguagePacks(Base):
    def show(self, path):
        return subprocess.run(["git", "show", "HEAD:" + path], cwd=str(ROOT), capture_output=True, check=True).stdout

    def test_remote_packs_of_the_release_commit_are_published(self):
        remote = json.loads(self.show("i18n/packs.json"))["remote"]
        self.assertTrue(remote, "no remote pack at HEAD: this test would prove nothing")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT), capture_output=True, check=True,
                              text=True).stdout.strip()[:9]
        rc, out = self.run_script(githash=head)
        self.assertEqual(rc, 0, out)
        for lang in remote:
            published = self.pages / "releases" / "v2.0.0" / "i18n" / (lang + ".json")
            self.assertTrue(published.is_file(), "%s was not published: %s" % (lang, out))
            self.assertEqual(published.read_bytes(), self.show("i18n/%s.json" % lang).replace(b"\r\n", b"\n"))


class NoNetworkNoGit(unittest.TestCase):
    def test_source_has_no_git_or_network_call(self):
        src = SCRIPT.read_text(encoding="utf-8")
        for bad in ("subprocess", "os.system", "urllib", "requests", "http.client", "socket", "git push"):
            self.assertNotIn(bad, src, bad)


if __name__ == "__main__":
    unittest.main()
