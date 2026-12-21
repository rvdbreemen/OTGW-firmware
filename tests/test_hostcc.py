"""test_hostcc.py: tests/hostcc.py picks the host C++ compiler in one place (TASK-3645).

Unit part: pick() with a fake PATH lookup and a fake vswhere, so it runs the same on every machine.
Real part: one compile of a tiny program with whatever compiler this machine has (skipped when it has none).
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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


class RealCompile(unittest.TestCase):
    def test_compiles_and_runs_a_tiny_program(self):
        with tempfile.TemporaryDirectory() as d:
            cpp = Path(d) / "t.cpp"
            cpp.write_text('#include <cstdio>\nint main(){ std::printf("42\\n"); return 0; }\n', encoding="utf-8")
            exe = hostcc.compile_cpp(cpp, Path(d) / ("t.exe" if os.name == "nt" else "t"))
            if exe is None:
                self.skipTest("no host C++ compiler")
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True).stdout.strip(), "42")


if __name__ == "__main__":
    unittest.main()
