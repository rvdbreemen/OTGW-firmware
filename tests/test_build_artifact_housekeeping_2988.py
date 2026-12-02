#!/usr/bin/env python3
"""TASK-2988: build.py keeps what it must keep and survives a rebuild of the same githash.

Three defects, each shown on the REAL build.py functions (they run on temporary directories, config.BUILD_DIR is patched; no build, no PlatformIO):
  1. rename_build_artifacts(): Path.rename() raises FileExistsError [WinError 183] on Windows when build/ already holds the versioned name
     (a rebuild of the same githash, e.g. two builds that differ only in a -D flag). The new artifact must replace the old one.
  2. consolidate_build_artifacts(): "Remove empty subdirectories" called shutil.rmtree() on EVERY subdirectory, so build/heapab-x/ with saved
     artifacts was deleted. A non-empty subdirectory stays; an empty one (also nested empty ones) is still removed.
  3. create_build_directory(): a failed clean only warned, so a locked or left-over versioned artifact survived and looked new. Everything that can
     be removed is removed file by file; a left-over ARTIFACT (.bin .elf .zip) stops the build with the file names, a left-over log does not.
Old-vs-fix: python tests/test_build_artifact_housekeeping_2988.py is red on the build.py of origin/dev (ea6f458ef) and green on the change.
Run: python tests/test_build_artifact_housekeeping_2988.py
"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import build  # noqa: E402

TARGET = "esp32-combo"
SLUG = build.asset_slug(TARGET)
SEMVER = "2.0.0-beta.999+abc1234"


class Tmp(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.build = self.root / "build"
        self.build.mkdir()
        self.temp = self.root / "tmp"
        self.temp.mkdir()
        p1 = mock.patch.object(build.config, "BUILD_DIR", self.build)
        p2 = mock.patch.object(build.config, "TEMP_DIR", self.temp)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)
        self.addCleanup(self._td.cleanup)

    def put(self, rel, text="x"):
        p = self.build / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p


class RenameSameVersion(Tmp):
    def test_a_rebuild_of_the_same_version_replaces_the_old_artifacts(self):
        for ext in (".ino.bin", ".littlefs.bin", ".elf"):
            self.put(f"OTGW-firmware-{SLUG}{ext}", "NEW")                       # fresh from this build
            self.put(f"OTGW-firmware-{SLUG}-{SEMVER}{ext}", "OLD")              # left by the build of the same githash
        renamed = build.rename_build_artifacts(self.root, SEMVER, TARGET)
        self.assertEqual(len(renamed), 3)
        for ext in (".ino.bin", ".littlefs.bin", ".elf"):
            self.assertEqual((self.build / f"OTGW-firmware-{SLUG}-{SEMVER}{ext}").read_text(encoding="utf-8"), "NEW", ext)
            self.assertFalse((self.build / f"OTGW-firmware-{SLUG}{ext}").exists(), ext)

    def test_the_first_build_of_a_version_still_renames(self):
        self.put(f"OTGW-firmware-{SLUG}.ino.bin", "NEW")
        build.rename_build_artifacts(self.root, SEMVER, TARGET)
        self.assertTrue((self.build / f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin").exists())


class ConsolidateKeepsDirectories(Tmp):
    def run_consolidate(self):
        build.consolidate_build_artifacts(self.root, TARGET)

    def test_a_non_empty_subdirectory_survives_with_its_files(self):
        saved = self.put("heapab-nodelay0/OTGW-firmware-esp32-combo-2.0.0-x.bin", "SAVED")
        self.run_consolidate()
        self.assertTrue(saved.exists(), "the saved artifact of an earlier build was deleted")
        self.assertEqual(saved.read_text(encoding="utf-8"), "SAVED")

    def test_empty_subdirectories_are_removed_also_nested(self):
        (self.build / "empty").mkdir()
        (self.build / "nest" / "deeper").mkdir(parents=True)
        self.run_consolidate()
        self.assertFalse((self.build / "empty").exists())
        self.assertFalse((self.build / "nest").exists())

    def test_a_firmware_bin_in_a_subdirectory_is_still_moved_to_the_root_and_the_dir_goes(self):
        self.put("sub/OTGW-firmware.ino.bin", "FW")
        self.run_consolidate()
        self.assertEqual((self.build / "OTGW-firmware.ino.bin").read_text(encoding="utf-8"), "FW")
        self.assertFalse((self.build / "sub").exists())


class CleanFailureReportsLeftovers(Tmp):
    def locked(self, *names):
        real_unlink = Path.unlink

        def fake(path, *a, **k):
            if path.name in names:
                raise PermissionError(32, "The process cannot access the file because it is being used by another process")
            return real_unlink(path, *a, **k)
        return mock.patch.object(Path, "unlink", fake)

    def test_a_locked_stale_artifact_stops_the_build_and_is_named(self):
        self.put(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin", "STALE")
        self.put("logs/build-1.log", "log")
        out = io.StringIO()
        with self.locked(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin"), mock.patch("sys.stdout", out):
            with self.assertRaises(SystemExit) as cm:
                build.create_build_directory(self.root)
        self.assertNotEqual(cm.exception.code, 0)
        self.assertIn(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin", out.getvalue())
        self.assertFalse((self.build / "logs" / "build-1.log").exists(), "everything that can go is removed, file by file")

    def test_a_locked_log_does_not_stop_the_build(self):
        self.put("logs/build-1.log", "log")
        self.put(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin", "STALE")
        with self.locked("build-1.log"), mock.patch("sys.stdout", io.StringIO()):
            got = build.create_build_directory(self.root)
        self.assertEqual(got, self.build)
        self.assertFalse((self.build / f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin").exists(), "the stale artifact is gone")
        self.assertTrue((self.build / "logs" / "build-1.log").exists())

    def test_a_clean_directory_is_emptied(self):
        self.put("a.bin"); self.put("sub/b.elf")
        with mock.patch("sys.stdout", io.StringIO()):
            build.create_build_directory(self.root)
        self.assertEqual(list(self.build.iterdir()), [])


class RenameBlockedByAReader(Tmp):
    def test_a_held_target_stops_the_build_with_a_clear_message_not_a_traceback(self):
        self.put(f"OTGW-firmware-{SLUG}.ino.bin", "NEW")
        self.put(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin", "OLD")
        out = io.StringIO()

        def held(path, target):
            raise PermissionError(32, "The process cannot access the file because it is being used by another process")
        with mock.patch.object(Path, "replace", held), mock.patch("sys.stdout", out), mock.patch("sys.stderr", out):
            with self.assertRaises(SystemExit) as cm:
                build.rename_build_artifacts(self.root, SEMVER, TARGET)
        self.assertNotEqual(cm.exception.code, 0)
        self.assertIn(f"OTGW-firmware-{SLUG}-{SEMVER}.ino.bin", out.getvalue())
        self.assertIn("Close whatever holds it", out.getvalue())


@unittest.skipUnless(os.name == "nt", "directory junctions are a Windows thing")
class CleanDoesNotFollowJunctions(Tmp):
    def test_a_junction_in_build_is_removed_but_its_target_is_never_entered(self):
        outside = self.root / "outside"
        outside.mkdir()
        keep = outside / "precious.bin"
        keep.write_text("KEEP", encoding="utf-8")
        link = self.build / "link"
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("cannot create a junction here: " + r.stdout + r.stderr)
        self.put("a.bin")
        with mock.patch("sys.stdout", io.StringIO()):
            build.create_build_directory(self.root)
        self.assertTrue(keep.exists(), "the clean followed the junction and deleted a file outside build/")
        self.assertEqual(list(self.build.iterdir()), [])

    def test_a_junction_nested_in_a_subdirectory_is_not_followed_either(self):
        outside = self.root / "outside2"
        outside.mkdir()
        keep = outside / "precious.bin"
        keep.write_text("KEEP", encoding="utf-8")
        (self.build / "sub").mkdir()
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.build / "sub" / "link"), str(outside)], capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("cannot create a junction here")
        with mock.patch("sys.stdout", io.StringIO()):
            build.create_build_directory(self.root)
        self.assertTrue(keep.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
