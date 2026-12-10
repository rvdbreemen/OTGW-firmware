"""Shared fixtures of the Pages tests of scripts/beta_publish.py (TASK-3370): a World plus an origin gh-pages branch, a recorder that stands in
for the Pages check, and helpers that run the commands a note prints. Not a test file (the runner collects test_*.py)."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_beta_publish import World, bp, sh  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import release_manifest as rm  # noqa: E402

OLD_TAG, OLD_SEMVER = "v2.0.0-beta.420", "2.0.0-beta.420"


def git_env_sh(cwd, *a):
    return sh(cwd, *a)

def _interrupt(_tools):
    raise KeyboardInterrupt()

def printed_commands(text):
    """The `git -C ...` lines a note tells the operator to run."""
    return [m.group(1) for m in re.finditer(r"^\s+(git -C .+)$", text, re.M)]

def run_printed(cmd, env=None):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert p.returncode == 0, (cmd, p.stdout, p.stderr)
    return p.stdout.strip()

def no_git_identity(tc):
    """An environment where git has no author: no global or system config, no GIT_* identity, and user.useConfigOnly so it does not guess one."""
    empty = Path(tempfile.mkdtemp(prefix="no-git-identity-")) / "gitconfig"
    empty.write_text("")
    tc.addCleanup(lambda: __import__("shutil").rmtree(empty.parent, True))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR", "GIT_COMMITTER", "GIT_CONFIG")) and k != "EMAIL"}
    env.update(GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="user.useConfigOnly", GIT_CONFIG_VALUE_0="true")
    return env

class PagesWorld(World):
    """World plus an origin gh-pages branch that names an older beta, as the real one did before the push."""

    def __init__(self, tc, seed=True, layout="safeboot3", usb_from="2.0.0-beta.400", prev_githash=None, old_semver=OLD_SEMVER):
        super().__init__(tc)
        self.prev_githash = prev_githash or self.base[:7]
        self.old_semver = old_semver
        if seed:
            self.seed_pages(layout, usb_from)

    def seed_pages(self, layout="safeboot3", usb_from="2.0.0-beta.400"):
        d = self.tmp / "pages-seed"
        sh(self.tmp, "git", "init", "-q", "-b", "gh-pages", str(d))
        old_app, old_fs = self.tmp / "old-app.bin", self.tmp / "old-fs.bin"
        old_app.write_bytes(b"old app image")
        old_fs.write_bytes(b"old fs image")
        rm.publish(d, version=self.old_semver, githash=self.prev_githash, channel="beta", release_url="https://example.invalid/old",
                   partition_layout=layout, needs_usb_from=usb_from, app_path=old_app, fs_path=old_fs)
        sh(d, "git", "add", "-A"), sh(d, "git", "commit", "-qm", "pages: old beta")
        sh(d, "git", "remote", "add", "origin", str(self.origin))
        sh(d, "git", "push", "-q", "origin", "gh-pages")
        self.pages_before = self.pages_tip()

    def clones(self):
        """The scratch clones of gh-pages, oldest first: every run makes its own (the revert note of an earlier run points at one)."""
        return sorted(self.scratch.glob("pages-*"), key=lambda p: p.stat().st_mtime_ns)

    def pages_tip(self):
        out = sh(self.repo, "git", "ls-remote", "origin", "refs/heads/gh-pages")
        return out.split()[0] if out else None

    def pages_file(self, path, ref="gh-pages"):
        return sh(self.origin, "git", "show", f"{ref}:{path}")

    def pages_channels(self):
        return json.loads(self.pages_file("channels.json"))

    def pages_commit_count(self):
        return int(sh(self.origin, "git", "rev-list", "--count", "gh-pages"))

class FakeCheck:
    """Stands in for bp.run_pages_check: records argv and what origin/gh-pages and the release looked like at that moment."""

    def __init__(self, w, results=()):
        self.w, self.results, self.calls = w, list(results), []

    def __call__(self, argv):
        st = self.w.state()
        self.calls.append({"argv": list(argv), "pages_tip": self.w.pages_tip(), "draft": [r.get("draft") for r in st.get("releases", [])]})
        return self.results.pop(0) if self.results else 0

def go(w, *extra, check=None, **kw):
    """A run with the Pages step ON (World.run adds --no-pages otherwise)."""
    check = check if check is not None else FakeCheck(w)
    with mock.patch.object(bp, "run_pages_check", check, create=True):
        rc, out, err = w.run(*extra, pages=True, **kw)
    return rc, out, err, check
