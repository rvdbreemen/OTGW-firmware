"""test_hostcc.py: tests/hostcc.py picks the host C++ compiler in one place (TASK-3645).

Unit part: pick() with a fake PATH lookup and a fake vswhere, so it runs the same on every machine.
Real part: one compile of a tiny program with whatever compiler this machine has (skipped when it has none).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402


def fake_which(present):
    return lambda name: ("/fake/bin/" + name) if name in present else None


class Pick(unittest.TestCase):
    def setUp(self):
        self._old = os.environ.pop(hostcc.ENV, None)

    def tearDown(self):
        os.environ.pop(hostcc.ENV, None)
        if self._old is not None:
            os.environ[hostcc.ENV] = self._old

    def test_order_without_pin_is_gpp_then_clang_then_msvc(self):
        self.assertEqual(hostcc.pick(fake_which({"g++", "clang++"}), lambda: "vc.bat")[0], "g++")
        self.assertEqual(hostcc.pick(fake_which({"clang++"}), lambda: "vc.bat")[0], "clang++")
        self.assertEqual(hostcc.pick(fake_which(set()), lambda: "vc.bat"), ("cl", "vc.bat"))
        self.assertIsNone(hostcc.pick(fake_which(set()), lambda: None))

    def test_pin_wins_over_the_path_order(self):
        os.environ[hostcc.ENV] = "cl"
        self.assertEqual(hostcc.pick(fake_which({"g++"}), lambda: "vc.bat"), ("cl", "vc.bat"))
        os.environ[hostcc.ENV] = "clang++"
        self.assertEqual(hostcc.pick(fake_which({"g++", "clang++"}), lambda: None)[0], "clang++")

    def test_a_pinned_compiler_that_is_missing_raises_and_does_not_fall_back(self):
        os.environ[hostcc.ENV] = "g++"
        with self.assertRaises(RuntimeError) as c:
            hostcc.pick(fake_which({"clang++"}), lambda: "vc.bat")
        self.assertIn("not on PATH", str(c.exception))
        os.environ[hostcc.ENV] = "cl"
        with self.assertRaises(RuntimeError):
            hostcc.pick(fake_which({"g++"}), lambda: None)

    def test_an_unknown_pin_raises(self):
        os.environ[hostcc.ENV] = "tcc"
        with self.assertRaises(RuntimeError):
            hostcc.pick(fake_which({"g++"}), lambda: "vc.bat")

    def test_the_four_shared_copies_delegate_to_hostcc(self):
        tests = Path(__file__).resolve().parent
        for name in ("test_sat_pwm_override", "test_sat_published_curve", "test_sat_curve_selftune", "test_ot_log_order"):
            text = (tests / (name + ".py")).read_text(encoding="utf-8")
            self.assertIn("return hostcc.compile_cpp(cpp, exe", text, name)
            self.assertNotIn("shutil.which(cc)", text, name)


    def test_no_other_test_file_picks_its_own_compiler(self):
        # TASK-3646: a quoted compiler name or a vcvars64.bat path in a test means a second pick that OTGW_HOST_CXX does not reach
        root = Path(__file__).resolve().parent.parent
        own = re.compile(r"""["'](?:g\+\+|clang\+\+|c\+\+)["']|vcvars64\.bat|import _vcvars""")
        found = [p.relative_to(root).as_posix() for d in ("tests", "test/host") for p in sorted((root / d).rglob("*.py"))
                 if p.name not in ("hostcc.py", "test_hostcc.py") and own.search(p.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(found, [])


class Command(unittest.TestCase):
    """The command line compile_cpp() builds, without a compiler."""
    def command(self, choice, **kw):
        ran = []
        ok = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(hostcc, "choose", lambda: choice), \
                mock.patch.object(hostcc.subprocess, "run", lambda cmd, **k: ran.append((cmd, k)) or ok):
            exe = hostcc.compile_cpp("w/t.cpp", "w/t", std="c++20", includes=("inc",), defines=("A=1",), sources=("w/b.cpp",), **kw)
        return ran[0][0], ran[0][1], exe

    def test_gpp_gets_std_flags_defines_includes_and_all_sources(self):
        cmd, _, exe = self.command(("g++", "/bin/g++"), gcc_flags=("-O1",), cl_flags=("/O1",))
        self.assertEqual(cmd, ["g++", "-std=c++20", "-O1", "-DA=1", "-Iinc", "-o", str(Path("w/t")), str(Path("w/t.cpp")), "w/b.cpp"])
        self.assertEqual(exe, Path("w/t"))

    def test_msvc_gets_its_own_flags_the_work_folder_and_an_exe_suffix(self):
        cmd, kw, exe = self.command(("cl", "vc.bat"), gcc_flags=("-O1",), cl_flags=("/O1",), workdir="obj")
        self.assertIn('/std:c++20 /EHsc /O1 /DA=1 /I"inc" ', cmd)
        self.assertNotIn("-O1", cmd)
        self.assertTrue(cmd.endswith('"%s" "w/b.cpp"' % Path("w/t.cpp")), cmd)
        self.assertIn('/Fo:"obj', cmd)
        self.assertEqual((kw["cwd"], exe), (Path("obj"), Path("w/t.exe")))


class HostCxxBuild(unittest.TestCase):
    """host_cxx_build() in test/host/test_ot_reserved_range.py uses the same pick (TASK-3646)."""
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "test" / "host"))
        import test_ot_reserved_range
        self.mod = test_ot_reserved_range
        sys.path.pop(0)

    def build(self, which, vcvars, pin=None):
        """Run host_cxx_build() with a fake PATH; returns its result and the command (the .bat text with MSVC)."""
        ran = []
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ), \
                mock.patch.object(hostcc, "vcvars", lambda: vcvars), \
                mock.patch.object(hostcc, "_announce", lambda choice: None), \
                mock.patch.object(hostcc, "pick", lambda real=hostcc.pick: real(fake_which(which))):
            os.environ.pop(hostcc.ENV, None)
            if pin:
                os.environ[hostcc.ENV] = pin
            exe = Path(d) / "t.exe"

            def fake_run(cmd, **k):
                ran.append(Path(cmd[2]).read_text() if cmd[0] == "cmd.exe" else " ".join(cmd))
                exe.write_text("")
                return subprocess.CompletedProcess(cmd, 0, "out", "err")
            with mock.patch.object(self.mod.subprocess, "run", fake_run):
                return self.mod.host_cxx_build(["a.cpp"], exe, defines=["X=1"], workdir=d), ran[0]

    def test_default_without_gpp_is_msvc_with_the_same_result_shape(self):
        result, cmd = self.build(set(), "vc.bat")
        self.assertEqual(result, (True, "outerr"))
        self.assertIn('call "vc.bat"', cmd)
        self.assertIn("cl /nologo /EHsc /W3 /std:c++17 /utf-8 /D_CRT_SECURE_NO_WARNINGS /DX=1 ", cmd)

    def test_the_pin_is_respected(self):
        self.assertIn("cl /nologo", self.build({"g++"}, "vc.bat", pin="cl")[1])
        self.assertTrue(self.build({"g++", "clang++"}, "vc.bat", pin="clang++")[1].startswith("clang++ -std=c++17 "))

    def test_a_pinned_compiler_that_is_missing_gives_an_error_and_no_fallback(self):
        with self.assertRaisesRegex(RuntimeError, "OTGW_HOST_CXX=g[+][+] but g[+][+] is not on PATH"):
            self.build(set(), "vc.bat", pin="g++")

    def test_no_compiler_at_all_stops_with_a_message(self):
        with self.assertRaisesRegex(SystemExit, "no C[+][+] compiler"):
            self.build(set(), None)


class RealCompile(unittest.TestCase):
    def test_compiles_and_runs_a_tiny_program(self):
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "t.cpp"
            cpp.write_text('#include <cstdio>\nint main(){ std::printf("42\\n"); return 0; }\n', encoding="utf-8")
            exe = hostcc.compile_cpp(cpp, Path(d) / ("t.exe" if os.name == "nt" else "t"))
            if exe is None:
                self.skipTest("no host C++ compiler")
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True).stdout.strip(), "42")

    def test_address_sanitizer_program_runs_and_reports(self):
        """Exit 0 without an error, a report with one. With MSVC the exe needs a DLL that is not on the normal PATH."""
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "t.cpp"
            cpp.write_text("#include <cstdlib>\nint main(int argc, char**){ volatile char* p = (volatile char*)std::malloc(4); "
                           "p[argc > 1 ? 4 : 3] = 1; std::free((void*)p); return 0; }\n", encoding="utf-8")
            exe = hostcc.compile_cpp(cpp, Path(d) / "t", gcc_flags=("-fsanitize=address",), cl_flags=("/fsanitize=address",))
            if exe is None:
                self.skipTest("no host C++ compiler")
            ok = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr[-1000:])
            bad = subprocess.run([str(exe), "overflow"], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("heap-buffer-overflow", bad.stderr)


if __name__ == "__main__":
    unittest.main()
