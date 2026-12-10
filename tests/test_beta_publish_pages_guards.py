"""What beta_publish.py refuses before it pushes anything to gh-pages (TASK-3370): a missing or unusable Pages branch, a downgrade, an origin
that is not GitHub, credentials in a URL, an unreadable channels.json. The default step itself is in test_beta_publish_pages_default.py."""
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_beta_publish as tb  # noqa: E402
from test_beta_publish import Base, bp, sh  # noqa: E402
from beta_publish_pages_support import PagesWorld, go  # noqa: E402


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


if __name__ == "__main__":
    unittest.main(verbosity=2)
