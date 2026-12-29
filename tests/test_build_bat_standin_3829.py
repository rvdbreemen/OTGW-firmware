#!/usr/bin/env python3
"""TASK-3829 AC2: run the real build.bat with a stand-in Python that exits -1, -1073741819, 1 and 0.

The test copies build.bat to a temp tree with a tiny compiled stand-in at .build-venv\\Scripts\\python.exe.
The stand-in succeeds on the version probe and build.py, fails with the case exit code for pip --version,
and fails ensurepip with 1. build.bat must stop on every non-zero pip code and only return 0 for 0.
No real pio build or Python install runs.

Old-vs-fix: OTGW_BUILD_BAT=<old build.bat> python tests/test_build_bat_standin_3829.py
Run: python tests/test_build_bat_standin_3829.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

BAT = Path(os.environ.get("OTGW_BUILD_BAT") or REPO / "build.bat")

FAKE = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
int main(int argc, char** argv) {
  const char* logPath = getenv("FAKE_LOG");
  if (logPath) {
    FILE* f = fopen(logPath, "a");
    if (f) {
      for (int i = 1; i < argc; i++) fprintf(f, "%s ", argv[i]);
      fprintf(f, "\n");
      fclose(f);
    }
  }
  if (argc > 1 && strcmp(argv[1], "-c") == 0) return 0;
  if (argc > 1 && strstr(argv[1], "build.py")) return 0;
  if (argc > 3 && strcmp(argv[1], "-m") == 0 && strcmp(argv[2], "pip") == 0 &&
      strcmp(argv[3], "--version") == 0) {
    const char* e = getenv("FAKE_PIP_EXIT");
    return e ? atoi(e) : 0;
  }
  if (argc > 2 && strcmp(argv[1], "-m") == 0 && strcmp(argv[2], "ensurepip") == 0) return 1;
  if (argc > 1 && strcmp(argv[1], "-m") == 0 && argc > 2 && strcmp(argv[2], "pip") == 0) return 0;
  return 0;
}
"""


@unittest.skipUnless(os.name == "nt", "runs the real Windows build.bat")
class BuildBatStandin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.cpp = cls.root / "fake_python.cpp"
        cls.cpp.write_text(FAKE, encoding="utf-8")
        cls.exe = compile_cpp(cls.cpp, cls.root / "fake_python.exe")
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_bat(self, pip_exit):
        d = Path(tempfile.mkdtemp(dir=self.root))
        shutil.copyfile(BAT, d / "build.bat")
        scripts = d / ".build-venv" / "Scripts"
        scripts.mkdir(parents=True)
        shutil.copyfile(self.exe, scripts / "python.exe")
        log = d / "fake.log"
        env = os.environ.copy()
        env["FAKE_PIP_EXIT"] = str(pip_exit)
        env["FAKE_LOG"] = str(log)
        r = subprocess.run(["cmd.exe", "/c", str(d / "build.bat")], cwd=d, env=env,
                           capture_output=True, text=True, timeout=60)
        return r.returncode, log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""

    def test_only_zero_pip_exit_is_success(self):
        for code in (-1, -1073741819, 1):
            with self.subTest(pip_exit=code):
                rc, log = self.run_bat(code)
                self.assertNotEqual(rc, 0, f"build.bat accepted pip exit {code}: {log}")
        rc, log = self.run_bat(0)
        self.assertEqual(rc, 0, f"build.bat rejected pip exit 0: {log}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
