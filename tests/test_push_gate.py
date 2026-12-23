"""TASK-3592: scripts/check_push_gate.py, the mechanical push gate (gitlinks, dashes, IPv4, local paths,
unit ids, code inside docs commits). Every case runs on a throwaway git repository.

Run: python tests/test_push_gate.py
RED against a stub: OTGW_PUSHGATE_SCRIPT=<stub that always exits 0> python tests/test_push_gate.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = os.environ.get("OTGW_PUSHGATE_SCRIPT") or str(REPO_ROOT / "scripts" / "check_push_gate.py")
EMDASH = "\u2014"
ENDASH = "\u2013"
ZERO = "0" * 40


class Repo:
    def __init__(self, tmp):
        self.root = tmp
        self.git("init", "-q", "-b", "dev")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.invalid")
        hooks = Path(tmp) / ".nohooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", str(hooks))
        self.git("config", "commit.gpgsign", "false")
        self.write("README.md", "start\n")
        self.commit("chore: start")
        self.base = self.head()

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError(f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def write(self, rel, text, binary=False):
        p = Path(self.root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if binary:
            p.write_bytes(text)
        else:
            p.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", rel)

    def commit(self, subject):
        self.git("commit", "-q", "-m", subject)
        return self.head()

    def head(self):
        return self.git("rev-parse", "HEAD")

    def gitlink(self, path):
        self.git("update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},{path}")

    def gate(self, env=None, stdin=None):
        args = [sys.executable, SCRIPT, "--root", self.root]
        args += ["--range", f"{self.base}..HEAD"] if stdin is None else ["--pre-push", "--ref", "none-such"]
        e = {k: v for k, v in os.environ.items() if k != "OTGW_PREPUSH_SKIP"}
        e.update(env or {})
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              input=stdin, env=e)


class PushGate(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.r = Repo(self._tmp.name)

    def refused(self, rule, **kw):
        res = self.r.gate(**kw)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn(rule, res.stderr)

    def allowed(self, **kw):
        res = self.r.gate(**kw)
        self.assertEqual(res.returncode, 0, res.stderr)

    # gitlink
    def test_gitlink_added_is_refused(self):
        self.r.gitlink("vendor/lib")
        self.r.commit("chore: add a submodule pointer")
        self.refused("gitlink")

    def test_register_pointer_alone_is_allowed(self):
        self.r.gitlink("docs/sat/decisions")
        self.r.commit("docs(sat): bump register")
        self.allowed()

    def test_register_pointer_with_other_docs_is_allowed(self):
        self.r.gitlink("docs/sat/decisions")
        self.r.write("docs/adr/ADR-1.md", "an adr\n")
        self.r.commit("docs(sat): accept an adr and bump register")
        self.allowed()

    def test_register_pointer_plus_another_gitlink_is_refused(self):
        self.r.gitlink("docs/sat/decisions")
        self.r.gitlink("vendor/lib")
        self.r.commit("docs: two pointers")
        self.refused("gitlink")

    # TASK-3643: the OpenTherm library pointer, approved by Robert 2026-12-21
    def test_library_pointer_alone_with_the_words_is_allowed(self):
        self.r.gitlink("src/libraries/OpenTherm")
        self.r.commit("fix(ot): library pointer to 1234567")
        self.allowed()

    def test_library_pointer_with_other_files_is_allowed(self):
        self.r.gitlink("src/libraries/OpenTherm")
        self.r.write("src/OTGW-firmware/version.h", "#define _VERSION_PRERELEASE beta.2\n")
        self.r.commit("fix(ot): Library Pointer to 1234567 with its bump")
        self.allowed()

    def test_library_pointer_without_the_words_is_refused(self):
        self.r.gitlink("src/libraries/OpenTherm")
        self.r.commit("fix(ot): move the OpenTherm submodule")
        self.refused("gitlink")

    def test_the_words_without_the_library_path_are_refused(self):
        self.r.gitlink("src/libraries/SimpleTelnet")
        self.r.commit("fix(ot): library pointer to 1234567")
        self.refused("gitlink")

    def test_library_path_prefix_is_not_the_library(self):
        self.r.gitlink("src/libraries/OpenTherm2")
        self.r.commit("fix(ot): library pointer to 1234567")
        self.refused("gitlink")

    def test_library_pointer_plus_another_gitlink_is_refused(self):
        self.r.gitlink("src/libraries/OpenTherm")
        self.r.gitlink("docs/sat/decisions")
        self.r.commit("fix(ot): library pointer and register pointer")
        self.refused("gitlink")

    # added-line patterns
    def test_em_dash_is_refused(self):
        self.r.write("docs/a.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        self.refused("dash")

    def test_en_dash_is_refused(self):
        self.r.write("docs/a.md", f"1{ENDASH}2\n")
        self.r.commit("docs: a")
        self.refused("dash")

    def test_ipv4_is_refused(self):
        self.r.write("docs/a.md", "the unit is at 192.168.1.20 today\n")
        self.r.commit("docs: a")
        self.refused("ipv4")

    def test_the_setup_access_point_address_is_allowed(self):
        self.r.write("docs/a.md", "open http://192.168.4.1/ on the safeboot network\n")
        self.r.commit("docs: a")
        self.allowed()

    def test_neighbours_of_the_setup_address_are_refused(self):
        for addr in ("192.168.4.2", "192.168.4.10", "192.168.4.100", "192.168.14.1"):
            with self.subTest(addr=addr):
                self.r.write("docs/a.md", f"open http://{addr}/\n")
                self.r.commit("docs: a")
                self.refused("ipv4")
                self.r.git("reset", "-q", "--hard", self.r.base)

    def test_loopback_and_versions_are_allowed(self):
        self.r.write("docs/a.md", "bind 127.0.0.1 and 0.0.0.0, firmware 2.0.0 and 1.2.3\n")
        self.r.commit("docs: a")
        self.allowed()

    def test_loopback_does_not_hide_a_real_address_on_the_same_line(self):
        self.r.write("docs/a.md", "bind 127.0.0.1 then 192.168.1.20 later\n")
        self.r.commit("docs: a")
        self.refused("ipv4")

    def test_non_ascii_file_name_is_still_checked(self):
        self.r.write("docs/\u00fcber.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        self.refused("dash")

    def test_diff_noprefix_config_does_not_blind_the_gate(self):
        self.r.git("config", "diff.noprefix", "true")
        self.r.write("docs/a.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        self.refused("dash")

    def test_added_line_that_looks_like_a_diff_header_is_checked(self):
        self.r.write("docs/a.md", f"++ a {EMDASH} b\n")
        self.r.commit("docs: a")
        self.refused("dash")

    def test_unit_id_is_refused(self):
        self.r.write("docs/a.md", "unit otgw-0123456789ab reported\n")
        self.r.commit("docs: a")
        self.refused("unitid")

    def test_local_paths_are_refused(self):
        for i, text in enumerate(("C:/Users/someone/x", "at C:\\Users\\someone", "in rvdbr/Documents",
                                  "AppData/Local/Temp")):
            r = Repo(tempfile.mkdtemp(dir=self._tmp.name))
            r.write("docs/a.md", text + "\n")
            r.commit("docs: a")
            res = r.gate()
            self.assertEqual(res.returncode, 1, (text, res.stderr))
            self.assertIn("path", res.stderr)

    def test_github_user_name_is_not_a_local_path(self):
        self.r.write("docs/a.md", "see github.com/rvdbreemen/OTGW-firmware\n")
        self.r.commit("docs: a")
        self.allowed()

    def test_clean_commit_is_allowed(self):
        self.r.write("docs/a.md", "plain text, a hyphen-minus - and a number 1.5\n")
        self.r.commit("docs: a")
        self.allowed()

    def test_pattern_only_in_a_removed_line_is_allowed(self):
        self.r.write("docs/a.md", f"old {EMDASH} line\n")
        self.r.commit("docs: add")
        self.r.base = self.r.head()
        self.r.write("docs/a.md", "new line\n")
        self.r.commit("docs: fix")
        self.allowed()

    def test_binary_file_is_skipped(self):
        self.r.write("docs/a.bin", b"\x00\x01" + EMDASH.encode("utf-8") + b"\x00", binary=True)
        self.r.commit("docs: binary")
        self.allowed()

    def test_allow_list_paths(self):
        self.r.write(".wolf/anatomy.md", f"a {EMDASH} b\n")
        self.r.write("i18n/it.json", f'"x": "1{ENDASH}2 e 255.255.255.0"\n')
        self.r.commit("chore: generated and translated")
        self.allowed()

    # TASK-3592 follow-up: example address in tests, the "no value" dash in the web UI
    EXAMPLE = "192.168." + "1.10"
    RIG = "192.168." + "1.234"          # the same /24 holds real rig addresses

    def test_example_and_documentation_addresses_in_tests_are_allowed(self):
        self.r.write("tests/test_a.py", f'u = "http://{self.EXAMPLE}/on"\nv = "{"203.0." + "113.5"}"\n')
        self.r.write("test/host/a.cpp", f'// setServer({self.EXAMPLE}, 1883) {"192.0." + "2.1"} {"198.51." + "100.7"}\n')
        self.r.commit("test: a")
        self.allowed()

    def test_other_addresses_in_tests_are_refused(self):
        for addr in (self.RIG, "192.168." + "88.32", self.EXAMPLE + "0"):
            with self.subTest(addr=addr):
                self.r.write("tests/test_a.py", f'u = "{addr}"\n')
                self.r.commit("test: a")
                self.refused("ipv4")
                self.r.git("reset", "-q", "--hard", self.r.base)

    def test_the_example_address_outside_tests_is_refused(self):
        self.r.write("docs/a.md", f"the unit is at {self.EXAMPLE}\n")
        self.r.commit("docs: a")
        self.refused("ipv4")

    def test_a_dash_as_a_whole_ui_string_is_allowed(self):
        self.r.write("src/OTGW-firmware/data/v2.js", f"return v === null ? '{EMDASH}' : \"{ENDASH}\";\n")
        self.r.write("tests/webui/a.test.mjs", f"assert.equal(a, '{EMDASH}'); assert.equal(b, `{EMDASH}`);\n")
        self.r.commit("feat: a")
        self.allowed()

    def test_a_dash_inside_ui_text_is_refused(self):
        for rel, line in (("src/OTGW-firmware/data/v2.js", f"t = 'Heating {EMDASH} off';\n"),
                          ("src/OTGW-firmware/data/v2.js", f"t = '{EMDASH}'; // none {EMDASH} yet\n"),
                          ("src/OTGW-firmware/data/v2.js", f"t = ' {EMDASH} ';\n"),
                          ("docs/a.md", f"the sign '{EMDASH}' means none\n")):
            with self.subTest(rel=rel, line=line):
                self.r.write(rel, line)
                self.r.commit("feat: a")
                self.refused("dash")
                self.r.git("reset", "-q", "--hard", self.r.base)

    # code inside docs commits
    def test_code_in_docs_commit_is_refused(self):
        self.r.write("src/x.ino", "int a;\n")
        self.r.commit("docs(mqtt): a label")
        self.refused("codeindocs")

    def test_tests_in_backlog_commit_is_refused(self):
        self.r.write("tests/test_x.py", "x = 1\n")
        self.r.commit("backlog: a note")
        self.refused("codeindocs")

    def test_code_in_a_code_commit_is_allowed(self):
        self.r.write("src/x.ino", "int a;\n")
        self.r.commit("fix(mqtt): TASK-1 a thing")
        self.allowed()

    # pre-push wiring and override
    def _refs(self, ref="refs/heads/dev"):
        return f"{ref} {self.r.head()} {ref} {self.r.base}\n"

    def test_pre_push_refuses_a_bad_push_to_dev(self):
        self.r.write("docs/a.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        res = self.r.gate(stdin=self._refs())
        self.assertEqual(res.returncode, 1, res.stderr)

    def test_pre_push_ignores_other_branches(self):
        self.r.write("docs/a.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        res = self.r.gate(stdin=self._refs("refs/heads/lane/x"))
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_a_pass_prints_an_ok_line_with_the_count(self):
        self.r.write("docs/a.md", "plain\n")
        self.r.commit("docs: a")
        self.r.write("docs/b.md", "plain\n")
        self.r.commit("docs: b")
        res = self.r.gate()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("[push-gate] ok: 2 commits checked, 0 findings", res.stderr)
        res = self.r.gate(stdin=self._refs())
        self.assertIn("[push-gate] ok: 2 commits checked, 0 findings", res.stderr)

    def test_skip_prints_a_skipped_line_even_without_findings(self):
        self.r.write("docs/a.md", "plain\n")
        self.r.commit("docs: a")
        res = self.r.gate(stdin=self._refs(), env={"OTGW_PREPUSH_SKIP": "just testing"})
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("[push-gate] skipped: just testing", res.stderr)
        self.assertNotIn("ok:", res.stderr)

    def test_skip_env_allows_and_logs_the_reason(self):
        self.r.write("docs/a.md", f"a {EMDASH} b\n")
        self.r.commit("docs: a")
        res = self.r.gate(stdin=self._refs(), env={"OTGW_PREPUSH_SKIP": "quoting a Dutch source verbatim"})
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("quoting a Dutch source verbatim", res.stderr)

    def test_the_hook_calls_the_gate(self):
        hook = (REPO_ROOT / ".githooks" / "pre-push").read_text(encoding="utf-8")
        self.assertIn("scripts/check_push_gate.py", hook)


if __name__ == "__main__":
    unittest.main(verbosity=2)
