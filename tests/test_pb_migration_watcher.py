#!/usr/bin/env python3
"""TASK-3010 option B: tools/remote-telemetry/pocketbase/apply-migration.sh applies only APPROVED migrations.

Robert's decision B (2026-11-25): the bench tester deploys the PocketBase migration without the superuser credential, by
dropping a file into a folder; a root script on the NAS applies it. This test runs the REAL script in a temp directory
with a fake `compose` that only logs its calls and a fake health check:
  a  an approved file (name + SHA-256 in the approved list): stop, backup of pb_data, copy, start, health, APPLIED
  b  a file whose hash is not approved is REFUSED and never leads to a single compose call or a copy
  c  a name that is not a plain migration file name is REFUSED (checked before the hash)
  d  a file that is already in pb_migrations is SKIPPED without touching the container
  e  PocketBase does not come up: the file is taken out again and the container is started without it (ROLLED BACK)
  f  DRY=1 changes nothing
  g  no approved list: nothing is applied
Not covered: `docker compose` on the Synology, the real health endpoint, DSM Task Scheduler (needs the NAS).
Skips when no POSIX shell is found. Run: python tests/test_pb_migration_watcher.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = os.environ.get("PB_WATCHER_SCRIPT") or str(REPO / "tools" / "remote-telemetry" / "pocketbase" / "apply-migration.sh")


def find_shell():
    for c in (os.environ.get("GIT_BASH"), r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe",
              "/bin/bash", "/usr/bin/bash", "/bin/sh"):
        if c and Path(c).exists():
            return c
    return None


SHELL = find_shell()
FAKE_COMPOSE = """#!/bin/sh
echo "compose $*" >> "$CALLS"
case "$*" in *logs*) echo "fake log line: Applied migration";; esac
exit 0
"""


@unittest.skipUnless(SHELL, "no POSIX shell")
class Watcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name) / "otgw-recorder"
        self.drop = self.base / "pb_migrations_drop"
        self.mig = self.base / "pb_migrations"
        for d in (self.drop, self.mig, self.base / "pb_data"):
            d.mkdir(parents=True)
        (self.base / "pb_data" / "data.db").write_text("db", encoding="utf-8")
        self.calls = self.base / "calls.txt"
        self.fake = Path(self.tmp.name) / "fakecompose.sh"
        self.fake.write_text(FAKE_COMPOSE, encoding="utf-8", newline="\n")
        self.name = "1763100002_device_telemetry_id.js"
        self.body = b"migrate((app) => {}, (app) => {});\n"
        self.sha = hashlib.sha256(self.body).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def approve(self, sha=None, name=None):
        (self.base / "approved-migrations.sha256").write_text(f"{sha or self.sha}  {name or self.name}\n", encoding="utf-8", newline="\n")

    def drop_file(self, name=None, body=None):
        (self.drop / (name or self.name)).write_bytes(body if body is not None else self.body)

    def run_script(self, health="true", dry="0"):
        env = dict(os.environ, BASE=self.base.as_posix(), COMPOSE=f"sh {self.fake.as_posix()}", CALLS=self.calls.as_posix(),
                   HEALTH_CMD=health, WAIT_TRIES="2", WAIT_STEP="0", DRY=dry)
        r = subprocess.run([SHELL, SCRIPT], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def result(self):
        p = self.drop / "result.txt"
        return p.read_text(encoding="utf-8") if p.exists() else ""

    def compose_calls(self):
        return self.calls.read_text(encoding="utf-8").splitlines() if self.calls.exists() else []

    def test_a_approved_file_is_applied_with_a_backup(self):
        self.approve(); self.drop_file()
        self.run_script()
        calls = self.compose_calls()
        self.assertTrue(calls[0].endswith("stop pocketbase"), calls)
        self.assertTrue(calls[1].endswith("start pocketbase"), calls)
        self.assertEqual((self.mig / self.name).read_bytes(), self.body)
        self.assertTrue(any(p.name.startswith("pb_data-backup-") for p in self.base.iterdir()), "pb_data was backed up first")
        self.assertIn("APPLIED " + self.name, self.result())
        self.assertTrue((self.drop / (self.name + ".applied")).exists())

    def test_b_a_hash_that_is_not_approved_is_refused(self):
        self.approve(); self.drop_file(body=b"migrate((app) => { evil(); }, () => {});\n")
        self.run_script()
        self.assertEqual(self.compose_calls(), [], "no compose call for an unapproved file")
        self.assertFalse((self.mig / self.name).exists())
        self.assertIn("REFUSED " + self.name, self.result())
        self.assertTrue((self.drop / (self.name + ".refused")).exists())

    def test_c_a_name_that_is_not_a_migration_name_is_refused(self):
        self.approve(name="evil.js"); self.drop_file(name="evil.js")
        self.run_script()
        self.assertEqual(self.compose_calls(), [])
        self.assertFalse((self.mig / "evil.js").exists())
        self.assertIn("not a migration file name", self.result())

    def test_d_a_file_that_is_already_there_is_skipped(self):
        self.approve(); self.drop_file()
        (self.mig / self.name).write_bytes(self.body)
        self.run_script()
        self.assertEqual(self.compose_calls(), [])
        self.assertIn("SKIPPED " + self.name, self.result())

    def test_e_failed_health_check_takes_the_file_out_again(self):
        self.approve(); self.drop_file()
        self.run_script(health="false")
        self.assertFalse((self.mig / self.name).exists(), "the file is removed again")
        calls = [c.split("compose ")[1] for c in self.compose_calls()]
        self.assertEqual([c for c in calls if c.startswith(("stop", "start"))],
                         ["stop pocketbase", "start pocketbase", "stop pocketbase", "start pocketbase"])
        self.assertIn("ROLLED BACK " + self.name, self.result())
        self.assertTrue((self.drop / (self.name + ".failed")).exists())

    def test_f_dry_run_changes_nothing(self):
        self.approve(); self.drop_file()
        self.run_script(dry="1")
        self.assertEqual(self.compose_calls(), [])
        self.assertFalse((self.mig / self.name).exists())
        self.assertIn("DRY RUN", self.result())
        self.assertTrue((self.drop / self.name).exists(), "the file stays in the drop folder")

    def test_g_without_an_approved_list_nothing_is_applied(self):
        self.drop_file()
        self.run_script()
        self.assertEqual(self.compose_calls(), [])
        self.assertIn("NO APPROVED LIST", self.result())


if __name__ == "__main__":
    unittest.main(verbosity=2)
