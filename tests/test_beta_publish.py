#!/usr/bin/env python3
"""TASK-3090: scripts/beta_publish.py against a fake gh (tests/fixtures/fake_gh.py) and a real local git repo.

Every refusal is tested for what matters most: it stops BEFORE anything is created (no draft, no tag on origin).
The happy paths run the real script end to end: dry run (throw-away tag, draft deleted again) and a real run
(tag pushed, draft, publish, re-download).

    python tests/test_beta_publish.py
    BETA_PUBLISH_SCRIPT=<path> python tests/test_beta_publish.py     # run the same tests against a mutant copy
"""
import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("BETA_PUBLISH_SCRIPT", HERE.parent / "scripts" / "beta_publish.py"))
FAKE_GH = HERE / "fixtures" / "fake_gh.py"
sys.path.insert(0, str(SCRIPT.parent))
import importlib.util  # noqa: E402
from unittest import mock  # noqa: E402

_spec = importlib.util.spec_from_file_location("beta_publish_under_test", SCRIPT)
bp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bp)
REAL_ORIGIN_HOSTS = getattr(bp, "PAGES_ORIGIN_HOSTS", None)      # what a real run accepts as origin host; the test world's origin is a local bare repo

NOON = datetime.datetime(2026, 12, 21, 12, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))
TAG, SEMVER = "v2.0.0-beta.440", "2.0.0-beta.440"
EM = "—"

# The capture tools as the repo has them (LF) and as a Windows build zips them (CRLF for .bat and .py): the zip is built from a Windows
# checkout, so a loose copy that is the zip member differs from the git blob by line endings only. otgw_capture.py imports a sibling module.
CAPTURE_SRC = {
    "capture-mqtt-debug.bat": b"@echo off\nrem capture launcher\n",
    "capture-mqtt-debug.sh": b"#!/usr/bin/env bash\necho capture launcher\n",
    "capture-mqtt-debug-macos.sh": b"#!/usr/bin/env bash\nexec capture-mqtt-debug.sh\n",
    "otgw_capture.py": b"import json\nimport sat_log_to_csv\nprint('capture')\n",
    "sat_log_to_csv.py": b"# sat log parser\n",
}


# The vendored paho wheel: binary, compared byte for byte (the CRLF inside must survive)
WHEEL_NAME = "paho_mqtt-2.1.0-py3-none-any.whl"
WHEEL_BYTES = b"PK\x03\x04 not a real wheel, CRLF inside\r\n\x00\xff"
CAPTURE_NAMES = [*CAPTURE_SRC, WHEEL_NAME]


def as_built_on_windows(name, data):
    return data.replace(b"\n", b"\r\n") if name.endswith((".bat", ".py")) else data


def sh(cwd, *a):
    p = subprocess.run(a, cwd=cwd, capture_output=True, text=True, check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@t"})
    return p.stdout.strip()


def notes_text(extra=0):
    parts = ["# OTGW-firmware v2.0.0-beta.440 Release Notes\n\nHeader.\n",
             "## What this beta is\n\nA beta.\n",
             "## What changed since beta.439\n\n- TASK-1 a change\n",
             "## Old stuff nobody needs twice\n\n" + ("old line\n" * extra),
             "## SAT is off by default\n\nSAT text.\n",
             "## How to report\n\nHere.\n"]
    return "\n".join(parts)


class World:
    """repo + bare origin + build dir + fake gh state; built fresh for every test."""

    def __init__(self, tc, hash_of="candidate"):
        self.tmp = Path(tempfile.mkdtemp(prefix="bp-test-"))
        tc.addCleanup(shutil.rmtree, self.tmp, True)
        # the bare origin sits where a GitHub remote of the repository would (beta_publish.py refuses to push Pages to an origin that is not
        # --slug); it is a local path, so the host rule (GitHub only) is switched off here: self.origin_hosts = REAL_ORIGIN_HOSTS turns it on
        self.origin_hosts = None
        # the publish window (07:00 to 22:00) reads the clock: every test runs at noon unless it sets another time
        self.now = NOON
        self.origin, self.repo, self.build = self.tmp / "rvdbreemen" / "OTGW-firmware.git", self.tmp / "repo", self.tmp / "build"
        self.ghdir, self.scratch, self.ledger = self.tmp / "gh", self.tmp / "scratch", self.tmp / "ledger.tsv"
        sh(self.tmp, "git", "init", "-q", "--bare", str(self.origin))
        sh(self.tmp, "git", "init", "-q", "-b", "dev", str(self.repo))
        # beta_publish.py runs git tag -a in this repo; the sh() env identity does not reach it, and a machine without a global identity
        # (a container) refuses the tag. A repo-local identity keeps the test independent of any global git config.
        sh(self.repo, "git", "config", "user.name", "t"), sh(self.repo, "git", "config", "user.email", "t@t")
        sh(self.repo, "git", "remote", "add", "origin", str(self.origin))
        (self.repo / "src").mkdir()
        (self.repo / "src" / "a.cpp").write_text("v0\n")
        (self.repo / "scripts").mkdir()
        for cap_name, cap_data in CAPTURE_SRC.items():
            (self.repo / "scripts" / cap_name).write_bytes(cap_data)
        (self.repo / "scripts" / "unrelated_tool.py").write_bytes(b"# a host-only tool the capture tool does not import\n")
        (self.repo / "scripts" / "vendor").mkdir()
        (self.repo / "scripts" / "vendor" / WHEEL_NAME).write_bytes(WHEEL_BYTES)
        sh(self.repo, "git", "add", "."), sh(self.repo, "git", "commit", "-qm", "base")
        self.base = sh(self.repo, "git", "rev-parse", "HEAD")
        (self.repo / "src" / "a.cpp").write_text("v1\n")
        sh(self.repo, "git", "commit", "-qam", "candidate (src change)")
        self.cand = sh(self.repo, "git", "rev-parse", "HEAD")
        (self.repo / "notes.md").write_text("docs\n")
        sh(self.repo, "git", "add", "."), sh(self.repo, "git", "commit", "-qm", "release commit (docs only)")
        self.rel = sh(self.repo, "git", "rev-parse", "HEAD")
        sh(self.repo, "git", "push", "-q", "origin", "dev")
        self.ghdir.mkdir()
        (self.ghdir / "state.json").write_text("{}")
        self.make_build(self.cand[:7])
        self.verdict = self.tmp / "verdict.txt"
        self.write_verdict()
        self.notes = self.tmp / "notes.md"
        self.notes.write_text(notes_text(), encoding="utf-8")
        self.ledger.write_text("")
        # TASK-3176: the per-build ledger gate (scripts/buildledger.py) reads the REAL OTGW-field-data/_builds unless told otherwise; the
        # older tests are about the other gates, so it is OFF by default and the LedgerGate tests below switch it on in a temp dir
        self.bl_dir = self.tmp / "buildledgers"
        self.env = {"OTGW_BUILD_LEDGER": "0", "OTGW_BUILD_LEDGER_DIR": str(self.bl_dir)}

    # build dir ------------------------------------------------------------------------------------------------
    def make_build(self, githash):
        shutil.rmtree(self.build, ignore_errors=True)
        self.build.mkdir()
        self.full = f"{SEMVER}+{githash}"
        n = bp.asset_names(self.full)
        self.names = n
        for key in ("app", "fs", "merged", "elf", "safeboot"):
            (self.build / n[key]).write_bytes((key * 100).encode() + githash.encode())
        with zipfile.ZipFile(self.build / n["zip"], "w") as z:
            for name in (n["merged"], "flash_otgw.bat", "flash_otgw.sh"):
                z.writestr(name, "x" * 50)
            for key in ("app", "fs"):       # the zip carries the images of the build, as the real one does (the Pages step compares them)
                z.writestr(n[key], (self.build / n[key]).read_bytes())
            for name, data in CAPTURE_SRC.items():
                z.writestr(name, as_built_on_windows(name, data))
            z.writestr(f"vendor/{WHEEL_NAME}", WHEEL_BYTES)
        self.soaked = hashlib.sha256((self.build / n["app"]).read_bytes()).hexdigest()

    def write_verdict(self, verdict="PASS", minutes="60", sha=None, extra=()):
        lines = [f"verdict: {verdict}", f"soak_minutes: {minutes}"] + ([f"sha256: {sha}"] if sha else []) + list(extra)
        self.verdict.write_text("\n".join(lines) + "\n")

    # gh state ---------------------------------------------------------------------------------------------------
    def state(self, **set_):
        p = self.ghdir / "state.json"
        st = json.loads(p.read_text())
        if set_:
            st.update(set_)
            p.write_text(json.dumps(st))
        return st

    def two_dry_runs_on_record(self):
        self.ledger.write_text("t\t2.0.0-beta.430\tok\nt\t2.0.0-beta.435\tok\n")

    # run ----------------------------------------------------------------------------------------------------------
    def run(self, *extra, tag=TAG, theme="web UI polish", notes=None, soaked=None, commit=None, pages=False):
        # TASK-3370: the Pages step is the default of the script; these tests are about the other steps, so they switch it off
        # unless they ask for it (pages=True) or use the local-only --pages-dir
        if not pages and "--pages-dir" not in extra and "--no-pages" not in extra:
            extra = (*extra, "--no-pages")
        argv = ["--tag", tag, "--release-commit", commit or self.rel, "--build-dir", str(self.build),
                "--soaked-sha256", soaked or self.soaked, "--verdict", str(self.verdict),
                "--notes", str(notes or self.notes), "--theme", theme, "--repo", str(self.repo),
                "--scratch", str(self.scratch), "--ledger", str(self.ledger), *extra]
        out, err = io.StringIO(), io.StringIO()
        os.environ["FAKE_GH_DIR"] = str(self.ghdir)
        with mock.patch.dict(os.environ, self.env), redirect_stdout(out), redirect_stderr(err), \
                mock.patch.object(bp, "PAGES_ORIGIN_HOSTS", self.origin_hosts, create=True), \
                mock.patch.object(bp, "_now", lambda: self.now, create=True):
            rc = bp.main(argv, gh_cmd=[sys.executable, str(FAKE_GH)])
        return rc, out.getvalue(), err.getvalue()

    def remote_tags(self):
        return sh(self.repo, "git", "ls-remote", "--tags", "origin").split()


class Base(unittest.TestCase):
    def refused(self, w, needle, *extra, **kw):
        rc, out, err = w.run(*extra, **kw)
        self.assertEqual(rc, 2, f"expected a refusal, got rc={rc}\n{out}\n{err}")
        self.assertIn(needle, err)
        self.assertEqual(w.state().get("releases", []), [], "a refusal must not leave a release behind")
        self.assertEqual(w.remote_tags(), [], "a refusal must not push a tag")
        return out, err


class Refusals(Base):
    def test_soaked_sha_mismatch(self):
        w = World(self)
        self.refused(w, "not the binary that was soaked", "--dry-run", soaked="0" * 64)

    def test_build_file_changed_after_soak(self):
        w = World(self)
        (w.build / w.names["app"]).write_bytes(b"patched after the soak")
        self.refused(w, "not the binary that was soaked", "--dry-run")

    def test_verdict_not_pass(self):
        w = World(self)
        w.write_verdict(verdict="FAIL")
        self.refused(w, "not PASS", "--dry-run")

    def test_soak_too_short(self):
        w = World(self)
        w.write_verdict(minutes="59")
        self.refused(w, "59 min", "--dry-run")

    # TASK-3466: the class small (15 min, Robert 2026-12-16 "15 min voor klein") is for soaks of builds that are not published; the tool
    # that publishes takes the full 60 min on the published binary, whatever the verdict file says (Coordinator, 2026-12-17).
    def test_a_15_min_soak_is_refused_with_or_without_the_class_small(self):
        w = World(self)
        w.write_verdict(minutes="15")
        self.refused(w, "15 min", "--dry-run")
        w.write_verdict(minutes="15", extra=["soak_class: small", "reason: docs only", "reference_build: abcdef1"])
        self.refused(w, "never applies to a publish", "--dry-run")

    def test_class_small_is_refused_even_with_60_min(self):
        w = World(self)
        w.write_verdict(minutes="60", extra=["soak_class: small", "reason: docs only", "reference_build: abcdef1"])
        self.refused(w, "never applies to a publish", "--dry-run")

    def test_60_min_without_a_class_passes_the_verdict_step(self):
        w = World(self)
        w.write_verdict(minutes="60")
        self.assertEqual(bp.read_verdict(str(w.verdict), w.soaked), 60.0)

    def test_verdict_for_another_binary(self):
        w = World(self)
        w.write_verdict(sha="f" * 64)
        self.refused(w, "another binary", "--dry-run")

    def test_verdict_missing(self):
        w = World(self)
        w.verdict.unlink()
        self.refused(w, "not found", "--dry-run")

    def test_zip_githash_not_the_release_commit_and_src_changed(self):
        w = World(self)
        w.make_build(w.base[:7])           # the soaked binary is from BEFORE the src change the tag contains
        self.refused(w, "src/ changed", "--dry-run")

    def test_zip_githash_unknown_commit(self):
        w = World(self)
        w.make_build("deadbee")
        self.refused(w, "not a commit", "--dry-run")

    def test_em_dash_in_notes(self):
        w = World(self)
        w.notes.write_text(notes_text() + f"\nA line {EM} with a dash.\n", encoding="utf-8")
        self.refused(w, "em dash", "--dry-run")

    def test_latest_flag(self):
        w = World(self)
        self.refused(w, "never the latest", "--dry-run", "--latest")

    def test_stable_tag(self):
        w = World(self)
        self.refused(w, "not a 2.x beta tag", "--dry-run", tag="v2.0.0")

    def test_missing_asset(self):
        w = World(self)
        (w.build / w.names["elf"]).unlink()
        self.refused(w, "missing or empty build file", "--dry-run")

    def test_two_flash_zips_for_one_tag(self):
        w = World(self)
        shutil.copy(w.build / w.names["zip"], w.build / w.names["zip"].replace(w.full.split("+")[1], "abcdef0"))
        self.refused(w, "several flash zips", "--dry-run")

    def test_zip_without_flash_scripts(self):
        w = World(self)
        with zipfile.ZipFile(w.build / w.names["zip"], "w") as z:
            for name in (w.names["app"], w.names["fs"], w.names["merged"]):
                z.writestr(name, "x")
        self.refused(w, "flash_otgw.bat", "--dry-run")

    def test_real_run_needs_yes_publish(self):
        w = World(self)
        w.two_dry_runs_on_record()
        self.refused(w, "--yes-publish")

    def test_real_run_refused_without_two_dry_runs(self):
        w = World(self)
        w.ledger.write_text("t\t2.0.0-beta.435\tok\n")
        self.refused(w, "the gate is 2", "--yes-publish")

    def test_same_beta_twice_counts_once(self):
        w = World(self)
        w.ledger.write_text("t\t2.0.0-beta.435\tok\nu\t2.0.0-beta.435\tok\n")
        self.refused(w, "the gate is 2", "--yes-publish")

    def test_real_run_release_commit_not_on_origin(self):
        w = World(self)
        w.two_dry_runs_on_record()
        (w.repo / "later.md").write_text("x")
        sh(w.repo, "git", "add", "."), sh(w.repo, "git", "commit", "-qm", "unpushed")
        self.refused(w, "not on origin/dev", "--yes-publish", commit=sh(w.repo, "git", "rev-parse", "HEAD"))

    def test_real_run_tag_already_on_origin(self):
        w = World(self)
        w.two_dry_runs_on_record()
        sh(w.repo, "git", "push", "-q", "origin", f"{w.rel}:refs/tags/{TAG}")
        rc, out, err = w.run("--yes-publish")
        self.assertEqual(rc, 2)
        self.assertIn("exists on origin", err)
        self.assertEqual(w.state().get("releases", []), [])

    def test_auth_failure(self):
        w = World(self)
        w.state(auth_fail=True)
        self.refused(w, "auth status", "--dry-run")


class Body(Base):
    def test_long_notes_become_the_shortened_body(self):
        w = World(self)
        w.notes.write_text(notes_text(extra=20000), encoding="utf-8")                  # about 160 KB
        self.assertGreater(len(w.notes.read_text(encoding="utf-8")), bp.MAX_BODY)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("shortened", out)
        sent = (w.scratch / "body.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(sent), bp.MAX_BODY)
        self.assertIn("## What changed since beta.439", sent)
        self.assertIn("## Earlier changes", sent)
        self.assertIn(f"https://github.com/{bp.REPO_SLUG}/blob/{TAG}/docs/releases/RELEASE_NOTES_{SEMVER}.md", sent)
        self.assertIn("## SAT is off by default", sent)
        self.assertIn("## How to report", sent)
        self.assertNotIn("old line", sent)

    def test_long_notes_without_cut_headings_are_refused(self):
        w = World(self)
        w.notes.write_text("# t\n\n" + "line\n" * 40000)
        self.refused(w, "lack the", "--dry-run")

    def test_real_note_layout_several_what_changed_sections_and_sat_is_off_by_default(self):
        w = World(self)
        text = notes_text(extra=20000).replace(
            "## Old stuff nobody needs twice",
            "## What changed since beta.430\n\n- older list\n\n## What changed since beta.420\n\n" + "older line\n" * 20000)
        w.notes.write_text(text, encoding="utf-8")
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        sent = (w.scratch / "body.md").read_text(encoding="utf-8")
        self.assertIn("- TASK-1 a change", sent)
        self.assertNotIn("older list", sent)
        self.assertIn("## SAT is off by default", sent)

    def test_notes_that_call_sat_experimental_are_refused(self):
        w = World(self)
        w.notes.write_text(notes_text().replace("SAT text.", "SAT is still experimental."), encoding="utf-8")
        self.refused(w, "experimental", "--dry-run")

    def test_heat_pump_type_line_may_stay_experimental(self):
        for hp in ("heat pump", "heat-pump", "warmtepomp", "Wärmepumpe", "αντλία θερμότητας"):
            with self.subTest(hp=hp):
                w = World(self)
                w.notes.write_text(notes_text().replace("SAT text.", f"SAT with the on/off {hp} type is experimental."),
                                   encoding="utf-8")
                rc, out, err = w.run("--dry-run")
                self.assertEqual(rc, 0, out + err)

    def test_old_sat_heading_is_refused_in_long_notes(self):
        w = World(self)
        w.notes.write_text(notes_text(extra=20000).replace("## SAT is off by default", "## SAT is opt-in"), encoding="utf-8")
        self.refused(w, "SAT is off by default", "--dry-run")

    def test_short_notes_go_out_whole(self):
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        # whole notes plus the fixed layout line (TASK-3573) and nothing else
        body = (w.scratch / "body.md").read_text(encoding="utf-8")
        self.assertEqual(body.replace(bp.LAYOUT_LINE + "\n\n", "", 1), notes_text())


class DryRun(Base):
    def test_dry_run_end_to_end(self):
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        for n in range(1, 9):
            self.assertIn(f"[ {n}]", out)
        st = w.state()
        self.assertEqual(st["releases"], [], "the throw-away draft is deleted")
        self.assertEqual(w.remote_tags(), [], "nothing was pushed")
        self.assertEqual(sh(w.repo, "git", "tag", "--list"), "", "the local throw-away tag is deleted")
        creates = [a for a in st["log"] if a[:2] == ["release", "create"]]
        self.assertEqual(len(creates), 1)
        c = creates[0]
        self.assertIn("-dryrun.", c[2])
        self.assertTrue(c[2].startswith(TAG))
        for flag in ("--draft", "--prerelease", "--latest=false", "--target"):
            self.assertIn(flag, c)
        self.assertNotIn("--verify-tag", c)
        self.assertEqual(c[c.index("--target") + 1], w.rel)
        given = sorted(Path(x).name for x in c if x.endswith((".zip", ".bin", ".elf", ".bat", ".sh", ".py", ".whl")) or x.endswith("SHA256SUMS"))
        # TASK-3116: the app and filesystem images stay inside the flash zip, they are not uploaded one by one;
        # the capture tools go up loose as well (Robert, 2026-12-10)
        loose = [w.names[k] for k in ("zip", "merged", "elf", "safeboot")]
        self.assertEqual(given, sorted([*loose, "SHA256SUMS", *CAPTURE_NAMES]))
        self.assertEqual(bp.loose_asset_violations(given), [])
        self.assertEqual(w.ledger.read_text().split("\t")[1:], [SEMVER, "ok\n"])

    def test_sha256sums_cover_the_uploaded_assets(self):
        w = World(self)
        self.assertEqual(w.run("--dry-run")[0], 0)
        lines = (w.scratch / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(lines), 4 + len(CAPTURE_NAMES))   # TASK-3116: zip, merged-full, elf, safeboot, no inner zip names; plus the loose capture assets
        for line in lines:
            digest, name = line.split("  ")
            path = w.build / name if (w.build / name).exists() else w.scratch / "capture" / name
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertFalse((w.build / "SHA256SUMS").exists(), "SHA256SUMS belongs in the scratch dir, not build/")

    def test_docs_only_release_commit_accepts_candidate_zip(self):
        w = World(self)                         # zip githash = candidate, release commit = docs-only child
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("ancestor of the release commit", out)

    def test_zip_githash_equal_to_release_commit(self):
        w = World(self)
        w.make_build(w.rel[:7])
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("zip githash is the release commit", out)

    def test_draft_with_a_wrong_size_is_refused_and_removed(self):
        w = World(self)
        w.state(shrink_asset=True)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 2)
        self.assertIn("sizes differ", err)
        self.assertEqual(w.state()["releases"], [], "the dry run removes its draft even when it refuses")
        self.assertEqual(sh(w.repo, "git", "tag", "--list"), "")
        self.assertEqual(w.ledger.read_text(), "", "a failed dry run is not recorded")

    def test_draft_missing_an_asset_is_refused_and_removed(self):
        w = World(self)
        w.state(drop_asset=True)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 2)
        self.assertIn("asset names differ", err)
        self.assertEqual(w.state()["releases"], [])

    def test_draft_that_cannot_be_deleted_is_reported(self):
        w = World(self)
        w.state(delete_fails=True)
        rc, out, err = w.run("--dry-run")
        self.assertNotEqual(rc, 0)
        self.assertEqual(sh(w.repo, "git", "tag", "--list"), "")


class BuildCommit(Base):
    """--build-commit: a docs-only release commit on top of a named fix build (beta.451 case)."""

    def add_commit(self, w, path, text, msg):
        f = w.repo / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        sh(w.repo, "git", "add", "."), sh(w.repo, "git", "commit", "-qm", msg)
        sh(w.repo, "git", "push", "-q", "origin", "dev")
        return sh(w.repo, "git", "rev-parse", "HEAD")

    def test_docs_only_release_commit_on_the_named_build(self):
        w = World(self)
        rc, out, err = w.run("--dry-run", "--build-commit", w.cand)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"build commit {w.cand[:9]} is an ancestor of the release commit", out)

    def test_release_commit_equal_to_the_build_commit(self):
        w = World(self)
        w.make_build(w.rel[:7])
        rc, out, err = w.run("--dry-run", "--build-commit", w.rel)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("build commit and the release commit", out)

    def test_zip_from_another_build_than_the_named_one(self):
        w = World(self)
        self.refused(w, "is not the --build-commit", "--dry-run", "--build-commit", w.base)

    def test_unknown_build_commit(self):
        w = World(self)
        self.refused(w, "is not a commit", "--dry-run", "--build-commit", "deadbeef")

    def test_a_host_only_script_change_after_the_build_is_accepted(self):
        """beta.458: a scripts/ file the build does not use (SAT host tools, load tests) is not a different binary.
        The scripts the build uses are checked in tests/test_release_assets_3116.py (BuildScripts)."""
        w = World(self)
        rel2 = self.add_commit(w, "scripts/tool.py", "x\n", "tool change")
        rc, out, err = w.run("--dry-run", "--build-commit", w.cand, commit=rel2)
        self.assertEqual(rc, 0, out + err)
        rc, out, err = w.run("--dry-run", commit=rel2)         # without the flag the normal path is as before
        self.assertEqual(rc, 0, out + err)

    def test_build_py_and_platformio_changes_are_refused(self):
        for name in ("build.py", "platformio.ini"):
            w = World(self)
            rel2 = self.add_commit(w, name, "x\n", "change " + name)
            self.refused(w, f"{name} changed", "--dry-run", "--build-commit", w.cand, commit=rel2)

    def test_build_commit_not_an_ancestor_of_the_release_commit(self):
        w = World(self)
        w.make_build(w.rel[:7])
        self.refused(w, "not an ancestor", "--dry-run", "--build-commit", w.rel, commit=w.cand)


class RequireText(Base):
    def test_required_text_present_in_a_full_body(self):
        w = World(self)
        rc, out, err = w.run("--dry-run", "--require-text", "SAT text.")
        self.assertEqual(rc, 0, out + err)

    def test_required_text_missing_is_refused(self):
        w = World(self)
        self.refused(w, "lacks the required text", "--dry-run", "--require-text", "SAT-on check: 12 of 12")

    def test_required_text_that_the_shortening_cuts_is_refused(self):
        w = World(self)
        w.notes.write_text(notes_text(extra=20000).replace("old line\n", "old line SAT-on 12/12\n", 1), encoding="utf-8")
        self.refused(w, "lacks the required text", "--dry-run", "--require-text", "SAT-on 12/12")

    def test_disclaimer_survives_the_shortening(self):
        w = World(self)
        text = notes_text(extra=20000).replace("Header.\n", "Header.\n\n> **Disclaimer: this is a beta.**\n", 1)
        w.notes.write_text(text, encoding="utf-8")
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)

    def test_disclaimer_in_the_cut_part_is_refused(self):
        w = World(self)
        text = notes_text(extra=20000).replace("old line\n", "**Disclaimer** in the cut part\n", 1)
        w.notes.write_text(text, encoding="utf-8")
        self.refused(w, "lost the disclaimer", "--dry-run")


class AppendBody(Base):
    """--append-body FILE: appended after the shortening, in front of the footer, and itself required."""

    def para(self, w, text="Soak: 60 minutes on one unit, PASS."):
        f = w.tmp / "append.md"
        f.write_text(text + "\n", encoding="utf-8")
        return f

    def body_of(self, w):
        return (w.scratch / "body.md").read_text(encoding="utf-8")

    def test_full_notes_get_the_paragraph_before_the_footer(self):
        w = World(self)
        rc, out, err = w.run("--dry-run", "--append-body", str(self.para(w)))
        self.assertEqual(rc, 0, out + err)
        b = self.body_of(w)
        self.assertIn("Soak: 60 minutes on one unit, PASS.", b)
        self.assertLess(b.index("Soak: 60 minutes"), b.index("## How to report"))
        self.assertGreater(b.index("Soak: 60 minutes"), b.index("SAT text."))

    def test_shortened_body_gets_the_paragraph_after_the_cut(self):
        w = World(self)
        w.notes.write_text(notes_text(extra=20000), encoding="utf-8")
        rc, out, err = w.run("--dry-run", "--append-body", str(self.para(w)))
        self.assertEqual(rc, 0, out + err)
        b = self.body_of(w)
        self.assertIn("shortened", out)
        self.assertIn("+ appended text", out)
        self.assertNotIn("old line", b)
        self.assertLess(b.index("Soak: 60 minutes"), b.index("## How to report"))

    def test_every_body_tells_old_layout_units_to_do_the_usb_step(self):
        # TASK-3573: the line is added when the notes lack it, in the full and in the shortened body, once, before the footer.
        for extra in (0, 20000):
            w = World(self)
            if extra:
                w.notes.write_text(notes_text(extra=extra), encoding="utf-8")
            rc, out, err = w.run("--dry-run")
            self.assertEqual(rc, 0, out + err)
            b = self.body_of(w)
            self.assertEqual(b.count(bp.LAYOUT_LINE), 1)
            self.assertLess(b.index(bp.LAYOUT_LINE), b.index("## How to report"))
        self.assertNotIn(chr(0x2014), bp.LAYOUT_LINE)

    def test_the_layout_line_is_not_added_twice(self):
        w = World(self)
        w.notes.write_text(notes_text() + "\n" + bp.LAYOUT_LINE + "\n", encoding="utf-8")
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.body_of(w).count(bp.LAYOUT_LINE), 1)

    def test_paragraph_without_a_footer_goes_to_the_end(self):
        w = World(self)
        w.notes.write_text(notes_text().replace("## How to report\n\nHere.\n", ""), encoding="utf-8")
        rc, out, err = w.run("--dry-run", "--append-body", str(self.para(w)))
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(self.body_of(w).rstrip().endswith("Soak: 60 minutes on one unit, PASS."))

    def test_without_the_flag_the_body_is_unchanged(self):
        w = World(self)
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("Soak:", self.body_of(w))

    def test_empty_missing_or_em_dash_file_is_refused(self):
        w = World(self)
        self.refused(w, "is empty", "--dry-run", "--append-body", str(self.para(w, "  ")))
        self.refused(w, "cannot read --append-body", "--dry-run", "--append-body", str(w.tmp / "nope.md"))
        self.refused(w, "em dash", "--dry-run", "--append-body", str(self.para(w, "a \u2014 b")))


class RealRun(Base):
    def real(self, w, **state):
        w.two_dry_runs_on_record()
        if state:
            w.state(**state)
        return w.run("--yes-publish")

    def test_real_run_end_to_end(self):
        w = World(self)
        rc, out, err = self.real(w)
        self.assertEqual(rc, 0, out + err)
        for n in range(1, 10):
            self.assertIn(f"[ {n}]", out)
        self.assertIn("PUBLISHED", out)
        # tag: annotated, on the release commit, on origin
        self.assertEqual(sh(w.repo, "git", "cat-file", "-t", TAG), "tag")
        self.assertEqual(sh(w.repo, "git", "rev-parse", f"{TAG}^{{}}"), w.rel)
        self.assertIn(f"refs/tags/{TAG}", w.remote_tags())
        self.assertIn(w.rel, sh(w.repo, "git", "ls-remote", "origin", f"refs/tags/{TAG}^{{}}"))
        # release: published prerelease, still not latest, 7 assets
        st = w.state()
        (r,) = st["releases"]
        self.assertEqual((r["tag"], r["draft"], r["prerelease"]), (TAG, False, True))
        self.assertEqual(st["latest"], "v1.7.10")
        self.assertEqual(len(r["assets"]), 5 + len(CAPTURE_NAMES))   # TASK-3116: four files and SHA256SUMS, no loose .ino.bin / .littlefs.bin; plus the loose capture assets
        create = next(a for a in st["log"] if a[:2] == ["release", "create"])
        for flag in ("--draft", "--prerelease", "--latest=false", "--verify-tag"):
            self.assertIn(flag, create)
        self.assertIn(f"-F draft=false", " ".join(next(a for a in st["log"] if a[:2] == ["api", "-X"] and "PATCH" in a)))
        self.assertIn(f"zip sha256: {hashlib.sha256((w.build / w.names['zip']).read_bytes()).hexdigest()}", out)

    def test_published_asset_differs_after_redownload(self):
        w = World(self)
        rc, out, err = self.real(w, corrupt_download=True)
        self.assertEqual(rc, 2)
        self.assertIn("differs from the local file", err)

    def test_beta_that_became_latest_is_reported(self):
        w = World(self)
        rc, out, err = self.real(w, patch_makes_latest=True)
        self.assertEqual(rc, 2)
        self.assertIn("became the latest", err)

    def test_body_too_long_for_gh_is_a_refusal_not_a_crash(self):
        w = World(self)
        w.notes.write_text(notes_text(extra=20000), encoding="utf-8")
        rc, out, err = self.real(w)
        self.assertEqual(rc, 0, out + err)                 # shortened body fits: the fake enforces 125000
        self.assertLessEqual(len(w.state()["releases"][0]["body"]), 125000)


class LedgerGate(Base):
    """TASK-3176: the per-build ledger gate of a REAL run (scripts/buildledger.py), on in a temp ledger dir. The gate is checked twice: the
    line types before the dry-run gate, and after step 3 bound to the published binary (release githash + .ino.bin sha256)."""

    def world(self):
        w = World(self)
        w.env = {"OTGW_BUILD_LEDGER": "1", "OTGW_BUILD_LEDGER_DIR": str(w.bl_dir)}
        return w

    def ledger(self, w, bench_names=None):
        bl = bp._build_ledger()
        bl.open_ledger(SEMVER, w.bl_dir)
        git = w.cand[:7]
        bl.add(SEMVER, "dev", "build", f"RELEASE BUILD {SEMVER}+{git}: .ino.bin 100 B sha256 {w.soaked[:12]}", "", w.bl_dir)
        bl.add(SEMVER, "bench-tester", "bench", f"OTA of {bench_names or git} on .63 ok", "", w.bl_dir)
        bl.add(SEMVER, "robert", "waiver", f"no extra soak of {bench_names or git}", "", w.bl_dir)
        return bl

    def test_real_run_refused_without_a_build_ledger(self):
        w = self.world()
        w.two_dry_runs_on_record()
        out, err = self.refused(w, "no ledger for " + SEMVER, "--yes-publish")
        self.assertIn("build ledger", err)

    def test_real_run_refused_with_an_empty_build_ledger(self):
        w = self.world()
        w.two_dry_runs_on_record()
        bp._build_ledger().open_ledger(SEMVER, w.bl_dir)
        out, err = self.refused(w, "not ready to publish", "--yes-publish")
        self.assertIn("'build' lines need", err)

    def test_a_complete_ledger_passes_the_first_gate_and_the_next_gate_speaks(self):
        w = self.world()
        self.ledger(w)
        w.ledger.write_text("t\t2.0.0-beta.435\tok\n")          # only one dry run: the dry-run gate refuses, so the ledger gate passed
        out, err = self.refused(w, "the gate is 2", "--yes-publish")
        self.assertIn("the required lines are there", out)

    def test_evidence_of_another_binary_is_refused_after_step_3(self):
        w = self.world()
        self.ledger(w, bench_names="9999999")                     # bench and waiver name another githash than the published one
        w.two_dry_runs_on_record()
        out, err = self.refused(w, "not bound to the published binary", "--yes-publish")
        self.assertIn(w.cand[:7], err)

    def test_the_switch_off_is_printed(self):
        w = self.world()
        w.env["OTGW_BUILD_LEDGER"] = "0"
        w.ledger.write_text("t\t2.0.0-beta.435\tok\n")
        out, err = self.refused(w, "the gate is 2", "--yes-publish")
        self.assertIn("build ledger gate SKIPPED", out)


class SoakWaiver(Base):
    """--soak-waiver (beta.694, 2026-12-21): a PASS soak under 60 min is accepted only with the maintainer's quoted words, which go to
    the step output, the build ledger and the PUBLISHED line. It lifts nothing else: soak_class small, a non-PASS verdict and an
    empty quote stay refused."""
    WORDS = "publeiek beta's mogen, soak mag ingekort worden tot 15 minuten om een beta te publiceren voor deze keer."

    def test_15_min_without_the_waiver_is_still_refused(self):
        w = World(self)
        w.write_verdict(minutes="15")
        self.refused(w, "15 min", "--dry-run")

    def test_15_min_with_the_waiver_passes_and_says_so(self):
        w = World(self)
        w.write_verdict(minutes="15")
        rc, out, err = w.run("--dry-run", "--soak-waiver", self.WORDS)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("WAIVER", out)
        self.assertIn(self.WORDS, out)

    def test_empty_or_blank_waiver_is_refused(self):
        w = World(self)
        w.write_verdict(minutes="15")
        self.refused(w, "--soak-waiver is empty", "--dry-run", "--soak-waiver", "")
        self.refused(w, "--soak-waiver is empty", "--dry-run", "--soak-waiver", "   ")

    def test_the_waiver_does_not_lift_the_class_small(self):
        w = World(self)
        w.write_verdict(minutes="15", extra=["soak_class: small"])
        self.refused(w, "never applies to a publish", "--dry-run", "--soak-waiver", self.WORDS)

    def test_the_waiver_does_not_lift_a_failed_soak(self):
        w = World(self)
        w.write_verdict(verdict="FAIL", minutes="15")
        self.refused(w, "not PASS", "--dry-run", "--soak-waiver", self.WORDS)

    def test_a_real_run_records_the_words_in_the_ledger_and_the_published_line(self):
        w = World(self)
        w.env = {"OTGW_BUILD_LEDGER": "1", "OTGW_BUILD_LEDGER_DIR": str(w.bl_dir)}
        bl = bp._build_ledger()
        bl.open_ledger(SEMVER, w.bl_dir)
        git = w.cand[:7]
        bl.add(SEMVER, "dev", "build", f"RELEASE BUILD {SEMVER}+{git}: .ino.bin 100 B sha256 {w.soaked[:12]}", "", w.bl_dir)
        bl.add(SEMVER, "bench-tester", "bench", f"OTA of {git} on .63 ok", "", w.bl_dir)
        bl.add(SEMVER, "robert", "waiver", f"15 min soak of {git}", "", w.bl_dir)
        w.write_verdict(minutes="15")
        w.two_dry_runs_on_record()
        rc, out, err = w.run("--yes-publish", "--soak-waiver", self.WORDS)
        self.assertEqual(rc, 0, out + err)
        text = bl.ledger_path(SEMVER, w.bl_dir).read_text(encoding="utf-8")
        waiver_rows = [ln for ln in text.splitlines() if "soak WAIVER" in ln and "PUBLISHED" not in ln]
        self.assertEqual(len(waiver_rows), 1, text)
        self.assertIn(self.WORDS.replace("|", "/")[:40], waiver_rows[0])
        published = [ln for ln in text.splitlines() if ln.startswith("|") and f"PUBLISHED {TAG}" in ln]
        self.assertEqual(len(published), 1, text)
        self.assertIn("soak WAIVER", published[0])
        self.assertIn(self.WORDS, out)


class PublishWindow(Base):
    """A real run starts between 07:00 and 22:00 and at least 1 hour after the last public 2.x beta (Robert, 2026-12-24). Nothing is
    created by a refusal; --window-exception goes around it with a reason that is recorded; a dry run only reports."""
    REASON = "hotfix: beta.439 crashes units at boot"

    @staticmethod
    def at(hour, minute=0, second=0):
        return NOON.replace(hour=hour, minute=minute, second=second)

    @staticmethod
    def rel(tag, published_at, draft=False, rid=1):
        return {"id": rid, "tag": tag, "draft": draft, "prerelease": True, "assets": {}, "published_at": published_at}

    def ready(self, now=NOON, releases=()):
        w = World(self)
        w.two_dry_runs_on_record()
        w.now = now
        w.state(releases=list(releases))
        return w

    def stopped(self, w, needle, *extra):
        before = w.state().get("releases", [])
        rc, out, err = w.run("--yes-publish", *extra)
        self.assertEqual(rc, 2, out + err)
        self.assertIn(needle, err)
        self.assertEqual(w.state().get("releases", []), before, "a refusal must not create or change a release")
        self.assertEqual(w.remote_tags(), [], "a refusal must not push a tag")

    def test_outside_the_hours_is_refused(self):
        for now in (self.at(22, 1), self.at(23, 30), self.at(3), self.at(6, 59, 59)):
            with self.subTest(now=now):
                self.stopped(self.ready(now), "between 07:00 and 22:00")

    def test_the_edges_of_the_window_are_allowed(self):
        for now in (self.at(7), self.at(22), self.at(22, 0, 59)):
            with self.subTest(now=now):
                self.assertEqual(bp.window_problems(now, None), [])
        rc, out, err = self.ready(self.at(7)).run("--yes-publish")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("publish window ok", out)

    def test_less_than_1_hour_after_the_last_beta_is_refused(self):
        w = self.ready(releases=[self.rel("v2.0.0-beta.439", "2026-12-21T10:01:00Z")])          # 11:01 local, 59 min before noon
        self.stopped(w, "v2.0.0-beta.439 was published at 2026-12-21 11:01, less than 1 hour ago; the next one may go from 2026-12-21 12:01")

    def test_exactly_1_hour_after_the_last_beta_is_allowed(self):
        rc, out, err = self.ready(releases=[self.rel("v2.0.0-beta.439", "2026-12-21T10:00:00Z")]).run("--yes-publish")
        self.assertEqual(rc, 0, out + err)

    def test_the_newest_publish_time_counts_not_the_order_or_the_number(self):
        w = self.ready(releases=[self.rel("v2.0.0-beta.438", "2026-12-21T10:30:00Z", rid=1), self.rel("v2.0.0-beta.439", "2026-12-20T10:00:00Z", rid=2)])
        self.stopped(w, "v2.0.0-beta.438 was published")

    def test_drafts_1x_betas_and_stable_releases_do_not_count(self):
        recent = "2026-12-21T10:30:00Z"
        w = self.ready(releases=[self.rel("v2.0.0-beta.439", None, draft=True, rid=1), self.rel("v1.8.0-beta.3", recent, rid=2),
                                 self.rel("v1.7.10", recent, rid=3)])
        rc, out, err = w.run("--yes-publish")
        self.assertEqual(rc, 0, out + err)

    def test_an_unreadable_publish_time_is_refused(self):
        self.stopped(self.ready(releases=[self.rel("v2.0.0-beta.439", "soon")]), "no readable published_at")

    def test_an_empty_exception_is_refused(self):
        self.stopped(self.ready(self.at(23)), "--window-exception is empty", "--window-exception", "  ")

    def test_an_exception_publishes_and_is_recorded(self):
        w = self.ready(self.at(23))
        rows = []
        with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": rows.append(fact)):
            rc, out, err = w.run("--yes-publish", "--window-exception", self.REASON)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"window    : window EXCEPTION: it is 23:00", out)
        self.assertEqual(len([r for r in rows if r.startswith("window EXCEPTION") and self.REASON in r]), 1, rows)
        self.assertEqual(len([r for r in rows if r.startswith("PUBLISHED") and self.REASON in r]), 1, rows)

    def test_an_exception_that_is_not_needed_is_said_and_not_recorded(self):
        w = self.ready()
        rows = []
        with mock.patch.object(bp, "ledger_publish_line", lambda build, fact, evidence="": rows.append(fact)):
            rc, out, err = w.run("--yes-publish", "--window-exception", self.REASON)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("given but not needed", out)
        self.assertEqual([r for r in rows if "EXCEPTION" in r], [])

    def test_a_dry_run_at_night_only_reports(self):
        w = self.ready(self.at(2))
        rc, out, err = w.run("--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("a real run would be REFUSED now", out)

    def test_the_real_clock_knows_its_zone(self):
        self.assertIsNotNone(bp._now().tzinfo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
