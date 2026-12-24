#!/usr/bin/env python3
"""TASK-3240 / ADR-321: the release manifest, channels.json and the publish gate (scripts/release_manifest.py).

Everything runs against a temporary directory that stands in for the Pages branch; nothing talks to GitHub.
  1. The schema is pinned by the fixtures of docs/design/oneclick-manifest-schema.md (AC5).
  2. Publishing writes the images and the manifest and then re-reads them: a corrupted file, a missing file, a missing
     manifest and a channels.json that points nowhere are refused (AC1, AC6); the real files pass.
  3. Only the newest release per channel is kept.
  4. Mutants: a gate that does not compare the hash, or the size, or the channels link must make a test here fail.
"""
import copy
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "release_manifest.py"
FIX = ROOT / "tests" / "fixtures" / "oneclick"
APP = b"fixture app image"
FS = b"fixture fs image"


def load(path=SCRIPT, name="release_manifest"):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rm = load()


def good_manifest():
    return json.loads((FIX / "manifest-good.json").read_text(encoding="utf-8"))


class Schema(unittest.TestCase):
    def test_fixtures_are_valid(self):
        rm.validate_manifest(good_manifest())
        rm.validate_channels(json.loads((FIX / "channels-good.json").read_text(encoding="utf-8")))

    def test_fixture_hashes_are_those_of_the_documented_bytes(self):
        m = good_manifest()
        by = {f["role"]: f for f in m["files"]}
        self.assertEqual(by["app"]["sha256"], hashlib.sha256(APP).hexdigest())
        self.assertEqual(by["app"]["size"], len(APP))
        self.assertEqual(by["fs"]["sha256"], hashlib.sha256(FS).hexdigest())
        self.assertEqual(by["fs"]["size"], len(FS))

    def test_required_fields_are_pinned(self):
        self.assertEqual(set(good_manifest()), {"schema", "version", "tag", "githash", "channel", "prerelease", "release_url",
                                                 "target", "partition_layout", "needs_usb_from", "files"})
        for k in ("schema", "version", "tag", "githash", "channel", "prerelease", "release_url", "target",
                  "partition_layout", "needs_usb_from", "files"):
            m = good_manifest()
            del m[k]
            with self.subTest(missing=k), self.assertRaises(rm.ManifestError):
                rm.validate_manifest(m)

    def test_invalid_manifests_are_refused(self):
        def mut(f):
            m = good_manifest()
            f(m)
            return m
        bad = {
            "schema 2": mut(lambda m: m.update(schema=2)),
            "unknown channel": mut(lambda m: m.update(channel="nightly")),
            "prerelease disagrees with channel": mut(lambda m: m.update(prerelease=False)),
            "tag is not v+version": mut(lambda m: m.update(tag="2.0.0-beta.532")),
            "githash not hex": mut(lambda m: m.update(githash="XYZ")),
            "needs_usb_from not a string": mut(lambda m: m.update(needs_usb_from=5)),
            "sha256 uppercase": mut(lambda m: m["files"][0].update(sha256=m["files"][0]["sha256"].upper())),
            "sha256 short": mut(lambda m: m["files"][0].update(sha256="ab" * 10)),
            "size zero": mut(lambda m: m["files"][0].update(size=0)),
            "size is a string": mut(lambda m: m["files"][0].update(size="17")),
            "name with a slash": mut(lambda m: m["files"][0].update(name="../app.bin")),
            "unknown role": mut(lambda m: m["files"][0].update(role="boot")),
            "duplicate role": mut(lambda m: m["files"][1].update(role="app")),
            "only one file": mut(lambda m: m.update(files=m["files"][:1])),
        }
        for why, m in bad.items():
            with self.subTest(why), self.assertRaises(rm.ManifestError):
                rm.validate_manifest(m)

    def test_unknown_extra_field_is_ignored(self):
        m = good_manifest()
        m["future"] = {"x": 1}
        rm.validate_manifest(m)

    def test_channels_must_be_object_or_null(self):
        for c in ({"schema": 1, "stable": 3, "beta": None}, {"schema": 1, "stable": None}, {"schema": 2, "stable": None, "beta": None},
                  {"schema": 1, "stable": {"version": "2.0.0", "tag": "v2.0.0"}, "beta": None}):
            with self.subTest(c), self.assertRaises(rm.ManifestError):
                rm.validate_channels(c)


class Publish(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="oneclick_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = self.tmp / "build"
        self.src.mkdir()
        (self.src / "a.ino.bin").write_bytes(APP)
        (self.src / "f.littlefs.bin").write_bytes(FS)
        self.pages = self.tmp / "pages"
        self.pages.mkdir()

    def pub(self, mod=rm, version="2.0.0-beta.532", channel="beta", app=None, fs=None, **kw):
        return mod.publish(self.pages, version=version, githash="dd9cb0a", channel=channel,
                           release_url=f"https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v{version}",
                           partition_layout="safeboot3", needs_usb_from=None,
                           app_path=app or self.src / "a.ino.bin", fs_path=fs or self.src / "f.littlefs.bin", **kw)

    def test_publish_writes_the_layout_and_the_manifest_matches_the_files(self):
        m = self.pub()
        d = self.pages / "releases" / "v2.0.0-beta.532"
        self.assertEqual((d / "app.bin").read_bytes(), APP)
        self.assertEqual((d / "fs.bin").read_bytes(), FS)
        on_disk = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk, m)
        self.assertEqual(on_disk, good_manifest())            # the fixture is what the script writes for these bytes
        ch = json.loads((self.pages / "channels.json").read_text(encoding="utf-8"))
        self.assertEqual(ch["beta"]["manifest"], "releases/v2.0.0-beta.532/manifest.json")
        self.assertIsNone(ch["stable"])
        rm.verify_published(self.pages, "v2.0.0-beta.532")      # green on the real files

    def test_gate_refuses_a_corrupted_image(self):
        self.pub()
        p = self.pages / "releases" / "v2.0.0-beta.532" / "app.bin"
        p.write_bytes(b"fixture app imagX")                      # same size, one byte differs
        with self.assertRaises(rm.ManifestError) as c:
            rm.verify_published(self.pages, "v2.0.0-beta.532")
        self.assertIn("sha256", str(c.exception))

    def test_gate_refuses_a_wrong_size(self):
        self.pub()
        p = self.pages / "releases" / "v2.0.0-beta.532" / "fs.bin"
        p.write_bytes(FS + b"!")
        with self.assertRaises(rm.ManifestError) as c:
            rm.verify_published(self.pages, "v2.0.0-beta.532")
        self.assertIn("size", str(c.exception))

    def test_gate_refuses_a_missing_image(self):
        self.pub()
        (self.pages / "releases" / "v2.0.0-beta.532" / "fs.bin").unlink()
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532")

    def test_gate_refuses_a_release_without_manifest(self):
        self.pub()
        (self.pages / "releases" / "v2.0.0-beta.532" / "manifest.json").unlink()
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532")
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.999")   # never published

    def test_gate_refuses_a_channels_json_that_names_another_release(self):
        self.pub()
        ch = self.pages / "channels.json"
        c = json.loads(ch.read_text(encoding="utf-8"))
        c["beta"] = {"version": "2.0.0-beta.111", "tag": "v2.0.0-beta.111", "manifest": "releases/v2.0.0-beta.111/manifest.json"}
        ch.write_text(json.dumps(c), encoding="utf-8")
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532")

    def test_gate_refuses_a_channels_json_that_does_not_name_the_release(self):
        self.pub()
        (self.pages / "channels.json").write_text(json.dumps({"schema": 1, "stable": None, "beta": None}), encoding="utf-8")
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532")

    def test_publish_refuses_an_unreadable_source_before_writing(self):
        with self.assertRaises(rm.ManifestError):
            self.pub(app=self.src / "missing.bin")
        self.assertFalse((self.pages / "releases").exists())

    def test_only_the_newest_release_per_channel_is_kept(self):
        self.pub(version="2.0.0-beta.531")
        self.pub(version="2.0.0-beta.532")
        self.pub(version="2.0.0", channel="stable")
        names = sorted(p.name for p in (self.pages / "releases").iterdir())
        self.assertEqual(names, ["v2.0.0", "v2.0.0-beta.532"])
        ch = json.loads((self.pages / "channels.json").read_text(encoding="utf-8"))
        self.assertEqual(ch["stable"]["tag"], "v2.0.0")
        self.assertEqual(ch["beta"]["tag"], "v2.0.0-beta.532")

    def test_label_is_written_and_gone_at_the_next_release_without_one(self):      # TASK-3824
        def beta():
            return json.loads((self.pages / "channels.json").read_text(encoding="utf-8"))["beta"]
        self.pub(version="2.0.0-beta.531", label="RC3")
        self.assertEqual(beta()["label"], "RC3")
        self.pub(version="2.0.0-beta.532")
        self.assertNotIn("label", beta())

    def test_a_wrong_label_is_refused_before_writing(self):      # TASK-3824
        for bad in ("RC", "RC123", "rc3", "<b>RC3</b>", "RC3\n"):
            with self.subTest(bad), self.assertRaises(rm.ManifestError):
                self.pub(label=bad)
        self.assertEqual(list(self.pages.iterdir()), [])

    def test_publish_files_are_only_images_and_manifests(self):
        self.pub()
        found = sorted(str(p.relative_to(self.pages)).replace("\\", "/") for p in self.pages.rglob("*") if p.is_file())
        self.assertEqual(found, ["channels.json", "releases/v2.0.0-beta.532/app.bin", "releases/v2.0.0-beta.532/fs.bin",
                                 "releases/v2.0.0-beta.532/manifest.json"])


class RemotePacks(Publish):
    """TASK-3566 (ADR-362): language packs that are not on LittleFS are published next to the images, as
    releases/<tag>/i18n/<lang>.json, and the gate re-reads them."""
    PACK = {"nav": {"home": "Panoramica"}}

    def packs(self):
        return {"it": (json.dumps(self.PACK, ensure_ascii=False, indent=2) + "\n").encode("utf-8")}

    def test_publish_writes_the_remote_packs_and_the_gate_reads_them(self):
        self.pub(i18n_packs=self.packs())
        p = self.pages / "releases" / "v2.0.0-beta.532" / "i18n" / "it.json"
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")), self.PACK)
        rm.verify_published(self.pages, "v2.0.0-beta.532", i18n_langs=["it"])

    def test_gate_refuses_a_missing_pack(self):
        self.pub(i18n_packs=self.packs())
        (self.pages / "releases" / "v2.0.0-beta.532" / "i18n" / "it.json").unlink()
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532", i18n_langs=["it"])

    def test_gate_refuses_a_pack_that_is_not_an_object(self):
        self.pub(i18n_packs=self.packs())
        (self.pages / "releases" / "v2.0.0-beta.532" / "i18n" / "it.json").write_text("[1]", encoding="utf-8")
        with self.assertRaises(rm.ManifestError):
            rm.verify_published(self.pages, "v2.0.0-beta.532")

    def test_publish_refuses_a_bad_pack_before_writing(self):
        with self.assertRaises(rm.ManifestError):
            self.pub(i18n_packs={"it": b"{nav:"})
        self.assertFalse((self.pages / "channels.json").exists())
        with self.assertRaises(rm.ManifestError):
            self.pub(i18n_packs={"../x": b"{}"})

    def test_packs_go_with_their_release(self):
        self.pub(version="2.0.0-beta.531", i18n_packs=self.packs())
        self.pub(version="2.0.0-beta.532", i18n_packs=self.packs())
        self.assertFalse((self.pages / "releases" / "v2.0.0-beta.531").exists())
        self.assertTrue((self.pages / "releases" / "v2.0.0-beta.532" / "i18n" / "it.json").is_file())

    def test_remote_packs_read_from_the_commit(self):
        # The real repository: packs.json at HEAD names it as remote.
        import subprocess
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        got = rm.read_remote_packs(ROOT, head)
        listed = json.loads(subprocess.run(["git", "show", f"{head}:i18n/packs.json"], cwd=ROOT, capture_output=True,
                                           text=True, encoding="utf-8").stdout or '{"remote": []}')["remote"]
        self.assertEqual(sorted(got), sorted(listed))
        for lang, data in got.items():
            self.assertIsInstance(json.loads(data.decode("utf-8")), dict, lang)

    def test_a_commit_without_a_pack_list_has_no_remote_packs(self):
        import subprocess
        old = subprocess.run(["git", "rev-list", "--max-count=1", "HEAD", "--", "i18n/de.json"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip()
        first = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H", "--", "i18n/packs.json"], cwd=ROOT,
                               capture_output=True, text=True).stdout.split()
        if first:
            old = subprocess.run(["git", "rev-parse", first[-1] + "^"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        self.assertEqual(rm.read_remote_packs(ROOT, old), {})


class NeedsUsb(unittest.TestCase):
    """needs_usb_from is the oldest version that can take the release over WiFi: running < needs_usb_from means USB."""

    def test_comparison_is_strictly_lower(self):
        n = "2.0.0-beta.505"
        self.assertTrue(rm.needs_usb("2.0.0-beta.504", n))      # "beta.504 or older: USB only"
        self.assertTrue(rm.needs_usb("2.0.0-beta.99", n))       # numeric, not text, comparison
        self.assertFalse(rm.needs_usb("2.0.0-beta.505", n))     # equal: WiFi (a `<=` would say USB)
        self.assertFalse(rm.needs_usb("2.0.0-beta.506", n))
        self.assertFalse(rm.needs_usb("2.0.0", n))              # a release is higher than its betas
        self.assertTrue(rm.needs_usb("2.0.0-beta.504+abc1234", n))   # the build part is ignored
        self.assertFalse(rm.needs_usb("2.0.0-beta.505+abc1234", n))

    def test_null_means_never(self):
        self.assertFalse(rm.needs_usb("1.0.0", None))
        self.assertFalse(rm.needs_usb("2.0.0-beta.1", None))

    def test_release_vs_beta(self):
        self.assertTrue(rm.needs_usb("2.0.0-beta.532", "2.0.0"))
        self.assertTrue(rm.needs_usb("1.9.9", "2.0.0-beta.1"))
        self.assertFalse(rm.needs_usb("2.1.0", "2.0.0"))

    def test_unreadable_version_is_refused(self):
        with self.assertRaises(rm.ManifestError):
            rm.needs_usb("banana", "2.0.0")


MUTANTS = [
    ("gate skips the sha256 comparison", "MUT_SHA", "test_gate_refuses_a_corrupted_image"),
    ("gate skips the size comparison", "MUT_SIZE", "test_gate_refuses_a_wrong_size"),
    ("gate skips the channels link", "MUT_CHANNELS", "test_gate_refuses_a_channels_json_that_names_another_release"),
    ("gate skips the file existence", "MUT_EXISTS", "test_gate_refuses_a_missing_image"),
    ("needs_usb uses <= instead of <", "MUT_USB", "test_comparison_is_strictly_lower"),
]
REPLACEMENT = {"MUT_USB": "return not _less(needs_usb_from, running)"}   # running <= needs_usb_from


class Mutants(unittest.TestCase):
    """The marked lines of the script (`# gate:<id>`) are replaced by `pass`; the matching gate test must then fail."""

    def test_each_mutant_is_caught(self):
        src = SCRIPT.read_text(encoding="utf-8")
        for why, ident, test in MUTANTS:
            with self.subTest(why):
                lines = src.splitlines()
                idx = [i for i, l in enumerate(lines) if f"# gate:{ident}" in l]
                self.assertEqual(len(idx), 1, f"the mutation point '# gate:{ident}' must exist once in {SCRIPT.name}")
                indent = lines[idx[0]][: len(lines[idx[0]]) - len(lines[idx[0]].lstrip())]
                lines[idx[0]] = indent + REPLACEMENT.get(ident, "pass") + "  # mutant"
                d = Path(tempfile.mkdtemp(prefix="oneclick_mut_"))
                try:
                    mp = d / "release_manifest_mut.py"
                    mp.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    mod = load(mp, "release_manifest_mut")
                    caught = self._run_with(mod, test)
                    self.assertTrue(caught, f"mutant '{why}' is not caught by {test}")
                finally:
                    shutil.rmtree(d, True)

    def _run_with(self, mod, test):
        """True when the gate test fails against the mutant module (the gate no longer refuses)."""
        global rm
        orig = rm
        rm = mod
        try:
            res = unittest.TestResult()
            unittest.TestSuite([(NeedsUsb if test in NeedsUsb.__dict__ else Publish)(test)]).run(res)
            return bool(res.failures or res.errors)
        finally:
            rm = orig
            sys.modules["release_manifest"] = orig


if __name__ == "__main__":
    unittest.main(verbosity=2)
