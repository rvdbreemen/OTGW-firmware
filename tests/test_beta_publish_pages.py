#!/usr/bin/env python3
"""TASK-3240 AC1/AC6: scripts/beta_publish.py writes and verifies the Pages manifest in a LOCAL directory (--pages-dir) and refuses
a release whose manifest or images are missing or do not match. Nothing here talks to GitHub Pages and no branch is pushed.

Runs the real script against the fake gh and the throw-away repo of tests/test_beta_publish.py (dry run).
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_beta_publish as tb  # noqa: E402
from test_beta_publish import Base, World  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import release_manifest as rm  # noqa: E402


class Pages(Base):
    def pages(self):
        d = Path(tempfile.mkdtemp(prefix="pages-"))
        self.addCleanup(__import__("shutil").rmtree, d, True)
        return d

    def test_dry_run_writes_the_manifest_that_matches_the_build(self):
        w = World(self)
        pg = self.pages()
        rc, out, err = w.run("--dry-run", "--pages-dir", str(pg), "--partition-layout", "safeboot3")
        self.assertEqual(rc, 0, out + err)
        m = json.loads((pg / "releases" / tb.TAG / "manifest.json").read_text(encoding="utf-8"))
        app = (w.build / w.names["app"]).read_bytes()
        fs = (w.build / w.names["fs"]).read_bytes()
        by = {f["role"]: f for f in m["files"]}
        self.assertEqual(by["app"]["sha256"], hashlib.sha256(app).hexdigest())
        self.assertEqual(by["app"]["size"], len(app))
        self.assertEqual(by["fs"]["sha256"], hashlib.sha256(fs).hexdigest())
        self.assertEqual((m["channel"], m["prerelease"], m["partition_layout"], m["version"]), ("beta", True, "safeboot3", tb.SEMVER))
        self.assertEqual(m["githash"], w.cand[:7])
        self.assertIn("pages manifest", out)
        rm.verify_published(pg, tb.TAG)

    def test_a_mismatch_in_the_published_files_refuses_the_release(self):
        w = World(self)
        pg = self.pages()
        real = rm.publish

        def corrupting(pages_dir, **kw):
            real(pages_dir, **kw)
            (Path(pages_dir) / "releases" / tb.TAG / "app.bin").write_bytes(b"corrupted after the write")
            rm.verify_published(pages_dir, tb.TAG)      # the gate the script runs after publish

        with mock.patch.object(rm, "publish", corrupting):
            self.refused(w, "Pages manifest refused", "--dry-run", "--pages-dir", str(pg), "--partition-layout", "safeboot3")

    def test_require_pages_cannot_be_combined_with_no_pages(self):
        """TASK-3370: the Pages step is the default now, so --require-pages without --pages-dir is no longer a refusal. What it guards still
        holds: a release that is required to have its Pages step cannot also switch the step off (World.run adds --no-pages)."""
        w = World(self)
        self.refused(w, "contradicts --no-pages", "--dry-run", "--require-pages")

    def test_pages_dir_needs_the_partition_layout(self):
        w = World(self)
        self.refused(w, "--partition-layout", "--dry-run", "--pages-dir", str(self.pages()))

    def test_the_release_assets_and_sha256sums_are_the_same_with_and_without_pages(self):
        """AC3: the manual path is untouched; --pages-dir only adds a local directory."""
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        plain = (w.scratch / "SHA256SUMS").read_text()
        out_plain = [l for l in out.splitlines() if l.startswith("[ 6]") or l.startswith("[ 7]")]
        (w.scratch / "SHA256SUMS").unlink()
        rc, out, err = w.run("--dry-run", "--pages-dir", str(self.pages()), "--partition-layout", "safeboot3")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual((w.scratch / "SHA256SUMS").read_text(), plain)
        self.assertEqual(len(plain.splitlines()), 4 + len(tb.CAPTURE_NAMES))   # zip, merged-full, elf, safeboot (no .ino.bin / .littlefs.bin) and the loose capture assets
        self.assertEqual([l for l in out.splitlines() if l.startswith("[ 6]") or l.startswith("[ 7]")][:1], out_plain[:1])

    def test_without_the_options_nothing_changes(self):
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("pages manifest", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
