#!/usr/bin/env python3
"""Tests for scripts/cleanup_cdp_profiles.py: the leftover headless-Chrome profile dirs (%TEMP%/otgw-cdp-*).

The script must skip a profile dir that a running process still names on its command line (per directory, not
"no chrome.exe anywhere"), remove the others older than the age floor (default 24 h), keep --dry-run, and delete
nothing when the process list cannot be read.

Two layers:
  * ScriptWithFakeProcessList imports the script and hands run() a fake process list.
  * ScriptAsProcess runs the real script as a subprocess against a scratch TEMP, with a real process that carries
    --user-data-dir=<dir> on its command line, so the real process lister is exercised too.
The old script was a flat file that deletes when it is imported, so it is never imported here unless it has run().

Run: python tests/test_cleanup_cdp_profiles.py
"""
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "cleanup_cdp_profiles.py"
HOUR = 3600


def load_script():
    src = SCRIPT.read_text(encoding="utf-8")
    if "def run(" not in src:
        raise AssertionError("scripts/cleanup_cdp_profiles.py has no run() entry point: it is the old flat script that "
                             "deletes on import, so it is not imported")
    spec = importlib.util.spec_from_file_location("cleanup_cdp_profiles", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_dir(root, name, age_hours):
    """A profile dir with one file in it, its mtime set age_hours into the past (file first, then the dir mtime)."""
    d = Path(root) / name
    d.mkdir()
    (d / "Local State").write_text("{}", encoding="utf-8")
    t = time.time() - age_hours * HOUR
    os.utime(d, (t, t))
    return d


def would_remove(text):
    return sorted(m.group(1) for m in re.finditer(r"^would remove (?:.*[\\/])?(otgw-cdp-\S+)$", text, re.M))


def in_use(text):
    return sorted(m.group(1) for m in re.finditer(r"^skip \(in use\) (?:.*[\\/])?(otgw-cdp-\S+)$", text, re.M))


class ScriptWithFakeProcessList(unittest.TestCase):
    def setUp(self):
        self.mod = load_script()
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def run_script(self, cmdlines, **kw):
        out = io.StringIO()
        provider = cmdlines if callable(cmdlines) else (lambda: cmdlines)
        rc = self.mod.run(self.root, list_cmdlines=provider, out=out, **kw)
        return rc, out.getvalue()

    def test_dry_run_lists_the_five_old_dirs_and_not_the_one_a_live_process_names(self):
        old = [f"otgw-cdp-ui-old{i}" for i in range(5)]
        for n in old:
            make_dir(self.root, n, 72)
        live = make_dir(self.root, "otgw-cdp-ui-live01", 0.05)
        rc, text = self.run_script([f"chrome.exe --headless --user-data-dir={live} about:blank"], dry_run=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(would_remove(text), sorted(old), text)
        self.assertNotIn("live01", "\n".join(l for l in text.splitlines() if l.startswith("would remove")), text)
        self.assertTrue(all((Path(self.root) / n).exists() for n in old + ["otgw-cdp-ui-live01"]), "dry run removed something")

    def test_a_dir_older_than_the_floor_is_kept_when_a_process_names_it_and_removed_once_none_does(self):
        gone = make_dir(self.root, "otgw-cdp-ui-gone01", 72)
        held = make_dir(self.root, "otgw-cdp-ui-held01", 72)
        rc, text = self.run_script([f'"C:\\x\\chrome.exe" --user-data-dir="{held}" --headless'])
        self.assertEqual(rc, 0, text)
        self.assertFalse(gone.exists(), "an old dir no process names was not removed")
        self.assertTrue(held.exists(), "an old dir a process still names was removed")
        self.assertEqual(in_use(text), ["otgw-cdp-ui-held01"], text)
        rc, text = self.run_script([])
        self.assertEqual(rc, 0, text)
        self.assertFalse(held.exists(), "the dir was not removed after the process went away")

    def test_a_dir_younger_than_the_floor_is_kept_and_the_default_floor_is_24_hours(self):
        young = make_dir(self.root, "otgw-cdp-ui-young1", 23)
        old = make_dir(self.root, "otgw-cdp-ui-older1", 25)
        rc, text = self.run_script([])
        self.assertEqual(rc, 0, text)
        self.assertTrue(young.exists(), "a dir of 23 h was removed with the default floor")
        self.assertFalse(old.exists(), "a dir of 25 h was not removed with the default floor")
        rc, text = self.run_script([], min_age_minutes=10)
        self.assertFalse(young.exists(), "--min-age-minutes did not lower the floor")

    def test_when_the_process_list_cannot_be_read_nothing_is_removed_and_the_exit_code_is_not_zero(self):
        dirs = [make_dir(self.root, f"otgw-cdp-ui-keep{i}", 72) for i in range(3)]

        def broken():
            raise OSError("powershell not found")
        rc, text = self.run_script(broken)
        self.assertNotEqual(rc, 0, text)
        self.assertIn("nothing removed", text)
        self.assertTrue(all(d.exists() for d in dirs), "a dir was removed although the process list was unknown")

    def test_a_process_naming_a_longer_dir_name_does_not_protect_a_dir_with_the_same_prefix(self):
        short = make_dir(self.root, "otgw-cdp-ui-abc", 72)
        long_ = make_dir(self.root, "otgw-cdp-ui-abcdef", 72)
        rc, text = self.run_script([f"chrome.exe --user-data-dir={long_}"])
        self.assertEqual(rc, 0, text)
        self.assertFalse(short.exists(), "the short dir was protected by the process of the longer name")
        self.assertTrue(long_.exists(), "the dir the process names was removed")

    def test_the_match_ignores_case_and_the_path_form_of_the_command_line(self):
        d = make_dir(self.root, "otgw-cdp-ui-Qx7Kp2", 72)
        short_form = r"C:\PROGRA~1\GOOGLE~1\chrome.exe --user-data-dir=C:\Users\RVDBR~1\AppData\Local\Temp\OTGW-CDP-UI-QX7KP2 --headless"
        rc, text = self.run_script([short_form])
        self.assertEqual(rc, 0, text)
        self.assertTrue(d.exists(), "the dir was removed although its name is on a command line (8.3 form, upper case)")


@unittest.skipUnless(sys.platform == "win32" or os.name == "posix", "needs a process list")
class ScriptAsProcess(unittest.TestCase):
    """The real script, the real process lister, a real process that carries --user-data-dir=<dir>."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)
        self.root = self._tmp.name
        self.old = [f"otgw-cdp-ui-old{i}" for i in range(5)]
        for n in self.old:
            make_dir(self.root, n, 72)
        self.mid = make_dir(self.root, "otgw-cdp-ui-mid001", 3)
        self.live = make_dir(self.root, "otgw-cdp-ui-live01", 72)
        self.proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)", f"--user-data-dir={self.live}"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop_live)

    def stop_live(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=30)

    def script(self, *args):
        env = dict(os.environ, TMP=self.root, TEMP=self.root, TMPDIR=self.root)
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=180)

    def test_dry_run_lists_the_five_old_dirs_and_not_the_live_one_nor_the_one_of_3_hours(self):
        r = self.script("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(would_remove(r.stdout), sorted(self.old), r.stdout + r.stderr)
        self.assertTrue(all((Path(self.root) / n).exists() for n in self.old), "dry run removed something")

    def test_a_real_run_removes_the_five_keeps_the_live_dir_and_the_process_keeps_running(self):
        r = self.script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([n for n in self.old if (Path(self.root) / n).exists()], [], r.stdout)
        self.assertTrue((self.live / "Local State").exists(), "the live profile was touched")
        self.assertTrue(self.mid.exists(), "a dir of 3 h was removed with the default floor")
        self.assertIsNone(self.proc.poll(), "the live process is gone")

    def test_once_the_process_has_ended_the_next_run_removes_its_dir_too(self):
        self.script()
        self.assertTrue(self.live.exists())
        self.stop_live()
        r = self.script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.live.exists(), "the dir stayed after its process ended")
        self.assertTrue(self.mid.exists())


if __name__ == "__main__":
    unittest.main()
