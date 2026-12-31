#!/usr/bin/env python3
"""bin/rebump-range.sh <base>: after a restack, give every commit of <base>..HEAD with real firmware content its own
_VERSION_PRERELEASE bump again, through the normal pre-commit hook (TASK-3352).

Runs the REAL bin/rebump-range.sh, bin/bump-prerelease.sh, scripts/autoinc-semver.py and .githooks/pre-commit in a
throwaway repo. The repo replays a 4-commit lane (src change, second src change, docs only, src/libraries change) that
was restacked onto a moved dev in two shapes: bumps dropped (git rebase -X ours, the upstream side wins every banner
hunk) and stale bumps kept (git rebase -X theirs). The templates are built once and copied per test.
REBUMP_SCRIPT=<path> runs another copy of the script (used for the mutant run).
Run: python tests/test_rebump_range.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = Path(os.environ.get("REBUMP_SCRIPT") or ROOT / "bin" / "rebump-range.sh")
VERSION_H = "src/OTGW-firmware/version.h"
HASH = "src/OTGW-firmware/data/version.hash"
# The fixture copies the real version.h, so the banners it expects carry the real MAJOR.MINOR.PATCH, not a fixed one.
SEMVER = ".".join(re.search(rf"^#define _VERSION_{k} (\d+)", (ROOT / VERSION_H).read_text(encoding="utf-8"), re.M)[1]
                  for k in ("MAJOR", "MINOR", "PATCH"))
A, B, C = "src/OTGW-firmware/a.ino", "src/OTGW-firmware/b.h", "src/OTGW-firmware/c.cpp"
LIB = "src/libraries/Lib/Lib.h"
DOCS = "docs/notes.md"
BANNER = re.compile(r"^\s*(\*\*|//)\s*Version\s*:\s*v\d+\.\d+\.\d+")
PRE = re.compile(r"^#define _VERSION_PRERELEASE beta\.(\d+)", re.M)
BASE_N = 100


def find_bash():
    sh = shutil.which("sh")
    cands = [Path(sh).with_name(n) for n in ("bash.exe", "bash")] if sh else []
    cands.append(Path(shutil.which("bash") or "bash-not-found"))
    return next((str(c) for c in cands if c.exists()), None)


BASH = find_bash()
HAVE_TOOLS = bool(BASH and shutil.which("git") and shutil.which("python3"))


class Repo:
    def __init__(self, d):
        self.d = str(d)

    def git(self, *args, ok=True, env=None):
        r = subprocess.run(["git", *args], cwd=self.d, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        if ok and r.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip() if ok else r

    def write(self, path, text):
        p = Path(self.d, path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))

    def read(self, path):
        return Path(self.d, path).read_text(encoding="utf-8")

    def edit_line(self, path, n, text):
        lines = self.read(path).split("\n")
        lines[n - 1] = text
        self.write(path, "\n".join(lines))

    def bash(self, script, *args):
        r = subprocess.run([BASH, script, *args], cwd=self.d, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"{script}: {r.stdout}{r.stderr}")

    def src_commit(self, msg, path, n, text):
        """A firmware commit the way the lanes make it: edit, bin/bump-prerelease.sh, commit through the real hook."""
        self.edit_line(path, n, text)
        self.bash("bin/bump-prerelease.sh")
        self.git("add", path)
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def pure_bump_commit(self, msg):
        self.bash("bin/bump-prerelease.sh")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def docs_commit(self, msg, text):
        self.write(DOCS, text)
        self.git("add", DOCS)
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def prerelease_at(self, rev):
        m = PRE.search(self.git("show", f"{rev}:{VERSION_H}"))
        return int(m.group(1))

    def log(self, rng):
        return self.git("log", "--reverse", "--format=%H", rng).split()


def body(name, first=10, last=40):
    return "".join(f"int {name}_{i} = {i};\n" for i in range(first, last + 1))


def banner_file(name, n):
    return ("/* \n***************************************************************************  \n"
            f"**  Program  : {name}\n**  Version  : v{SEMVER}-beta.{n}\n**\n**  Copyright (c) test\n"
            "***************************************************************************      \n*/\n\n" + body(name.replace(".", "_")))


def init_repo(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    r = Repo(path)
    r.git("init", "-q", "-b", "dev")
    for k, v in (("user.email", "t@example.invalid"), ("user.name", "t"), ("commit.gpgsign", "false"),
                 ("core.autocrlf", "false"), ("core.hooksPath", ".githooks")):
        r.git("config", k, v)
    for rel in ("bin/bump-prerelease.sh", "scripts/autoinc-semver.py", ".githooks/pre-commit"):
        Path(path, rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, Path(path, rel))
    real_version_h = (ROOT / VERSION_H).read_text(encoding="utf-8")
    # A production version.h has the prerelease line commented out: the fixture always starts from a beta.
    beta_h = re.sub(r"^(//)?#define _VERSION_PRERELEASE .*$", f"#define _VERSION_PRERELEASE beta.{BASE_N}", real_version_h, flags=re.M)
    r.write(VERSION_H, re.sub(r"beta\.\d+", f"beta.{BASE_N}", beta_h))
    r.write(HASH, "0000000\n")
    for name, f in (("a.ino", A), ("b.h", B), ("c.cpp", C)):
        r.write(f, banner_file(name, BASE_N))
    r.write(LIB, "// library\n" + body("lib", 2, 20))
    r.write(DOCS, "notes\n")
    r.git("add", "-A")
    r.git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "base")
    return r


def build_template(path, shape, near_banner=False):
    """dev moves two commits ahead of the lane base; the lane has four commits, restacked onto dev in the given shape."""
    r = init_repo(path)
    r.git("branch", "lane")
    r.src_commit("TASK-9000 dev one: c.cpp", C, 12, "int dev_one = 1;")
    r.src_commit("TASK-9000 dev two: a.ino", A, 22, "int dev_two = 2;")
    r.git("switch", "-q", "lane")
    r.src_commit("TASK-9001 lane one: a.ino", A, 12, "int lane_one = 1;")
    r.src_commit("TASK-9001 lane two: b.h", B, 5 if near_banner else 12, "**  Lane two note" if near_banner else "int lane_two = 2;")
    r.docs_commit("TASK-9001 lane three: docs", "notes lane\n")
    r.src_commit("TASK-9001 lane four: lib", LIB, 5, "int lane_four = 4;")
    r.git("rebase", "-X", "ours" if shape == "dropped" else "theirs", "dev")
    return r


def build_pure_bump_template(path):
    """A lane that sits directly on dev: one firmware commit, then a commit that only holds version churn."""
    r = init_repo(path)
    r.src_commit("TASK-9000 dev one: c.cpp", C, 12, "int dev_one = 1;")
    r.git("switch", "-q", "-c", "lane")
    r.src_commit("TASK-9001 lane one: a.ino", A, 12, "int lane_one = 1;")
    r.pure_bump_commit("TASK-9001 lane two: version only")
    return r


class Templates:
    root = None
    dropped = stale = near = pure = None


def setUpModule():
    if not HAVE_TOOLS:
        return
    Templates.root = Path(tempfile.mkdtemp(prefix="rebump_tpl_"))
    Templates.dropped = Templates.root / "dropped"
    Templates.stale = Templates.root / "stale"
    Templates.near = Templates.root / "near"
    Templates.pure = Templates.root / "pure"
    build_template(Templates.dropped, "dropped")
    build_template(Templates.stale, "stale")
    build_template(Templates.near, "stale", near_banner=True)
    build_pure_bump_template(Templates.pure)


def tearDownModule():
    if Templates.root:
        shutil.rmtree(Templates.root, ignore_errors=True)


def norm_patch(r, commit):
    """Changed lines of a commit without version.h, version.hash and banner lines, as sorted (file, line) pairs."""
    out = r.git("diff-tree", "-p", "-U0", "--no-color", "--no-renames", "-r", "--no-commit-id", commit)
    res, f = [], None
    for ln in out.splitlines():
        if ln.startswith("diff --git"):
            f = None
        elif ln.startswith("--- a/") or ln.startswith("+++ b/"):
            f = ln[6:]
        elif ln.startswith(("---", "+++")):
            continue
        elif ln and ln[0] in "+-":
            if f in (VERSION_H, HASH) or BANNER.match(ln[1:]):
                continue
            res.append((f, ln))
    return sorted(res)


@unittest.skipUnless(HAVE_TOOLS, "needs bash, git and python3")
class RebumpRange(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._tmp.cleanup)

    def work(self, template):
        d = Path(self._tmp.name) / "repo"
        shutil.copytree(template, d)
        r = Repo(d)
        Path(d, "bin").mkdir(exist_ok=True)
        shutil.copy(SCRIPT, Path(d, "bin", "rebump-range.sh")) if SCRIPT.exists() else None
        return r

    def run_script(self, r, base="dev", env_extra=None, unset=()):
        env = dict(os.environ)
        env.pop("OTGW_BUMP_HOOK_DISABLE", None)
        env.update(env_extra or {})
        res = subprocess.run([BASH, "bin/rebump-range.sh", base], cwd=r.d, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", env=env, timeout=900)
        return res, res.stdout + res.stderr

    def assert_untouched(self, r, tip, branch="lane"):
        self.assertEqual(r.git("rev-parse", branch), tip, "the branch moved")
        self.assertEqual(r.git("symbolic-ref", "--short", "HEAD"), branch, "not back on the branch")
        self.assertEqual(r.git("status", "--porcelain", "--untracked-files=no"), "", "the tree is not clean")

    # ---- the two restack shapes -------------------------------------------------------------------------------

    def check_replay(self, template, expect_start_state):
        r = self.work(template)
        old = r.log("dev..lane")
        old_tip = old[-1]
        self.assertEqual(len(old), 4)
        base_n = r.prerelease_at("dev")
        expect_start_state(r, old, base_n)
        res, text = self.run_script(r)
        self.assertEqual(res.returncode, 0, text)
        new = r.log("dev..lane")
        self.assertEqual(len(new), 4, text)
        self.assertEqual(r.git("ls-files", "-u"), "", "unmerged paths")
        self.assertEqual(r.git("status", "--porcelain", "--untracked-files=no"), "", "tree not clean")
        self.assertEqual(r.git("symbolic-ref", "--short", "HEAD"), "lane")
        # messages and authors stay
        self.assertEqual(r.git("log", "--reverse", "--format=%an|%s", "dev..lane"),
                         subprocess.run(["git", "log", "--reverse", "--format=%an|%s", old_tip, "^dev"], cwd=r.d,
                                        capture_output=True, text=True, encoding="utf-8").stdout.strip())
        # numbers: base + 1, + 2, same (docs only), + 3
        got = [r.prerelease_at(c) for c in new]
        self.assertEqual(got, [base_n + 1, base_n + 2, base_n + 2, base_n + 3], got)
        # banners in every firmware file equal the tip number
        tip_n = got[-1]
        for f in (A, B, C):
            self.assertIn(f"Version  : v{SEMVER}-beta.{tip_n}", r.read(f), f)
        # real content: every replayed commit has the same changed lines as its original
        for o, n in zip(old, new):
            self.assertEqual(norm_patch(r, o), norm_patch(r, n), f"{o[:9]} -> {n[:9]}")
        # every commit: the banner of each firmware file equals that commit's own version.h, numbers never go down
        prev = base_n
        for c in new:
            n = r.prerelease_at(c)
            self.assertGreaterEqual(n, prev, c)
            for f in (A, B, C):
                self.assertIn(f"Version  : v{SEMVER}-beta.{n}\n", r.git("show", f"{c}:{f}") + "\n", f"{f} at {c[:9]}")
            prev = n
        # the old tip stays reachable through the backup ref
        refs = r.git("for-each-ref", "--format=%(refname) %(objectname)", "refs/rebump/backup")
        self.assertIn(old_tip, refs)
        return r, text

    def test_a_restack_that_dropped_every_bump_gets_its_three_bumps_back_in_order(self):
        def start(r, old, base_n):
            bumped = [r.prerelease_at(c) != r.prerelease_at(c + "~1") for c in old]
            self.assertEqual(bumped, [False, False, False, False], "the restack was meant to drop the bumps")
        self.check_replay(Templates.dropped, start)

    def test_a_restack_that_kept_stale_bumps_is_renumbered_strictly_increasing_from_the_base(self):
        def start(r, old, base_n):
            self.assertLessEqual(r.prerelease_at(old[0]), base_n, "the restack was meant to keep a stale number")
        self.check_replay(Templates.stale, start)

    # ---- fail closed ------------------------------------------------------------------------------------------

    def test_a_change_next_to_the_banner_that_the_base_side_would_swallow_aborts_and_leaves_the_branch(self):
        r = self.work(Templates.near)
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("differs from the original", text)
        self.assert_untouched(r, tip)

    def test_a_range_that_is_already_on_a_remote_is_refused(self):
        r = self.work(Templates.dropped)
        remote = Path(self._tmp.name) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        r.git("remote", "add", "origin", str(remote))
        r.git("push", "-q", "origin", "lane")
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("already on a remote", text)
        self.assert_untouched(r, tip)

    def test_a_dirty_tracked_tree_is_refused(self):
        r = self.work(Templates.dropped)
        tip = r.git("rev-parse", "lane")
        r.write(DOCS, "dirty\n")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("not clean", text)
        self.assertEqual(r.git("rev-parse", "lane"), tip)

    def test_a_merge_commit_in_the_range_is_refused(self):
        r = self.work(Templates.dropped)
        r.git("switch", "-q", "-c", "side", "dev")
        r.write("docs/side.md", "side\n")
        r.git("add", "docs/side.md")
        r.git("commit", "-q", "-m", "TASK-9002 side")
        r.git("switch", "-q", "lane")
        r.git("merge", "-q", "--no-ff", "-m", "TASK-9002 merge side", "side")
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("merge", text)
        self.assert_untouched(r, tip)

    def test_a_base_that_is_not_an_ancestor_is_refused(self):
        r = self.work(Templates.dropped)
        r.git("branch", "elsewhere", "dev~1")
        r.git("switch", "-q", "elsewhere")
        r.docs_commit("TASK-9002 elsewhere", "elsewhere\n")
        r.git("switch", "-q", "lane")
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r, base="elsewhere")
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("ancestor", text)
        self.assert_untouched(r, tip)

    def test_the_bump_hook_switch_in_the_environment_is_refused(self):
        r = self.work(Templates.dropped)
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r, env_extra={"OTGW_BUMP_HOOK_DISABLE": "1"})
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("OTGW_BUMP_HOOK_DISABLE", text)
        self.assert_untouched(r, tip)

    def test_hooks_that_are_not_the_project_hooks_are_refused(self):
        r = self.work(Templates.dropped)
        tip = r.git("rev-parse", "lane")
        r.git("config", "core.hooksPath", "/dev/null")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("core.hooksPath", text)
        self.assert_untouched(r, tip)

    def test_a_commit_that_changes_version_h_beyond_its_version_defines_is_refused(self):
        r = self.work(Templates.dropped)
        r.write(VERSION_H, r.read(VERSION_H) + "#define _EXTRA_FLAG 1\n")
        r.git("add", VERSION_H)
        r.git("commit", "-q", "-m", "TASK-9002 version.h flag")
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("version.h", text)
        self.assert_untouched(r, tip)

    # ---- the hook is really in the loop -----------------------------------------------------------------------

    def test_the_script_never_bypasses_the_bump_hook(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("--no-verify", text)
        self.assertIsNone(re.search(r"^\s*(export\s+)?OTGW_BUMP_HOOK_DISABLE=", text, re.M), "the script sets the bump bypass")
        self.assertIsNone(re.search(r"-c\s+core\.hooksPath=", text), "the script changes the hook path")

    def test_without_its_bump_step_the_pre_commit_hook_stops_the_replay_and_the_branch_stays(self):
        r = self.work(Templates.dropped)
        text = r.read("bin/rebump-range.sh")
        mutant, n = re.subn(r'^\s*bash "\$ROOT/bin/bump-prerelease\.sh".*$', "    true", text, flags=re.M)
        self.assertEqual(n, 1, "the bump step line was not found exactly once, the mutant is not valid")
        r.write("bin/rebump-range.sh", mutant)
        tip = r.git("rev-parse", "lane")
        res, text = self.run_script(r)
        self.assertNotEqual(res.returncode, 0, text)
        self.assertIn("[bump]", text, "the hook did not stop the commit")
        self.assert_untouched(r, tip)

    # ---- version churn only -----------------------------------------------------------------------------------

    def test_a_commit_that_only_holds_version_churn_is_dropped_and_reported(self):
        r = self.work(Templates.pure)
        old = r.log("dev..lane")
        self.assertEqual(len(old), 2)
        res, text = self.run_script(r)
        self.assertEqual(res.returncode, 0, text)
        new = r.log("dev..lane")
        self.assertEqual(len(new), 1, text)
        self.assertIn("dropped", text)
        self.assertIn(old[-1][:9], text, "the dropped commit is not named")
        base_n = r.prerelease_at("dev")
        self.assertEqual([r.prerelease_at(c) for c in new], [base_n + 1])


if __name__ == "__main__":
    unittest.main()
