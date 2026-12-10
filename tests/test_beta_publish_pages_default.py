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
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_beta_publish as tb  # noqa: E402
from test_beta_publish import Base, World, bp, sh  # noqa: E402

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


class Downgrade(Base):
    """The Pages step never moves channels.json backwards by itself (coordinator, reviewer finding 1): release_manifest.publish would
    also delete the newer release's images."""

    def test_a_newer_beta_on_pages_refuses_before_any_tag_draft_or_push(self):
        w = PagesWorld(self, old_semver="2.0.0-beta.450")                     # the beta being published is beta.440
        w.two_dry_runs_on_record()
        rc, out, err, chk = go(w, "--yes-publish")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("newer than", err)
        self.assertIn("--allow-pages-downgrade", err)
        self.assertEqual(w.pages_tip(), w.pages_before, "nothing pushed to gh-pages")
        self.assertEqual(w.pages_channels()["beta"]["tag"], "v2.0.0-beta.450")
        self.assertNotIn(tb.TAG, sh(w.origin, "git", "tag"), "refused in step 3c: no tag pushed")
        self.assertEqual(w.state().get("releases", []), [], "no draft was created")
        self.assertEqual(chk.calls, [])

    def test_the_dry_run_refuses_too(self):
        w = PagesWorld(self, old_semver="2.0.0-beta.450")
        rc, out, err, _ = go(w, "--dry-run")
        self.assertNotEqual(rc, 0)
        self.assertIn("newer than", err)

    def test_the_order_is_numeric_per_identifier(self):
        for old, refused in (("2.0.0-beta.1000", True), ("2.0.0-beta.99", False), ("2.0.0-beta.440", False), ("2.0.1-beta.1", True),
                             ("1.9.9-beta.999", False)):
            with self.subTest(pages_names=old):
                w = PagesWorld(self, old_semver=old)
                rc, out, err, _ = go(w, "--dry-run")
                self.assertEqual(rc != 0, refused, out + err)

    def test_the_flag_allows_it_and_is_named_everywhere(self):
        w = PagesWorld(self, old_semver="2.0.0-beta.450")
        w.two_dry_runs_on_record()
        lines = []
        with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": lines.append(fact)):
            rc, out, err, chk = go(w, "--yes-publish", "--allow-pages-downgrade")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_channels()["beta"]["tag"], tb.TAG)
        self.assertRegex(out, r"\[3c\] DOWNGRADE allowed by --allow-pages-downgrade: channels.json names v2.0.0-beta.450 now")
        self.assertRegex(out, r"pages\s+:.*DOWNGRADE from v2.0.0-beta.450 \(--allow-pages-downgrade\)")
        self.assertTrue(any("DOWNGRADE allowed" in f and "v2.0.0-beta.450" in f for f in lines), lines)

    def test_the_flag_does_nothing_when_there_is_no_downgrade(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, _ = go(w, "--yes-publish", "--allow-pages-downgrade")
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("DOWNGRADE", out)

    # --- a channels.json the guard cannot read (second reviewer, finding 6) ---------------------------------------------------------
    EXPLICIT = ("--partition-layout", "safeboot3", "--needs-usb-from", "none")     # with these the later steps never read channels.json

    @staticmethod
    def change_pages(w, text=None):
        """Replace channels.json on origin/gh-pages (text=None deletes it), the way someone else's push would."""
        seed = w.tmp / "pages-seed"
        if text is None:
            sh(seed, "git", "rm", "-q", "channels.json")
        else:
            (seed / "channels.json").write_text(text, encoding="utf-8")
            sh(seed, "git", "add", "channels.json")
        sh(seed, "git", "commit", "-qm", "pages: channels.json changed")
        sh(seed, "git", "push", "-q", "origin", "gh-pages")
        w.pages_before = w.pages_tip()

    # parses, publish() accepts it (it only overwrites the beta entry), but it is not a valid channels document: it names beta.450 without saying so properly
    INVALID_BUT_PARSEABLE = (
        ("beta entry without tag and manifest", '{"schema": 1, "stable": null, "beta": {"version": "2.0.0-beta.450"}}'),
        ("tag that is not v + version", '{"schema": 1, "stable": null, "beta": {"version": "2.0.0-beta.450", "tag": "v2.0.0-beta.451", '
                                        '"manifest": "releases/v2.0.0-beta.451/manifest.json"}}'),
        ("manifest path that is not releases/<tag>/manifest.json", '{"schema": 1, "stable": null, "beta": {"version": "2.0.0-beta.450", '
                                                                   '"tag": "v2.0.0-beta.450", "manifest": "elsewhere/manifest.json"}}'))

    def test_a_channels_json_that_parses_but_is_not_valid_fails_closed_even_with_explicit_layout_flags(self):
        """The guard compares against channels.json. When validation failed it used to treat that as 'nothing to compare', and with explicit layout
        flags nothing else read the file either: publish() only overwrites the beta entry. Any beta, however old, then replaced what Pages offered."""
        for what, text in self.INVALID_BUT_PARSEABLE:
            with self.subTest(what):
                w = PagesWorld(self)
                w.two_dry_runs_on_record()
                self.change_pages(w, text)
                rc, out, err, chk = go(w, "--yes-publish", *self.EXPLICIT)
                self.assertEqual(rc, 2, out + err)
                self.assertIn("channels.json", err)
                self.assertIn("cannot be read or is not valid", err)
                self.assertIn("--allow-pages-downgrade", err)
                self.assertEqual(w.pages_tip(), w.pages_before, "nothing pushed to gh-pages")
                self.assertNotIn(tb.TAG, sh(w.origin, "git", "tag"), "refused in step 3c: no tag pushed")
                self.assertEqual(w.state().get("releases", []), [], "no draft was created")

    def test_an_unparseable_channels_json_is_refused(self):
        """Green on the code from before this finding too: publish() refuses a file that is not JSON (later, in other words). Pinned so the fix
        keeps it refused; no flag is offered that could not help, because publish() refuses it whatever the flag says."""
        for what, text in (("invalid json", "not json {"), ("empty file", "")):
            with self.subTest(what):
                w = PagesWorld(self)
                w.two_dry_runs_on_record()
                self.change_pages(w, text)
                for flags in (self.EXPLICIT, (*self.EXPLICIT, "--allow-pages-downgrade")):
                    rc, out, err, chk = go(w, "--yes-publish", *flags)
                    self.assertEqual(rc, 2, out + err)
                    self.assertIn("channels.json", err)
                    self.assertEqual(w.pages_tip(), w.pages_before, "nothing pushed to gh-pages")
                    self.assertEqual(w.state().get("releases", []), [], "no draft was created")

    def test_the_dry_run_refuses_an_invalid_channels_json_too(self):
        w = PagesWorld(self)
        self.change_pages(w, self.INVALID_BUT_PARSEABLE[0][1])
        rc, out, err, _ = go(w, "--dry-run", *self.EXPLICIT)
        self.assertEqual(rc, 2, out + err)
        self.assertIn("cannot be read or is not valid", err)

    def test_the_flag_lets_an_invalid_channels_json_be_replaced_and_says_the_check_was_skipped(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        self.change_pages(w, self.INVALID_BUT_PARSEABLE[0][1])
        lines = []
        with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": lines.append(fact)):
            rc, out, err, chk = go(w, "--yes-publish", "--allow-pages-downgrade", *self.EXPLICIT)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_channels()["beta"]["tag"], tb.TAG)
        self.assertRegex(out, r"\[3c\] DOWNGRADE CHECK SKIPPED by --allow-pages-downgrade: channels.json on gh-pages cannot be read or is not valid")
        self.assertRegex(out, r"pages\s+:.*downgrade check skipped \(--allow-pages-downgrade\)")
        self.assertTrue(any("check SKIPPED" in f and "decision, nothing pushed yet" in f for f in lines), lines)

    def test_no_channels_json_at_all_is_a_first_publication_and_needs_no_flag(self):
        """Nothing to move backwards from. Green on the code from before this finding too: pinned so the fix does not turn it into a refusal."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        self.change_pages(w, None)
        rc, out, err, _ = go(w, "--yes-publish", *self.EXPLICIT)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(w.pages_channels()["beta"]["tag"], tb.TAG)
        self.assertNotIn("DOWNGRADE", out)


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


class Refusals(Base):
    """Every one of these stops before a tag or a draft exists (Base.refused)."""

    def test_origin_without_a_gh_pages_branch(self):
        w = PagesWorld(self, seed=False)
        self.refused(w, "gh-pages", "--dry-run", pages=True)

    def test_no_previous_beta_and_no_explicit_layout(self):
        w = PagesWorld(self)
        # a Pages branch whose channels.json has no beta yet
        d = w.tmp / "pages-empty"
        sh(w.tmp, "git", "init", "-q", "-b", "gh-pages", str(d))
        (d / "channels.json").write_text(json.dumps({"schema": 1, "stable": None, "beta": None}) + "\n")
        sh(d, "git", "add", "-A"), sh(d, "git", "commit", "-qm", "empty channels")
        sh(d, "git", "remote", "add", "origin", str(w.origin))
        sh(d, "git", "push", "-q", "--force", "origin", "gh-pages")
        self.refused(w, "--partition-layout", "--dry-run", pages=True)

    def test_partition_table_changed_since_the_previous_beta_needs_explicit_values(self):
        w = PagesWorld(self)
        (w.repo / "partitions_otgw_esp32.csv").write_text("# a new layout\n")
        sh(w.repo, "git", "add", "."), sh(w.repo, "git", "commit", "-qm", "partition table")
        sh(w.repo, "git", "push", "-q", "origin", "dev")
        rel = sh(w.repo, "git", "rev-parse", "HEAD")
        _out, err = self.refused(w, "partition", "--dry-run", pages=True, commit=rel)
        self.assertIn("--partition-layout", err)
        # explicit values are the way out
        rc, out, err2, _ = go(w, "--dry-run", "--partition-layout", "safeboot4", "--needs-usb-from", "2.0.0-beta.430", commit=rel)
        self.assertEqual(rc, 0, out + err2)

    def test_previous_beta_from_a_commit_this_repo_does_not_know(self):
        w = PagesWorld(self, prev_githash="deadbee")
        self.refused(w, "deadbee", "--dry-run", pages=True)

    def test_flash_zip_images_that_differ_from_the_build_files(self):
        w = PagesWorld(self)
        import zipfile
        zp = w.build / w.names["zip"]
        members = {}
        with zipfile.ZipFile(zp) as z:
            members = {n: z.read(n) for n in z.namelist()}
        members[w.names["fs"]] = b"another filesystem image"
        with zipfile.ZipFile(zp, "w") as z:
            for n, data in members.items():
                z.writestr(n, data)
        self.refused(w, w.names["fs"], "--dry-run", pages=True)


class Help(unittest.TestCase):
    def test_help_says_pages_is_the_default_and_stable_releases_are_out_of_scope(self):
        """AC4 of TASK-3370: the --help text names the scope of Robert's standing permission (betas only)."""
        script = Path(bp.__file__).resolve()
        text = subprocess.run([sys.executable, "-I", str(script), "--help"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env={**os.environ, "COLUMNS": "200"}).stdout
        flat = " ".join(text.split())
        self.assertIn("gh-pages is pushed by default", flat)
        self.assertIn("stable release (/release-2x) is out of scope and keeps its per-action yes", flat)


class Where(Base):
    """Where the Pages clone lives and which repository it is pushed to (reviewer findings 2 and 8)."""

    def test_every_run_gets_its_own_clone_and_never_wipes_an_earlier_one(self):
        """The revert note of a failed run points at its clone: a second run with the same --scratch must leave it alone. (On Windows
        git's read-only pack files also made a wipe-and-reclone of one fixed directory fail.)"""
        w = PagesWorld(self)
        for _ in range(2):
            rc, out, err, _chk = go(w, "--dry-run")
            self.assertEqual(rc, 0, out + err)
        first, second = w.clones()
        self.assertNotEqual(first, second)
        for clone in (first, second):                       # each run commits on top of the same origin tip; the commit itself carries its own timestamp
            self.assertEqual(sh(clone, "git", "rev-parse", "--verify", "HEAD~1"), w.pages_before)
        self.assertTrue((first / "releases" / tb.TAG / "manifest.json").is_file(), "the first clone is still complete")

    def test_an_origin_that_is_not_the_slug_is_refused_before_anything_is_cloned(self):
        w = PagesWorld(self)
        elsewhere = w.tmp / "elsewhere" / "other-repo.git"
        sh(w.tmp, "git", "init", "-q", "--bare", str(elsewhere))
        sh(w.repo, "git", "remote", "set-url", "origin", str(elsewhere))
        rc, out, err, chk = go(w, "--dry-run")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("rvdbreemen/OTGW-firmware", err)
        self.assertIn("other-repo.git", err)
        self.assertEqual(w.clones(), [], "nothing cloned")

    def test_credentials_in_the_origin_url_never_reach_the_output(self):
        for url, what in (("https://someone:s3cretTOKEN@example.invalid/other/repo.git", "mismatch message"),
                          ("https://someone:s3cretTOKEN@127.0.0.1:1/rvdbreemen/OTGW-firmware.git", "clone failure"),
                          ("https://someone:s3cr@etTOKEN@example.invalid/other/repo.git", "password with an unencoded @")):
            with self.subTest(what):
                w = PagesWorld(self)
                sh(w.repo, "git", "remote", "set-url", "origin", url)
                rc, out, err, _ = go(w, "--dry-run")
                self.assertNotEqual(rc, 0, out)
                self.assertNotIn("etTOKEN", out + err)


class Host(Base):
    """gh-pages is only pushed to GitHub (second reviewer, finding 2): the repository name alone also matches a gitlab URL or a local mirror."""
    SLUG = "rvdbreemen/OTGW-firmware"
    GOOD = ("https://github.com/rvdbreemen/OTGW-firmware.git", "https://github.com/rvdbreemen/OTGW-firmware",
            "HTTPS://GitHub.com/RvdBreemen/otgw-firmware.git", "git@github.com:rvdbreemen/OTGW-firmware.git",
            "ssh://git@github.com/rvdbreemen/OTGW-firmware.git", "ssh://git@ssh.github.com:443/rvdbreemen/OTGW-firmware.git")
    BAD = ("https://gitlab.invalid/rvdbreemen/OTGW-firmware.git",
           "D:/mirror/rvdbreemen/OTGW-firmware", "C:\\mirror\\rvdbreemen\\OTGW-firmware", "/srv/mirror/rvdbreemen/OTGW-firmware.git",
           "//nas.invalid/backup/rvdbreemen/OTGW-firmware.git", "file:///srv/rvdbreemen/OTGW-firmware.git",
           "https://github.com.evil.invalid/rvdbreemen/OTGW-firmware", "https://evil.invalid/github.com/rvdbreemen/OTGW-firmware",
           "https://github.com@evil.invalid/rvdbreemen/OTGW-firmware", "git://github.com/rvdbreemen/OTGW-firmware.git",
           "http://github.com/rvdbreemen/OTGW-firmware.git", "git@gitlab.invalid:rvdbreemen/OTGW-firmware.git")

    def test_only_github_over_https_or_ssh_passes(self):
        for url in self.GOOD:
            with self.subTest(url):
                bp.check_pages_origin(url, self.SLUG)

    def test_every_other_host_scheme_or_local_path_is_refused_even_with_the_right_repository_name(self):
        for url in self.BAD:
            with self.subTest(url):
                with self.assertRaises(bp.Refuse) as cm:
                    bp.check_pages_origin(url, self.SLUG)
                self.assertIn("github.com", str(cm.exception))

    def test_credentials_in_an_https_origin_are_refused_and_never_printed(self):
        for url in ("https://TOKEN123@github.com/rvdbreemen/OTGW-firmware.git", "https://u:p@sTOKEN123@github.com/rvdbreemen/OTGW-firmware.git"):
            with self.subTest(url):
                with self.assertRaises(bp.Refuse) as cm:
                    bp.check_pages_origin(url, self.SLUG)
                self.assertIn("credentials", str(cm.exception))
                self.assertNotIn("TOKEN123", str(cm.exception))

    def test_a_real_run_refuses_a_gitlab_origin_and_a_local_mirror_before_cloning_anything(self):
        """The test world's own origin is a local bare repo at .../rvdbreemen/OTGW-firmware.git: it matches the slug, and only the host rule refuses it."""
        for what, url in (("gitlab", "https://gitlab.invalid/rvdbreemen/OTGW-firmware.git"), ("local mirror", None)):
            with self.subTest(what):
                w = PagesWorld(self)
                w.origin_hosts = tb.REAL_ORIGIN_HOSTS
                if url:
                    sh(w.repo, "git", "remote", "set-url", "origin", url)
                rc, out, err, chk = go(w, "--dry-run")
                self.assertEqual(rc, 2, out + err)
                self.assertIn("github.com", err)
                self.assertEqual(w.clones(), [], "nothing cloned")
                self.assertEqual(chk.calls, [])

    def test_the_hook_is_not_a_command_line_option(self):
        with mock.patch.object(sys, "stdout", io.StringIO()) as out, self.assertRaises(SystemExit):
            bp.main(["--help"])
        self.assertNotIn("PAGES_ORIGIN_HOSTS", out.getvalue())
        self.assertNotIn("origin-host", out.getvalue())


class Scrub(unittest.TestCase):
    def test_everything_up_to_the_last_at_before_the_host_is_removed(self):
        for text, want in (("https://u:p@ss@host.example/o/r.git", "https://host.example/o/r.git"),
                           ("https://tok@host.example/o/r", "https://host.example/o/r"),
                           ("fatal: unable to access 'https://u:p@ss@h.example/x/': could not resolve",
                            "fatal: unable to access 'https://h.example/x/': could not resolve"),
                           ("git@github.com:o/r.git", "git@github.com:o/r.git"),                    # no secret in an scp-style address
                           ("https://host.example/o/r@v1", "https://host.example/o/r@v1")):        # an @ after the host is part of the path
            with self.subTest(text):
                self.assertEqual(bp.strip_credentials(text), want)


class PushOutcome(Base):
    """What the script says when the push itself goes wrong (reviewer findings 3, 4 and 9): rejected, interrupted after it landed,
    interrupted before it landed, and not knowing."""

    @staticmethod
    def advance_origin(w):
        """Someone else pushes gh-pages between our clone and our push."""
        seed = w.tmp / "pages-seed"
        sh(seed, "git", "commit", "--allow-empty", "-qm", "someone else pushed gh-pages")
        sh(seed, "git", "push", "-q", "origin", "gh-pages")

    def recorded(self, stack, *names):
        """Wrap bp.<name> so the test sees what each call printed to stderr; the real function still runs."""
        calls = {n: [] for n in names}
        for n in names:
            real = getattr(bp, n)

            def wrapper(*a, _real=real, _n=n, **kw):
                buf = io.StringIO()
                with redirect_stderr(buf):
                    res = _real(*a, **kw)
                calls[_n].append(buf.getvalue())
                return res
            stack.enter_context(mock.patch.object(bp, n, wrapper, create=True))
        return calls

    @staticmethod
    def around_the_push(stack, before=None, after=None):
        real = bp.Tools.git

        def git(self, *a, **kw):
            is_push = bool(a) and a[0] == "push" and "pages-" in str(self.repo)
            if is_push and before:
                before(self)
            res = real(self, *a, **kw)
            if is_push and after:
                after(self)
            return res
        stack.enter_context(mock.patch.object(bp.Tools, "git", git))

    def run_with_ledger(self, w, *extra, **kw):
        ledger = []
        with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": ledger.append((fact, evidence))):
            rc, out, err, chk = go(w, *extra, **kw)
        return rc, out, err, chk, ledger

    def test_a_push_that_races_another_push_is_unclear_not_unchanged(self):
        """Someone else pushed gh-pages before ours: ours was rejected. The tip is neither the old one nor ours, so the note must not claim
        'gh-pages is unchanged' (second reviewer, finding 3); it says what happened is unclear and gives the check, which says nothing of ours is inside."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        with ExitStack() as st:
            self.around_the_push(st, before=lambda _t: self.advance_origin(w))
            rc, out, err, chk, ledger = self.run_with_ledger(w, "--yes-publish")
        self.assertEqual(rc, 2, out + err)
        self.assertNotIn("PAGES WAS PUSHED", err)
        self.assertIn("PAGES STATE UNCLEAR", err)
        self.assertNotIn("DID NOT LAND", err)
        self.assertNotIn("is unchanged", err)
        self.assertIn("neither", err)
        self.assertIn("tag is burned", err)
        (r,) = w.state()["releases"]
        self.assertTrue(r["draft"], "the release is a draft and stays one")
        self.assertEqual(chk.calls, [], "no check after a failed push")
        self.assertTrue(any("UNCLEAR" in f for f, _ in ledger), ledger)
        cmds = printed_commands(err)
        verdict = [c for c in cmds if "branch -r --contains" in c]
        self.assertEqual(len(verdict), 1, err)
        for c in cmds[:cmds.index(verdict[0])]:
            if " fetch " in c:
                run_printed(c)
        self.assertEqual(run_printed(verdict[0]), "", "ours was rejected: nothing of ours is on origin/gh-pages")

    def test_someone_pushing_on_top_of_a_landed_push_is_unclear_and_the_printed_way_out_works(self):
        """Ours landed and someone pushed on top of it: the tip is again neither the old one nor ours. The check now says ours is inside, and
        the printed commands (fetch, reset to origin, revert, push) put the previous beta back on a machine with no git identity."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def someone_on_top_then_fail(t):
            sh(t.repo, "git", "commit", "--allow-empty", "-qm", "someone pushed on top of ours")
            sh(t.repo, "git", "push", "-q", "origin", "HEAD:gh-pages")
            sh(t.repo, "git", "reset", "-q", "--hard", "HEAD~1")             # the clone is back at what this run pushed, as after a failed read
            raise bp.Refuse("simulated failure after the push")
        with ExitStack() as st:
            self.around_the_push(st, after=someone_on_top_then_fail)
            rc, out, err, chk, ledger = self.run_with_ledger(w, "--yes-publish")
        self.assertEqual(rc, 2, out + err)
        self.assertIn("PAGES STATE UNCLEAR", err)
        self.assertNotIn("is unchanged", err)
        self.assertTrue(any("UNCLEAR" in f for f, _ in ledger), ledger)
        cmds = printed_commands(err)
        env = no_git_identity(self)
        verdict = [c for c in cmds if "branch -r --contains" in c][0]
        for c in cmds[:cmds.index(verdict)]:
            if " fetch " in c:
                run_printed(c, env)
        self.assertEqual(run_printed(verdict, env), f"origin/gh-pages", "ours landed: it is inside origin/gh-pages")
        for c in cmds[cmds.index(verdict) + 1:]:                              # reset to origin, revert ours, push
            run_printed(c, env)
        self.assertEqual(w.pages_channels()["beta"]["tag"], OLD_TAG, "the previous beta is back, with someone else's commit kept")
        self.assertEqual(sh(w.origin, "git", "log", "-1", "--format=%s", "gh-pages~1"), "someone pushed on top of ours")

    def test_a_push_that_fails_while_origin_is_unchanged_says_did_not_land_and_writes_the_ledger_line(self):
        """No stub and no race: the push itself cannot go out (its push URL is gone) while origin still answers with the old tip."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def break_the_push_url(t):
            sh(t.repo, "git", "config", "remote.origin.pushurl", str(w.tmp / "gone.git"))
        with ExitStack() as st:
            self.around_the_push(st, before=break_the_push_url)
            rc, out, err, chk, ledger = self.run_with_ledger(w, "--yes-publish")
        self.assertEqual(rc, 2, out + err)
        self.assertIn("DID NOT LAND", err)
        self.assertIn("gh-pages is unchanged", err)
        self.assertNotIn("PAGES WAS PUSHED", err)
        self.assertEqual(w.pages_tip(), w.pages_before)
        self.assertIn("tag is burned", err)
        (r,) = w.state()["releases"]
        self.assertTrue(r["draft"], "the release is a draft and stays one")
        self.assertTrue(any("did NOT land" in f for f, _ in ledger), ledger)

    def test_ctrl_c_after_the_push_landed_still_gives_the_revert_note(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def interrupt(_t):
            raise KeyboardInterrupt()
        with ExitStack() as st:
            self.around_the_push(st, after=interrupt)
            calls = self.recorded(st, "pages_revert_note", "pages_not_landed_note")
            with self.assertRaises(KeyboardInterrupt):
                go(w, "--yes-publish")
        self.assertEqual(len(calls["pages_revert_note"]), 1, "the push landed although this run never saw it finish")
        self.assertIn("PAGES WAS PUSHED", calls["pages_revert_note"][0])
        self.assertEqual(calls["pages_not_landed_note"], [])

    def test_ctrl_c_before_the_push_landed_does_not_offer_a_revert(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def interrupt(_t):
            raise KeyboardInterrupt()
        with ExitStack() as st:
            self.around_the_push(st, before=interrupt)
            calls = self.recorded(st, "pages_revert_note", "pages_not_landed_note")
            with self.assertRaises(KeyboardInterrupt):
                go(w, "--yes-publish")
        self.assertEqual(calls["pages_revert_note"], [])
        self.assertEqual(len(calls["pages_not_landed_note"]), 1)
        self.assertEqual(w.pages_tip(), w.pages_before)

    def test_when_the_remote_cannot_be_read_the_note_says_so_and_gives_the_check_and_the_revert(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def interrupt(_t):
            raise KeyboardInterrupt()
        with ExitStack() as st:
            self.around_the_push(st, after=interrupt)
            st.enter_context(mock.patch.object(bp, "pages_remote_tip", lambda plan: None, create=True))
            calls = self.recorded(st, "pages_revert_note", "pages_not_landed_note", "pages_unknown_note")
            with self.assertRaises(KeyboardInterrupt):
                go(w, "--yes-publish")
        self.assertEqual(calls["pages_revert_note"], [])
        self.assertEqual(calls["pages_not_landed_note"], [])
        (text,) = calls["pages_unknown_note"]
        self.assertIn("UNKNOWN", text)
        self.assertIn("ls-remote origin refs/heads/gh-pages", text)
        self.assertIn("revert --no-edit", text)

    # --- the remote read that runs inside the failure handler (second reviewer, finding 1) -----------------------------------------
    @staticmethod
    def probe_behaves(stack, how, seen):
        """Replace the one subprocess.run that asks origin where gh-pages is (git ls-remote in a pages clone); everything else runs for real."""
        real = subprocess.run

        def run(cmd, *a, **kw):
            if isinstance(cmd, list) and "ls-remote" in cmd and any("pages-" in str(c) for c in cmd):
                seen.append(kw)
                return how(cmd, kw)
            return real(cmd, *a, **kw)
        stack.enter_context(mock.patch.object(subprocess, "run", run))

    @staticmethod
    def hangs(cmd, kw):
        """A dead network: no answer. Without a timeout the real call never returns, so the stub says so instead of hanging the test."""
        if kw.get("timeout") is None:
            raise AssertionError("git ls-remote runs without a timeout: on a dead network the failure note would never be printed")
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    @staticmethod
    def second_ctrl_c(cmd, kw):
        raise KeyboardInterrupt()

    def landed_then_interrupted(self, how):
        """The push lands, Ctrl+C hits right after it, and the read of origin that follows behaves as `how` says. Returns what was printed."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        seen, ledger = [], []
        with ExitStack() as st:
            self.around_the_push(st, after=_interrupt)
            self.probe_behaves(st, how, seen)
            st.enter_context(mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": ledger.append((fact, evidence))))
            calls = self.recorded(st, "pages_revert_note", "pages_not_landed_note", "pages_unknown_note")
            with self.assertRaises(KeyboardInterrupt):
                go(w, "--yes-publish")
        return calls, seen, ledger

    def test_a_hanging_remote_read_times_out_and_the_unknown_note_still_prints(self):
        calls, seen, ledger = self.landed_then_interrupted(self.hangs)
        self.assertEqual(len(seen), 1)
        self.assertTrue(0 < seen[0]["timeout"] <= 120, seen[0].get("timeout"))
        self.assertEqual(seen[0]["env"]["GIT_TERMINAL_PROMPT"], "0", "git must not wait for a password prompt in the failure handler")
        (text,) = calls["pages_unknown_note"]
        self.assertIn("UNKNOWN", text)
        self.assertIn("revert --no-edit", text)
        self.assertTrue(any("UNKNOWN" in f for f, _ in ledger), ledger)

    def test_a_second_ctrl_c_during_the_remote_read_does_not_lose_the_notes(self):
        calls, seen, ledger = self.landed_then_interrupted(self.second_ctrl_c)
        (text,) = calls["pages_unknown_note"]
        self.assertIn("UNKNOWN", text)
        self.assertIn("revert --no-edit", text)
        self.assertTrue(any("UNKNOWN" in f for f, _ in ledger), ledger)

    def test_a_real_failing_git_gives_the_unknown_note(self):
        """No stub: after the push origin really cannot be read (the clone's origin points at a path that is gone). Green on the code
        from before this finding too: the non-zero exit path was always right; it is pinned here because no test ran it."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()

        def break_origin_then_interrupt(t):
            sh(t.repo, "git", "remote", "set-url", "origin", str(w.tmp / "gone.git"))
            raise KeyboardInterrupt()
        ledger = []
        with ExitStack() as st:
            self.around_the_push(st, after=break_origin_then_interrupt)
            st.enter_context(mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": ledger.append((fact, evidence))))
            calls = self.recorded(st, "pages_revert_note", "pages_not_landed_note", "pages_unknown_note")
            with self.assertRaises(KeyboardInterrupt):
                go(w, "--yes-publish")
        (text,) = calls["pages_unknown_note"]
        self.assertIn("UNKNOWN", text)
        self.assertEqual(calls["pages_revert_note"] + calls["pages_not_landed_note"], [])
        self.assertTrue(any("UNKNOWN" in f for f, _ in ledger), ledger)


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


class AfterThePush(Base):
    """Once gh-pages is pushed a failure cannot be undone by the script: it exits non-zero, tells the exact revert, never reverts alone."""

    def revert_commands(self, err):
        return [m.group(1) for m in re.finditer(r"^\s+(git -C .+)$", err, re.M)]

    def no_git_identity(self):
        return no_git_identity(self)

    def assert_revert_note_and_try_it(self, w, err, new_tip):
        self.assertIn("PAGES WAS PUSHED", err)
        self.assertIn(w.pages_before[:12], err)
        self.assertIn(new_tip[:12], err)
        cmds = self.revert_commands(err)
        self.assertEqual(len(cmds), 2, err)
        self.assertIn(f"revert --no-edit {new_tip}", cmds[0])
        self.assertTrue(cmds[1].endswith("push origin HEAD:gh-pages"), cmds[1])
        self.assertNotIn("force", err.lower().replace("no force", "").replace("never force", ""), "the revert is a normal push")
        self.assertEqual(w.pages_tip(), new_tip, "the script itself did NOT revert")
        for c in cmds:                                   # the printed commands really restore the previous beta, on a machine with no git identity
            subprocess.run(c, shell=True, check=True, capture_output=True, env=self.no_git_identity())
        self.assertIn("check_pages_release.py", err, "the note says to run the check by hand before reverting (a rate limit is not a broken release)")
        self.assertIn("api.github.com", err)
        self.assertEqual(w.pages_channels()["beta"]["tag"], OLD_TAG)
        self.assertIn(f"releases/{OLD_TAG}/app.bin", sh(w.origin, "git", "ls-tree", "-r", "--name-only", "gh-pages"))

    def test_the_check_fails_after_the_push_the_release_stays_a_draft(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, chk = go(w, "--yes-publish", check=FakeCheck(w, results=[1]))
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(len(chk.calls), 1)
        (r,) = w.state()["releases"]
        self.assertTrue(r["draft"], "not published: the check failed first")
        self.assert_revert_note_and_try_it(w, err, chk.calls[0]["pages_tip"])

    def test_the_revert_note_says_what_to_do_when_the_revert_push_is_rejected(self):
        """Someone pushes on top after ours landed: the printed revert is then rejected (non-fast-forward). The note says to fetch, reset to origin
        and revert again; this runs that and shows it ends with the previous beta back and their commit kept (second reviewer, finding 5)."""
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, _ = go(w, "--yes-publish", check=FakeCheck(w, results=[1]))
        self.assertEqual(rc, 2, out + err)
        revert, push = self.revert_commands(err)
        clone = re.search(r'git -C "([^"]+)"', revert).group(1)
        other = w.tmp / "someone-else"                                           # a second clone pushes on top of ours
        sh(w.tmp, "git", "clone", "-q", "--branch", "gh-pages", str(w.origin), str(other))
        sh(other, "git", "commit", "--allow-empty", "-qm", "someone pushed on top of ours")
        sh(other, "git", "push", "-q", "origin", "gh-pages")
        env = no_git_identity(self)
        run_printed(revert, env)
        rejected = subprocess.run(push, shell=True, capture_output=True, text=True, env=env)
        self.assertNotEqual(rejected.returncode, 0, "the printed push is rejected: origin moved")
        (hint,) = [ln for ln in err.splitlines() if "non-fast-forward" in ln and "PAGES WAS PUSHED" not in ln]
        for step in (f'git -C "{clone}" fetch origin gh-pages', f'git -C "{clone}" reset --hard origin/gh-pages'):
            self.assertIn(step, hint)
            run_printed(step, env)
        run_printed(revert, env)
        run_printed(push, env)
        self.assertEqual(w.pages_channels()["beta"]["tag"], OLD_TAG)
        self.assertEqual(sh(w.origin, "git", "log", "-1", "--format=%s", "gh-pages~1"), "someone pushed on top of ours")

    def test_the_unknown_note_says_it_too(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        plan = {"dir": w.tmp / "clone-x", "prev": "a" * 40, "new": "b" * 40, "identity": ("n", "e@x")}
        buf = io.StringIO()
        with mock.patch.object(bp, "ledger_publish_line", lambda *a, **k: None), redirect_stderr(buf):
            bp.pages_unknown_note(plan, "v2.0.0-beta.440", "2.0.0-beta.440")
        self.assertIn("non-fast-forward", buf.getvalue())
        self.assertIn("reset --hard origin/gh-pages", buf.getvalue())

    def test_the_publish_fails_after_the_push(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        w.state(patch_makes_latest=True)                 # step 8 refuses: the beta became the latest release
        rc, out, err, chk = go(w, "--yes-publish")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("became the latest release", err)
        self.assert_revert_note_and_try_it(w, err, chk.calls[0]["pages_tip"])

    def test_the_second_check_fails_after_the_publish(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        rc, out, err, chk = go(w, "--yes-publish", check=FakeCheck(w, results=[0, 1]))
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(len(chk.calls), 2)
        self.assert_revert_note_and_try_it(w, err, chk.calls[0]["pages_tip"])

    def test_a_crash_or_ctrl_c_during_the_check_still_prints_the_revert_note(self):
        """The Pages check waits up to 15 minutes after the push: an exception or Ctrl+C there is exactly when the revert commands are needed."""
        for exc in (RuntimeError("the check crashed"), KeyboardInterrupt()):
            with self.subTest(type(exc).__name__):
                w = PagesWorld(self)
                w.two_dry_runs_on_record()

                def crashing(argv, exc=exc):
                    raise exc

                notes = []
                real = bp.pages_revert_note
                with mock.patch.object(bp, "pages_revert_note", lambda *a: (notes.append(a), real(*a))[1]):
                    with self.assertRaises(type(exc)):
                        go(w, "--yes-publish", check=crashing)
                self.assertEqual(len(notes), 1, "the revert note is printed exactly once")
                plan = notes[0][0]
                self.assertEqual(plan["new"], w.pages_tip(), "the note names the commit that is on origin/gh-pages")

    def test_the_ledger_gets_a_line_per_pages_fact(self):
        """AC2/AC3 of TASK-3370: pushed, check PASS on the draft, check PASS on the published release; on a failure the revert commands."""
        for fail in (False, True):
            with self.subTest(failed_check=fail):
                w = PagesWorld(self)
                w.two_dry_runs_on_record()
                lines = []
                with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": lines.append((fact, evidence))):
                    go(w, "--yes-publish", check=FakeCheck(w, results=[1] if fail else []))
                facts = [f for f, _ in lines]
                self.assertTrue(any(f.startswith("Pages PUSHED ") for f in facts), facts)
                if fail:
                    self.assertFalse(any("check PASS" in f for f in facts), facts)
                    (revert,) = [e for f, e in lines if f.endswith("but the run failed afterwards")]
                    self.assertIn("revert --no-edit", revert)
                    self.assertIn("push origin HEAD:gh-pages", revert)
                else:
                    self.assertTrue(any(f.startswith("Pages check PASS on the draft") for f in facts), facts)
                    self.assertTrue(any(f.startswith("Pages check PASS on the published release") for f in facts), facts)
                    self.assertFalse(any("but the run failed" in f for f in facts), facts)

    def test_a_failure_before_the_push_prints_no_revert_note(self):
        w = PagesWorld(self)
        w.two_dry_runs_on_record()
        w.state(drop_asset_named="otgw_capture.py")      # the draft is refused at step 7, before Pages is pushed
        rc, out, err, chk = go(w, "--yes-publish")
        self.assertEqual(rc, 2)
        self.assertNotIn("PAGES WAS PUSHED", err)
        self.assertEqual(w.pages_tip(), w.pages_before, "gh-pages untouched")
        self.assertEqual(chk.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
