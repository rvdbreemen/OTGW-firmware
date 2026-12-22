"""TASK-1313: the refusal checks of scripts/discord-post-build.sh.

Runs the real script against a throwaway git repo (OTGW_REPO) with --dry-run, so
nothing is posted. The one non-dry-run case points the webhook file at a missing
path, which must refuse before any network call.

Run: python tests/test_discord_post_build.py
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gitbash import find_bash  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("OTGW_POST_BUILD_SH", REPO / "scripts" / "discord-post-build.sh"))


BASH = find_bash()


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(BASH, "bash not found")
class DiscordPostBuildRefusals(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        git(self.tmp, "init", "-q")
        git(self.tmp, "config", "user.email", "t@example.invalid")
        git(self.tmp, "config", "user.name", "t")
        git(self.tmp, "config", "core.autocrlf", "false")
        src = self.tmp / "src" / "OTGW-firmware" / "data"
        src.mkdir(parents=True)
        (self.tmp / "src" / "OTGW-firmware" / "version.h").write_text(
            '#define _SEMVER_CORE "2.0.0"\n#define _VERSION_PRERELEASE alpha.1\n')
        (src / "version.hash").write_text("h1\n")
        (src / "v2.js").write_text("js1\n")
        git(self.tmp, "add", "-A")
        git(self.tmp, "commit", "-q", "-m", "init")
        self.head = git(self.tmp, "rev-parse", "--short=7", "HEAD")
        (self.tmp / "build").mkdir()

    def make_zip(self, hash_, size=1000, pre="alpha.1"):
        z = self.tmp / "build" / f"OTGW-firmware-esp32-combo-2.0.0-{pre}+{hash_}-flash.zip"
        with open(z, "wb") as f:
            f.truncate(size)
        return z

    def run_script(self, *args, webhook="/nonexistent/hook.url"):
        env = dict(os.environ, OTGW_REPO=str(self.tmp), OTGW_DISCORD_WEBHOOK_FILE=webhook,
                   OTGW_PUBLISHED_TAGS=str(Path(self.tmp) / "published-tags.txt"))   # never the real list
        return subprocess.run([BASH, SCRIPT.as_posix(), *args], env=env,
                              capture_output=True, text=True, timeout=60)

    def test_clean_tree_matching_hash_passes(self):
        self.make_zip(self.head)
        r = self.run_script("--dry-run", "-m", 'TASK-1 "quoted"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("DRY RUN OK", r.stdout)
        self.assertIn("2.0.0-alpha.1+" + self.head, r.stdout)

    # TASK-3714: the alpha post format chosen on 2026-12-22 (own title line, several lines).
    def alpha_text(self, version="2.0.0-alpha.1", body="Please try\n- \u26a0\ufe0f one thing"):
        return f"**Alpha {version}** \u00b7 flash zip attached\n\n{body}"

    def payload_of(self, r):
        return json.loads(r.stdout.split("payload: ", 1)[1])["content"]

    def test_line_breaks_are_kept(self):
        self.make_zip(self.head)
        r = self.run_script("--dry-run", "-m", "first\nsecond\tend")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.payload_of(r).endswith("first\nsecondend"), self.payload_of(r))

    def test_alpha_title_of_this_version_is_posted_as_it_is(self):
        self.make_zip(self.head)
        text = self.alpha_text()
        r = self.run_script("--dry-run", "-m", text)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.payload_of(r), text)

    def test_alpha_title_of_another_version_refused(self):
        self.make_zip(self.head)
        for version in ("2.0.0-alpha.2", "2.0.0-alpha.10"):
            r = self.run_script("--dry-run", "-m", self.alpha_text(version))
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("another version", r.stderr)

    def test_message_over_2000_characters_refused_not_cut(self):
        self.make_zip(self.head)
        fits = self.alpha_text(body="")
        fits += "x" * (2000 - len(fits))
        r = self.run_script("--dry-run", "-m", fits)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.payload_of(r)), 2000)
        r = self.run_script("--dry-run", "-m", fits + "x")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("2000", r.stderr)

    def test_one_post_log_line_for_a_multi_line_post(self):
        # curl is replaced by a shell function (BASH_ENV), so nothing leaves the machine.
        self.make_zip(self.head, size=1000)
        fake = self.tmp / "fake_curl.sh"
        fake.write_text('curl() { local out=""; while [ $# -gt 0 ]; do [ "$1" = -o ] && { out="$2"; shift; }; shift; done; '
                        'printf \'{"id": "42", "size": 1000}\' > "$out"; printf 200; }\n', newline="\n")
        hook = self.tmp / "hook.url"
        hook.write_text("https://discord.com/api/webhooks/0/not-a-webhook\n")
        log = self.tmp / "posts.tsv"
        env = {"BASH_ENV": fake.as_posix(), "OTGW_POST_LOG": str(log), "OTGW_BUILD_LEDGER": "0"}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            r = self.run_script("-m", self.alpha_text(), webhook=hook.as_posix())
        finally:
            for k, v in old.items():
                os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("message 42", r.stdout)
        self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 1)

    def test_open_marker_refused(self):
        self.make_zip(self.head)
        for text in (self.alpha_text(body="How far it is tested: @@RESULT@@"), "TASK-1 see @@LINK_2@@"):
            r = self.run_script("--dry-run", "-m", text)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("open marker", r.stderr)
        r = self.run_script("--dry-run", "-m", "two at signs @@ alone, and a@@b, are fine")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_hash_not_head_refused(self):
        self.make_zip("deadbee")
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not HEAD", r.stderr)

    def test_dirty_src_refused(self):
        self.make_zip(self.head)
        (self.tmp / "src" / "OTGW-firmware" / "data" / "v2.js").write_text("js2\n")
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 2)
        self.assertIn("uncommitted changes under src/", r.stderr)

    def test_untracked_src_file_refused(self):
        self.make_zip(self.head)
        (self.tmp / "src" / "new.ino").write_text("x\n")
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 2)

    def test_build_stamp_churn_allowed(self):
        self.make_zip(self.head)
        (self.tmp / "src" / "OTGW-firmware" / "version.h").write_text("v2\n")
        (self.tmp / "src" / "OTGW-firmware" / "data" / "version.hash").write_text("h2\n")
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_uncommitted_bump_refused(self):
        # version.h is outside the dirty check, so a zip from an uncommitted bump
        # must be caught by comparing its tag with HEAD's _VERSION_PRERELEASE
        self.make_zip(self.head, pre="alpha.2")
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 2)
        self.assertIn("uncommitted bump", r.stderr)

    def test_message_payload_is_valid_json(self):
        self.make_zip(self.head)
        text = 'TASK-1; type=x @/etc/passwd <file "q" \\ back\nline2\tend'
        r = self.run_script("--dry-run", "-m", text)
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("payload: "))
        payload = json.loads(line[len("payload: "):])
        self.assertIn('TASK-1; type=x @/etc/passwd <file "q" \\ back', payload["content"])
        self.assertIn("back\nline2end", payload["content"])   # TASK-3714: line breaks stay, tabs go
        self.assertEqual(payload["allowed_mentions"], {"parse": []})

    def test_oversize_refused(self):
        self.make_zip(self.head, size=10_000_001)
        r = self.run_script("--dry-run")
        self.assertEqual(r.returncode, 2)
        self.assertIn("upload limit", r.stderr)

    def test_missing_webhook_file_refused_before_network(self):
        self.make_zip(self.head)
        r = self.run_script()
        self.assertEqual(r.returncode, 2)
        self.assertIn("webhook file not readable", r.stderr)

    def test_webhook_url_never_printed(self):
        self.make_zip(self.head)
        hook = self.tmp / "hook.url"
        hook.write_text("https://example.invalid/not-a-discord-hook/SECRET123")
        r = self.run_script(webhook=str(hook))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("SECRET123", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
