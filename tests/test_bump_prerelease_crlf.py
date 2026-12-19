"""TASK-3596: bin/bump-prerelease.sh must work on LF and CRLF version.h.

Builds a minimal temp git repo (script + autoinc-semver.py + version.h) and
runs the real script. Two cases, LF and CRLF. Note: the bash on some Windows setups (Cygwin, MSYS)
strips the CR inside $(...), so the unfixed script only fails where bash keeps
it (Linux, WSL); run this test under such a bash to see the red.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASH = shutil.which("bash")

VERSION_H = (
    "#define _VERSION_MAJOR 2\n"
    "#define _VERSION_MINOR 0\n"
    "#define _VERSION_PATCH 0\n"
    "#define _VERSION_BUILD 0\n"
    "#define _VERSION_PRERELEASE beta.41\n"
)

def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def sh_path(p):
    return p.replace("\\", "/")


@unittest.skipUnless(BASH, "bash not available")
class BumpPrereleaseLineEndings(unittest.TestCase):
    def _run(self, eol):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q")
            for d in ("bin", "scripts", os.path.join("src", "OTGW-firmware")):
                os.makedirs(os.path.join(tmp, d))
            shutil.copy(os.path.join(ROOT, "bin", "bump-prerelease.sh"), os.path.join(tmp, "bin"))
            shutil.copy(os.path.join(ROOT, "scripts", "autoinc-semver.py"), os.path.join(tmp, "scripts"))
            vh = os.path.join(tmp, "src", "OTGW-firmware", "version.h")
            with open(vh, "wb") as f:
                f.write(VERSION_H.replace("\n", eol).encode())

            shim = os.path.join(tmp, "shim")
            os.makedirs(shim)
            py = sh_path(sys.executable)
            wanted = {"python3": 'exec "%s" "$@"\n' % py}
            for name, body in wanted.items():
                if name == "python3" and shutil.which("python3"):
                    continue
                with open(os.path.join(shim, name), "w", newline="\n") as f:
                    f.write("#!/bin/sh\n" + body)
            env = dict(os.environ)
            env["PATH"] = shim + os.pathsep + env["PATH"]

            r = subprocess.run([BASH, "bin/bump-prerelease.sh"], cwd=tmp, env=env,
                               capture_output=True, text=True)
            with open(vh, "rb") as f:
                content = f.read().decode()
            return r, content

    def _check(self, eol):
        r, content = self._run(eol)
        self.assertEqual(r.returncode, 0, "stdout=%r stderr=%r" % (r.stdout, r.stderr))
        self.assertIn("_VERSION_PRERELEASE beta.42", content)
        m = re.search(r"beta\.41\D+beta\.42 \(staged (\d+) files\)", r.stdout)
        self.assertIsNotNone(m, r.stdout)
        self.assertGreaterEqual(int(m.group(1)), 1)

    def test_lf(self):
        self._check("\n")

    def test_crlf(self):
        self._check("\r\n")


if __name__ == "__main__":
    unittest.main()
