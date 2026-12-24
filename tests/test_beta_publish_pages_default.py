#!/usr/bin/env python3
"""Pushing the Pages commit is a default step of every public 2.x beta (Robert, DM 1580549858341818459, 2026-12-10: "you need to
make SURE that with a public beta release the gh-pagina gets updated, otherwise the in-app update does NOT work. So do B! You have my
persmission to always do that from now on, make it a default of the beta_publish.py script!").

Root cause it removes: betas 574 and 581 were published without their Pages push, so channels.json still named beta.558 and the
"Update from GitHub" page said "There is no newer release" for a user on beta.577.

Runs the real scripts/beta_publish.py against the fake gh, a throw-away repo and a bare origin that has a gh-pages branch. The Pages
check (scripts/check_pages_release.py, TASK-3364) is replaced by a recorder so no network is touched; the recorder also notes the
state of origin/gh-pages and of the draft at the moment of each call, which pins the ORDER of the steps:

    verify the draft  ->  push gh-pages  ->  check Pages (draft, --no-release)  ->  publish  ->  re-download  ->  check again

Stable releases are not this script's job (it refuses a non-beta tag), so the standing permission covers betas only.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_beta_publish as tb  # noqa: E402
from test_beta_publish import Base, bp, sh  # noqa: E402
from beta_publish_pages_support import PagesWorld, FakeCheck, go  # noqa: E402


class DefaultStep(Base):
    def test_dry_run_prepares_and_commits_in_a_scratch_clone_and_pushes_nothing(self):
        w = PagesWorld(self)
        rc, out, err, chk = go(w, "--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_tip(), w.pages_before, "a dry run pushes nothing")
        self.assertEqual(chk.calls, [], "a dry run runs no Pages check: there is nothing live to check")
        clone = w.clones()[-1]
        self.assertEqual(json.loads((clone / "channels.json").read_text())["beta"]["tag"], tb.TAG)
        self.assertEqual(sh(clone, "git", "rev-list", "--count", f"{w.pages_before}..HEAD"), "1", "one commit on top of origin/gh-pages")
        self.assertIn("channels.json", out)
        self.assertIn(f"releases/{tb.TAG}", out)
        self.assertRegex(out, r"pages.*dry run.*nothing pushed")

    def test_the_manifest_takes_layout_and_usb_floor_from_the_previous_beta(self):
        w = PagesWorld(self, layout="safeboot3", usb_from="2.0.0-beta.400")
        rc, out, err, _ = go(w, "--dry-run")
        self.assertEqual(rc, 0, out + err)
        m = json.loads((w.clones()[-1] / "releases" / tb.TAG / "manifest.json").read_text())
        self.assertEqual((m["partition_layout"], m["needs_usb_from"]), ("safeboot3", "2.0.0-beta.400"))
        self.assertEqual(m["githash"], w.cand[:7])
        by = {f["role"]: f for f in m["files"]}
        self.assertEqual(by["app"]["sha256"], w.soaked, "the pushed app image is the soaked binary")

    def test_label_goes_to_channels_json_and_to_the_release_title(self):      # TASK-3824
        for label, title in (("RC3", f"{tb.TAG} (RC3, web UI polish)"), (None, f"{tb.TAG} (web UI polish)")):
            with self.subTest(label):
                w = PagesWorld(self)
                calls, real = [], bp.Tools.gh
                with mock.patch.object(bp.Tools, "gh", lambda t, *a, **k: (calls.append(a), real(t, *a, **k))[1]):
                    rc, out, err, _ = go(w, "--dry-run", *(("--label", label) if label else ()))
                self.assertEqual(rc, 0, out + err)
                self.assertEqual(json.loads((w.clones()[-1] / "channels.json").read_text())["beta"].get("label"), label)
                create = [c for c in calls if c[:2] == ("release", "create")][0]
                self.assertTrue(create[create.index("--title") + 1].endswith(title[len(tb.TAG):]), create)

    def test_a_wrong_label_or_a_name_typed_in_the_theme_is_refused(self):      # TASK-3824
        w = PagesWorld(self)
        self.assertEqual(go(w, "--dry-run", "--label", "RC3<b>")[0], 2)
        self.assertEqual(go(w, "--dry-run", theme="RC3, more free memory")[0], 2)

    def test_explicit_layout_and_usb_floor_win(self):
        w = PagesWorld(self)
        rc, out, err, _ = go(w, "--dry-run", "--partition-layout", "safeboot4", "--needs-usb-from", "2.0.0-beta.430")
        self.assertEqual(rc, 0, out + err)
        m = json.loads((w.clones()[-1] / "releases" / tb.TAG / "manifest.json").read_text())
        self.assertEqual((m["partition_layout"], m["needs_usb_from"]), ("safeboot4", "2.0.0-beta.430"))

    def test_real_run_pushes_one_commit_in_the_order_verify_push_check_publish_check(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, chk = go(w, "--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_commit_count(), 2, "exactly one new commit on gh-pages")
        self.assertEqual(sh(w.origin, "git", "rev-parse", "gh-pages~1"), w.pages_before, "a fast-forward: the old tip is the parent")
        self.assertEqual(w.pages_channels()["beta"]["tag"], tb.TAG)
        self.assertEqual(sorted(sh(w.origin, "git", "ls-tree", "-r", "--name-only", "gh-pages").split()),
                         sorted(["channels.json", f"releases/{tb.TAG}/app.bin", f"releases/{tb.TAG}/fs.bin",
                                 f"releases/{tb.TAG}/manifest.json"]), "the old beta's files are gone")
        new_tip = w.pages_tip()
        self.assertEqual(len(chk.calls), 2)
        first, second = chk.calls
        self.assertIn("--no-release", first["argv"], "while the release is a draft the API cannot see it")
        self.assertEqual(first["pages_tip"], new_tip, "the Pages commit is pushed BEFORE the first check")
        self.assertEqual(first["draft"], [True], "and BEFORE the release is published")
        self.assertNotIn("--no-release", second["argv"])
        self.assertEqual(second["draft"], [False], "the second check runs on the published release")
        for call in chk.calls:
            a = call["argv"]
            self.assertEqual(a[a.index("--tag") + 1], tb.TAG)
            self.assertEqual(a[a.index("--expect-app-sha256") + 1], w.soaked)
            self.assertEqual(a[a.index("--pages-commit") + 1][:7], new_tip[:7])
        self.assertEqual(first["argv"][first["argv"].index("--zip") + 1], str(w.build / w.names["zip"]))
        self.assertEqual(first["argv"][first["argv"].index("--sums") + 1], str(w.scratch / "SHA256SUMS"))
        self.assertRegex(out, r"pages\s*:.*pushed")

    def test_nothing_to_push_when_pages_already_holds_this_beta(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        self.assertEqual(go(w, "--yes-publish")[0], 0)
        tip_after_first = w.pages_tip()
        # the same content again (a re-run after a failure later in the flow): no new commit, the check still runs
        sh(w.repo, "git", "push", "-q", "--delete", "origin", f"refs/tags/{tb.TAG}")
        w.state(releases=[], latest=None)
        rc, out, err, chk = go(w, "--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_tip(), tip_after_first, "no new commit")
        self.assertEqual(w.pages_commit_count(), 2)
        self.assertRegex(out, r"already (up to date|has)")
        self.assertEqual(len(chk.calls), 2, "the check runs anyway")
        for call in chk.calls:
            self.assertNotIn("--pages-commit", call["argv"], "there is no new commit to wait for")


class SkippingIt(Base):
    def test_no_pages_skips_loudly_clones_nothing_and_says_so_in_the_report(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err = w.run("--yes-publish", pages=False)        # World.run adds --no-pages
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_tip(), w.pages_before)
        self.assertEqual(w.clones(), [], "nothing cloned")
        self.assertRegex(out, r"pages step SKIPPED \(--no-pages\)")
        self.assertRegex(out, r"pages\s*:\s*SKIPPED")
        self.assertIn("in-app update", out)

    def test_no_pages_with_pages_dir_is_refused(self):
        w = PagesWorld(self)
        self.refused(w, "--no-pages", "--dry-run", "--no-pages", "--pages-dir", str(w.tmp / "x"), "--partition-layout", "safeboot3", pages=True)

    def test_require_pages_with_no_pages_is_refused(self):
        w = PagesWorld(self)
        self.refused(w, "--require-pages", "--dry-run", "--no-pages", "--require-pages", pages=True)

    def test_require_pages_alone_is_fine_now_that_pages_is_the_default(self):
        w = PagesWorld(self)
        rc, out, err, _ = go(w, "--dry-run", "--require-pages")
        self.assertEqual(rc, 0, out + err)

    def test_pages_dir_stays_a_local_only_step(self):
        w = PagesWorld(self)
        d = Path(tempfile.mkdtemp(prefix="pages-local-"))
        self.addCleanup(__import__("shutil").rmtree, d, True)
        rc, out, err, chk = go(w, "--dry-run", "--pages-dir", str(d), "--partition-layout", "safeboot3")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(chk.calls, [])
        self.assertEqual(w.clones(), [], "no clone when the directory is given")
        self.assertEqual(w.pages_tip(), w.pages_before)


class Help(unittest.TestCase):
    def test_help_says_pages_is_the_default_and_stable_releases_are_out_of_scope(self):
        """AC4 of TASK-3370: the --help text names the scope of Robert's standing permission (betas only)."""
        script = Path(bp.__file__).resolve()
        text = subprocess.run([sys.executable, "-I", str(script), "--help"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env={**os.environ, "COLUMNS": "200"}).stdout
        flat = " ".join(text.split())
        self.assertIn("gh-pages is pushed by default", flat)
        self.assertIn("stable release (/release-2x) is out of scope and keeps its per-action yes", flat)


class CloneLifecycle(Base):
    """The scratch clone of gh-pages (second reviewer, finding 8): gone after a run that passed every check, kept on any failure."""

    def test_a_fully_successful_run_deletes_its_clone(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, _ = go(w, "--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_channels()["beta"]["tag"], tb.TAG)
        self.assertEqual(w.clones(), [], "git's read-only pack files must not keep it either")
        self.assertRegex(out, r"\[9c\] pages clone .* deleted")

    def test_a_run_with_nothing_to_push_deletes_its_clone_too(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        self.assertEqual(go(w, "--yes-publish")[0], 0)                 # Pages now holds this beta ...
        w.state(releases=[])                                           # ... and the release is made again
        sh(w.repo, "git", "push", "-q", "--delete", "origin", tb.TAG)
        sh(w.repo, "git", "tag", "-d", tb.TAG)
        rc, out, err, _ = go(w, "--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("nothing to commit", out)
        self.assertEqual(w.clones(), [])

    def test_a_failed_run_keeps_its_clone_because_the_revert_note_points_at_it(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, _ = go(w, "--yes-publish", check=FakeCheck(w, results=[1]))
        self.assertEqual(rc, 2, out + err)
        (clone,) = w.clones()
        self.assertIn(str(clone), err)
        self.assertTrue((clone / ".git").is_dir())

    def test_a_dry_run_keeps_its_clone_for_inspection(self):
        w = PagesWorld(self)
        self.assertEqual(go(w, "--dry-run")[0], 0)
        self.assertEqual(len(w.clones()), 1)

    def test_a_clone_that_cannot_be_deleted_does_not_fail_a_release_that_is_out(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        import shutil
        real = shutil.rmtree

        def locked(path, *a, **kw):                      # only the clone root: release_manifest.publish() removes old release folders with it too
            if Path(path).name.startswith("pages-"):
                raise PermissionError("locked by a virus scanner")
            return real(path, *a, **kw)
        with mock.patch.object(shutil, "rmtree", locked):
            rc, out, err, _ = go(w, "--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("could not delete the Pages clone", err)
        self.assertEqual(len(w.clones()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
