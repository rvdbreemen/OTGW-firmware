#!/usr/bin/env python3
"""TASK-3944: offline fixture tests for scripts/check_release_publication.py.

The script is called with a fake source (no network): a baseline publication passes, and each check has
a red fixture: latest tag, release assets, flash-zip sha256, Pages channels, Pages manifest, /update
source, and the three README branch checks. Also checks the exit code through main().
Run: python tests/test_check_release_publication_3944.py
"""
import copy
import hashlib
import io
import json
import sys
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import check_release_publication as mod  # noqa: E402

TAG = "v2.0.0"
SLUG = "rvdbreemen/OTGW-firmware"
API = "https://api.test"
PAGES = "https://pages.test/OTGW-firmware/"
RAW = "https://raw.test/rvdbreemen/OTGW-firmware"
ZIP_NAME = "OTGW-firmware-esp32-combo-2.0.0+abc1234-flash.zip"
APP_NAME = "OTGW-firmware-esp32-combo-2.0.0+abc1234.ino.bin"
FS_NAME = "OTGW-firmware-esp32-combo-2.0.0+abc1234.littlefs.bin"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class FakeSource:
    def __init__(self, js=None, text=None, raw=None, stable_1x="v1.8.0"):
        self.json = js or {}
        self.text = text or {}
        self.bytes = raw or {}
        self.stable_1x = stable_1x

    def get_json(self, url):
        return copy.deepcopy(self.json[url])

    def get_text(self, url):
        return self.text[url]

    def get_bytes(self, url):
        return self.bytes[url]

    def latest_stable_1x(self):
        return self.stable_1x


def zip_bytes(app=b"app image", fs=b"fs image"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(APP_NAME, app)
        z.writestr(FS_NAME, fs)
    return b.getvalue()


def readme_2x(tag=TAG, stable_1x="v1.8.0"):
    return (f"# OTGW-firmware {tag}\n\n"
            f"- ESP8266: latest stable [v{stable_1x[1:]}](https://github.com/{SLUG}/releases/tag/{stable_1x}).\n"
            f"- ESP32-S3: current stable release ({tag}); see [release notes](https://github.com/{SLUG}/releases/tag/{tag}).\n\n"
            "## What's New\nHistory mentions v1.7.11 only in this changelog section.\n")


def readme_1x(stable_1x="v1.8.0"):
    return ("# OTGW-firmware (ESP8266)\n\n"
            f"> The latest stable 1.x release is [{stable_1x}](https://github.com/{SLUG}/releases/tag/{stable_1x}).\n"
            f"> ESP32-S3: [{TAG}](https://github.com/{SLUG}/releases/tag/{TAG}).\n\n"
            "## What was new\nv1.8.0 followed v1.7.11.\n")


def baseline():
    app, fs = b"app image", b"fs image"
    z = zip_bytes(app, fs)
    static = ["capture-mqtt-debug-macos.sh", "capture-mqtt-debug.bat", "capture-mqtt-debug.sh",
              "otgw_capture.py", "paho_mqtt-2.1.0-py3-none-any.whl", "sat_log_to_csv.py"]
    names = static + [ZIP_NAME, "OTGW-firmware-esp32-combo-2.0.0+abc1234-merged-full.bin",
                      "OTGW-firmware-esp32-combo-2.0.0+abc1234.elf", "OTGW-safeboot-2.0.0+abc1234.bin"]
    sums = {n: sha((z if n == ZIP_NAME else ("content " + n).encode())) for n in names}
    sums_text = "".join(f"{h}  {n}\n" for n, h in sums.items())
    asset_url = lambda n: f"https://assets.test/{n}"
    assets = [{"name": n, "browser_download_url": asset_url(n)} for n in names + ["SHA256SUMS"]]
    js = {
        f"{API}/repos/{SLUG}/releases/latest": {"tag_name": TAG},
        f"{API}/repos/{SLUG}/releases/tags/{TAG}": {"tag_name": TAG, "draft": False, "prerelease": False, "assets": assets},
        f"{PAGES}channels.json": {"schema": 1, "stable": {"tag": TAG, "version": "2.0.0", "manifest": f"releases/{TAG}/manifest.json"}, "beta": None},
        f"{PAGES}releases/{TAG}/manifest.json": {"schema": 1, "tag": TAG, "version": "2.0.0", "channel": "stable", "prerelease": False,
            "files": [{"role": "app", "name": "app.bin", "size": len(app), "sha256": sha(app)},
                      {"role": "fs", "name": "fs.bin", "size": len(fs), "sha256": sha(fs)}]},
    }
    text = {asset_url("SHA256SUMS"): sums_text,
            f"{RAW}/dev/README.md": readme_2x(),
            f"{RAW}/release/2.x/README.md": readme_2x(),
            f"{RAW}/release/1.x/README.md": readme_1x()}
    raw = {asset_url(ZIP_NAME): z}
    return FakeSource(js, text, raw)


class PublicationGate(unittest.TestCase):
    def setUp(self):
        self.s = baseline()

    def check(self, **kw):
        kw.setdefault("api", API)
        kw.setdefault("slug", SLUG)
        kw.setdefault("pages", PAGES)
        kw.setdefault("raw", RAW)
        kw.setdefault("stable_1x", "v1.8.0")
        return mod.check_publication(TAG, self.s, **kw)

    def fails(self, needle):
        r = self.check()
        self.assertFalse(r.ok)
        self.assertTrue(any(l.startswith("[FAIL]") and needle in l for l in r.lines), r.lines)
        return r

    def test_baseline_passes(self):
        r = self.check()
        self.assertTrue(r.ok, r.lines)
        self.assertEqual(len(r.lines), 11)
        self.assertTrue(all(l.startswith("[PASS]") for l in r.lines), r.lines)
        self.assertIn("10/10 checks passed", r.lines[-1])

    def test_latest_release_must_be_tag(self):
        self.s.json[f"{API}/repos/{SLUG}/releases/latest"]["tag_name"] = "v2.0.1"
        self.fails("GitHub release latest")

    def test_assets_must_match_sha256sums_list(self):
        self.s.json[f"{API}/repos/{SLUG}/releases/tags/{TAG}"]["assets"].append({"name": "loose.ino.bin", "browser_download_url": "https://assets.test/loose"})
        self.fails("GitHub release assets")

    def test_flash_zip_sha256_must_match_recorded(self):
        url = "https://assets.test/SHA256SUMS"
        self.s.text[url] = self.s.text[url].replace(sha(self.s.bytes["https://assets.test/" + ZIP_NAME])[:8], "0" * 8, 1)
        self.fails("flash zip")

    def test_expect_zip_sha256_is_checked(self):
        r = mod.check_publication(TAG, self.s, api=API, slug=SLUG, pages=PAGES, raw=RAW, stable_1x="v1.8.0",
                                  expect_zip_sha256="0" * 64)
        self.assertFalse(r.ok)
        self.assertTrue(any(l.startswith("[FAIL]") and "flash zip" in l for l in r.lines), r.lines)
        # the positive call with the real sha still passes
        r = mod.check_publication(TAG, self.s, api=API, slug=SLUG, pages=PAGES, raw=RAW, stable_1x="v1.8.0",
                                  expect_zip_sha256=sha(self.s.bytes["https://assets.test/" + ZIP_NAME]))
        self.assertTrue(r.ok, r.lines)

    def test_pages_channels_stable_must_be_tag(self):
        self.s.json[f"{PAGES}channels.json"]["stable"] = None
        r = self.fails("GitHub Pages channels.json")
        self.assertTrue(any(l.startswith("[FAIL]") and "/update GitHub source" in l for l in r.lines), r.lines)

    def test_pages_manifest_must_match_release_images(self):
        self.s.json[f"{PAGES}releases/{TAG}/manifest.json"]["files"][0]["sha256"] = "0" * 64
        self.fails("GitHub Pages manifest")

    def test_readme_dev_must_not_be_stale(self):
        self.s.text[f"{RAW}/dev/README.md"] = readme_2x(tag="v1.7.11")
        self.fails("README dev")

    def test_readme_release_2x_must_not_use_releases_latest(self):
        self.s.text[f"{RAW}/release/2.x/README.md"] = readme_2x() + "\nSee [latest](https://github.com/x/y/releases/latest).\n"
        self.fails("README release/2.x")

    def test_readme_release_1x_must_point_at_v1_tag(self):
        t = self.s.text[f"{RAW}/release/1.x/README.md"].replace("v1.8.0", "v1.7.11")
        self.s.text[f"{RAW}/release/1.x/README.md"] = t
        self.fails("README release/1.x")

    def test_main_returns_zero_on_pass_and_one_on_fail(self):
        with mock.patch.object(mod, "LiveSource", side_effect=lambda **kw: self.s):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(mod.main(["--tag", TAG, "--stable-1x", "v1.8.0", "--api-url", API, "--pages-url", PAGES, "--raw-url", RAW]), 0)
            self.assertIn("[PASS] publication completeness", out.getvalue())
            self.s.json[f"{API}/repos/{SLUG}/releases/latest"]["tag_name"] = "v1.7.11"
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(mod.main(["--tag", TAG, "--stable-1x", "v1.8.0", "--api-url", API, "--pages-url", PAGES, "--raw-url", RAW]), 1)
            self.assertIn("[FAIL] publication completeness", out.getvalue())

    def test_invalid_tag_exits_one_without_network(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(mod.main(["--tag", "2.0.0"]), 1)
        self.assertIn("[FAIL]", out.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
