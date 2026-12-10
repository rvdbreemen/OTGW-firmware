"""What beta_publish.py says and does when something goes wrong after it started the gh-pages push (TASK-3370): rejected, interrupted before or
after it landed, an unreadable remote, a failed check or publish, and the printed commands that put the previous beta back."""
import io
import re
import subprocess
import sys
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_beta_publish import Base, bp, sh  # noqa: E402
from beta_publish_pages_support import OLD_TAG, _interrupt, printed_commands, run_printed, no_git_identity, PagesWorld, FakeCheck, go  # noqa: E402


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
        self.assertEqual(run_printed(verdict, env), "origin/gh-pages", "ours landed: it is inside origin/gh-pages")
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
