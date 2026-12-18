#!/usr/bin/env python3
"""
TASK-1224: tests for the LittleFS staging step in build.py.

The filesystem image is built from a staging copy of src/OTGW-firmware/data/.
These tests check the invariants that make that safe:
- the source directory is never modified;
- files that are not browser assets reach the image byte-for-byte;
- browser assets (.js/.css) get smaller, and are inlined into v2.html.gz and
  FSexplorer.html.gz (TASK-1640), which replace the page inputs in the image;
- a minifier that returns nothing fails the step instead of shipping it.

TASK-1225: a guard against CSS comments that close early. A comment text with
a star-slash in it ends the comment; the leftover text then swallows the next
declaration (that dropped --hot from ds-tokens.css).

Run: python tests/test_build_staging.py (needs rjsmin + rcssmin from
requirements-build.txt; the minify tests are skipped without them).
"""

import json
import gzip
import hashlib
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "src" / "OTGW-firmware" / "data"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import build  # noqa: E402 - after the sys.path change

try:
    import rcssmin  # noqa: F401
    import rjsmin  # noqa: F401
    HAVE_MINIFIERS = True
except ImportError:
    HAVE_MINIFIERS = False


def tree_hashes(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*")) if p.is_file()
    }


# TASK-1640: the pages are shipped as single gzipped files; their inputs are not.
PAGE_INPUTS = {
    "v2.html", "v2.js", "v2.css", "ds-tokens.css", "FSexplorer.html", "fsexplorer.css",
    "fonts/inter-400.woff2", "fonts/inter-700.woff2", "fonts/jetbrains-mono-400.woff2",
}
# TASK-1764: the language-menu flags are inlined into v2.html as data: URIs, so they are page inputs too.
PAGE_INPUTS |= {p.relative_to(DATA_DIR).as_posix() for p in (DATA_DIR / "flags").glob("*.svg")}
PAGES = {"v2.html.gz", "FSexplorer.html.gz"}
# TASK-1689 (ADR-221): the language packs, built from i18n/*.json at the repo root.
I18N_DIR = REPO_ROOT / "i18n"
PACKS = {f"i18n/{lang}.json.gz" for lang in json.loads((I18N_DIR / "packs.json").read_text(encoding="utf-8"))["local"]}  # TASK-3566: local packs only


@unittest.skipUnless(HAVE_MINIFIERS, "rjsmin/rcssmin not installed (requirements-build.txt)")
class TestStagingOnRealData(unittest.TestCase):
    """Stage the real data/ directory into a temp dir."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.staging = Path(cls.tmp.name) / "staging"
        cls.source_before = tree_hashes(DATA_DIR)
        cls.report, cls.pages = build.stage_data_dir(DATA_DIR, cls.staging, minify=True, i18n_dir=I18N_DIR)
        cls.source_after = tree_hashes(DATA_DIR)
        cls.staged = tree_hashes(cls.staging)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_source_untouched(self):
        self.assertEqual(self.source_before, self.source_after)

    def test_inputs_replaced_by_gzipped_pages(self):
        self.assertEqual(set(self.staged), (set(self.source_before) - PAGE_INPUTS) | PAGES | PACKS)
        self.assertEqual(set(self.pages), PAGES | PACKS)
        for name, size in self.pages.items():
            self.assertEqual(size, (self.staging / name).stat().st_size, name)

    def test_pages_are_inline_html(self):
        for name in PAGES:
            html = gzip.decompress((self.staging / name).read_bytes()).decode("utf-8")
            self.assertIn("<style>", html, name)
            self.assertIn("<script>", html, name)
            self.assertNotRegex(html, r'<link[^>]*rel="stylesheet"', name)
            self.assertNotRegex(html, r'<script[^>]*\ssrc=', name)

    def test_v2_page_carries_minified_assets(self):
        html = gzip.decompress((self.staging / "v2.html.gz").read_bytes()).decode("utf-8")
        # The inlined script is the minified v2.js, not the readable source.
        self.assertLess(len(html), sum((DATA_DIR / n).stat().st_size for n in ("v2.html", "v2.js", "v2.css", "ds-tokens.css")))

    def test_other_files_byte_identical(self):
        for rel, digest in self.staged.items():
            if rel not in PAGES | PACKS:
                self.assertEqual(digest, self.source_before[rel], f"{rel} changed in staging")

    def test_browser_assets_minified_and_smaller(self):
        minified = {rel for rel, _, _ in self.report}
        expected = {rel for rel in self.source_before if Path(rel).suffix in build.MINIFY_SUFFIXES}
        self.assertEqual(minified, expected)
        for rel, before, after in self.report:
            self.assertGreater(after, 0, rel)
            self.assertLess(after, before, f"{rel} did not shrink")


    def test_language_packs_gzipped_and_nothing_else_new(self):
        # ADR-221: nl and de packs as .json.gz; no other new gzip file in the image.
        self.assertEqual(PACKS, {"i18n/nl.json.gz", "i18n/de.json.gz", "i18n/el.json.gz"})  # TASK-1764 added el
        # TASK-3566 (ADR-360): remote packs (it) are not in the image; neither is the pack list.
        self.assertNotIn("i18n/it.json.gz", self.staged)
        self.assertFalse(any(Path(rel).name.startswith("packs.json") for rel in self.staged))
        for name in PACKS:
            src = (I18N_DIR / Path(name).stem).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(gzip.decompress((self.staging / name).read_bytes()), src, name)
        gz = {rel for rel in self.staged if rel.endswith(".gz")}
        self.assertEqual(gz, PAGES | PACKS)
        self.assertFalse(any(rel.startswith("i18n/") and not rel.endswith(".gz") for rel in self.staged))


class TestLanguagePackStaging(unittest.TestCase):
    def test_a_pack_that_is_not_a_json_object_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = Path(tmp) / "i18n"
            packs.mkdir()
            (packs / "packs.json").write_text('{"local": ["nl"], "remote": []}', encoding="utf-8")
            (packs / "nl.json").write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")
            (packs / "nl.json").write_text("{nav:", encoding="utf-8")
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")

    def _packs(self, tmp, listing, names):
        packs = Path(tmp) / "i18n"
        packs.mkdir()
        if listing is not None:
            (packs / "packs.json").write_text(listing, encoding="utf-8")
        for n in names:
            (packs / f"{n}.json").write_text('{"nav": {"home": "x"}}', encoding="utf-8")
        return packs

    def test_only_local_packs_are_staged(self):
        # TASK-3566 (ADR-360): a remote pack is published on GitHub Pages, never put in LittleFS.
        with tempfile.TemporaryDirectory() as tmp:
            packs = self._packs(tmp, '{"local": ["nl", "de"], "remote": ["it"]}', ["nl", "de", "it"])
            staged = build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")
            self.assertEqual(set(staged), {"i18n/nl.json.gz", "i18n/de.json.gz"})
            self.assertFalse((Path(tmp) / "staging" / "i18n" / "it.json.gz").exists())
            self.assertFalse((Path(tmp) / "staging" / "i18n" / "packs.json.gz").exists())

    def test_a_pack_missing_from_the_list_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = self._packs(tmp, '{"local": ["nl"], "remote": []}', ["nl", "it"])
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")

    def test_a_listed_pack_without_a_file_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = self._packs(tmp, '{"local": ["nl"], "remote": ["it"]}', ["nl"])
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")

    def test_a_pack_listed_twice_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = self._packs(tmp, '{"local": ["nl"], "remote": ["nl"]}', ["nl"])
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")

    def test_an_i18n_dir_without_the_pack_list_fails_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            packs = self._packs(tmp, None, ["nl"])
            with self.assertRaises(ValueError):
                build.webui_pages.stage_i18n_packs(packs, Path(tmp) / "staging")

    def test_no_i18n_dir_stages_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(build.webui_pages.stage_i18n_packs(Path(tmp) / "absent", Path(tmp) / "s"), {})


class TestStagingWithoutMinify(unittest.TestCase):
    def test_no_minify_still_builds_pages_and_copies_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            report, pages = build.stage_data_dir(DATA_DIR, staging, minify=False)
            self.assertEqual(report, [])
            self.assertEqual(set(pages), PAGES)
            source = tree_hashes(DATA_DIR)
            for name in PAGE_INPUTS:
                source.pop(name)
            staged = tree_hashes(staging)
            for name in PAGES | PACKS:  # the packs (if staged) come from i18n/, not from data/
                staged.pop(name, None)
            self.assertEqual(source, staged)


class TestStagingFailsLoud(unittest.TestCase):
    def test_empty_minifier_output_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "app.js").write_text("var a = 1;\n", encoding="utf-8")
            with mock.patch.object(build, "_minify_asset", return_value=b""):
                with self.assertRaises(RuntimeError):
                    build.stage_data_dir(src, Path(tmp) / "staging", minify=True)

    def test_prepare_exits_nonzero_on_minify_failure(self):
        with mock.patch.object(build, "stage_data_dir", side_effect=RuntimeError("boom")):
            with self.assertRaises(SystemExit) as ctx:
                build.prepare_filesystem_staging(REPO_ROOT, "esp32-combo", minify=True)
            self.assertEqual(ctx.exception.code, 1)

    def test_prepare_exits_nonzero_when_minifier_missing(self):
        with mock.patch.object(build, "stage_data_dir", side_effect=ImportError("No module named 'rjsmin'")):
            with self.assertRaises(SystemExit) as ctx:
                build.prepare_filesystem_staging(REPO_ROOT, "esp32-combo", minify=True)
            self.assertEqual(ctx.exception.code, 1)


class TestLittleFsBudget(unittest.TestCase):
    """TASK-1223.6: the shipped assets plus the runtime reserve must fit the
    LittleFS partition, or the build stops."""

    def test_budget_math(self):
        reserve = build.FS_RUNTIME_RESERVE_KIB
        self.assertIsNone(build.littlefs_budget_error(768 - reserve, 768 * 1024))
        error = build.littlefs_budget_error(768 - reserve + 4, 768 * 1024)
        self.assertIsNotNone(error)
        self.assertIn("4 KiB over", error)

    @unittest.skipUnless(build.find_mklittlefs(REPO_ROOT, "esp32-combo"), "mklittlefs not installed")
    def test_oversize_dummy_fails(self):
        target = "esp32-combo"
        partition = build.TARGETS[target]["fs_size"]
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big"
            big.mkdir()
            # Random bytes so nothing can shrink them; sized to the full partition.
            (big / "dummy.bin").write_bytes(os.urandom(partition))
            build._littlefs_min_cache.clear()
            with self.assertRaises(SystemExit) as ctx:
                build.enforce_littlefs_budget(REPO_ROOT, target, big)
            self.assertEqual(ctx.exception.code, 1)

    # TASK-1288: the shipped image is built from MINIFIED assets (ADR-190). Unminified they
    # legitimately exceed the partition, so without the minifiers this half would fail for
    # the wrong reason; it skips instead, like TestStagingOnRealData.
    @unittest.skipUnless(build.find_mklittlefs(REPO_ROOT, "esp32-combo"), "mklittlefs not installed")
    @unittest.skipUnless(HAVE_MINIFIERS, "rjsmin/rcssmin not installed (requirements-build.txt): "
                         "the budget only holds for minified assets, run from .build-venv")
    def test_real_assets_pass_the_budget(self):
        target = "esp32-combo"
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "staging"
            build.stage_data_dir(DATA_DIR, staging, minify=True)
            build._littlefs_min_cache.clear()
            self.assertTrue(build.enforce_littlefs_budget(REPO_ROOT, target, staging))

    def test_missing_mklittlefs_required_fails(self):
        with mock.patch.object(build, "find_mklittlefs", return_value=None):
            self.assertFalse(build.enforce_littlefs_budget(REPO_ROOT, "esp32-combo", DATA_DIR))
            with self.assertRaises(SystemExit):
                build.enforce_littlefs_budget(REPO_ROOT, "esp32-combo", DATA_DIR, required=True)


class TestCssCommentsCloseCleanly(unittest.TestCase):
    """TASK-1225: after removing CSS comments the way a browser does, no line
    may hold an odd number of double quotes. An odd count means a comment
    closed early and left a broken string behind."""

    def test_no_dangling_quotes_after_comment_strip(self):
        problems = []
        for css in sorted(DATA_DIR.rglob("*.css")):
            text = re.sub(r"/\*.*?\*/", "", css.read_text(encoding="utf-8"), flags=re.S)
            for lineno, line in enumerate(text.splitlines(), 1):
                if line.count('"') % 2:
                    problems.append(f"{css.name}: stripped line {lineno}: {line.strip()[:80]}")
        self.assertEqual(problems, [], "\n".join(problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
