#!/usr/bin/env python3
"""TASK-3821: two host tests that build at the same time in one tree do not compile each other's source.

host_cxx_build() in test/host/test_ot_reserved_range.py wrote the MSVC command to one fixed name in the work folder. Six tests share the
folder test/host/generated, so the second test could overwrite the command of the first one before it ran (2026-12-24, RC2:
test_oled_before_detect.py compiled test_pic_banner_recovery.cpp and stopped with code 2).

Two real builds run here in two threads with one work folder. A barrier holds each build until both have written their command, so the
overlap happens every time and not by chance. Each source prints its own number, and the exe has to print the number of its own source.
Old against new: OTGW_HOST_BUILD_PY=<older test_ot_reserved_range.py>.
Run: python tests/test_hostcc_two_builds_3821.py
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
BUILD_PY = Path(os.environ.get("OTGW_HOST_BUILD_PY", TESTS.parent / "test" / "host" / "test_ot_reserved_range.py"))
sys.path.insert(0, str(TESTS))
import hostcc  # noqa: E402

SOURCE = "#include <cstdio>\nint main() { std::printf(\"%d\\n\"); return 0; }\n"


def load():
    spec = importlib.util.spec_from_file_location("host_build_under_test", BUILD_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TwoBuilds(unittest.TestCase):
    def two(self, names):
        """Builds the sources in names (paths under the temp folder) at the same time in one work folder. Returns per build: ok, the
        output of the compiler, what its exe prints, the command file and the text of that file at the moment it was written."""
        if hostcc.choose() is None:
            self.skipTest("no host C++ compiler")
        mod = load()
        both = threading.Barrier(2, timeout=60)
        commands = {}

        def run(cmd, **kw):
            if cmd[0] == "cmd.exe":
                commands[threading.current_thread().name] = Path(cmd[2])
            both.wait()                       # from here on both command files are written
            return subprocess.run(cmd, **kw)
        mod.subprocess = types.SimpleNamespace(run=run)
        results = {}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            work = Path(d) / "generated"
            work.mkdir()

            def build(number, name):
                cpp = Path(d) / name
                cpp.parent.mkdir(exist_ok=True)
                cpp.write_text(SOURCE % number, encoding="ascii")
                exe = work / ("test_%d.exe" % number)
                results[number] = [*mod.host_cxx_build([cpp], exe, workdir=work), exe]
            threads = [threading.Thread(target=build, args=(n, name), name=str(n)) for n, name in enumerate(names, 1)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            left = sorted(p.name for p in work.iterdir() if p.suffix != ".exe")
            for number, r in results.items():
                exe = r.pop()
                r.append(subprocess.run([str(exe)], capture_output=True, text=True).stdout.strip() if exe.exists() else "no exe")
        self.assertEqual(sorted(results), [1, 2], "a build stopped with an exception")
        return results, commands, left

    def check(self, names):
        results, commands, left = self.two(names)
        for number, name in enumerate(names, 1):
            ok, out, printed = results[number]
            compiled = re.findall(r"^\w+\.cpp\s*$", out, re.M)        # cl prints the name of every source that it compiles
            self.assertTrue(ok, "the build of %s failed; the compiler compiled %s\n%s" % (name, compiled, out[-1500:]))
            self.assertEqual(printed, str(number), "the exe of %s holds another source" % name)
            if commands:
                self.assertEqual([c.strip() for c in compiled], [Path(name).name])
        if commands:
            self.assertEqual(len(set(commands.values())), 2, "both builds use the same command file: %s" % commands)
            # /Fo is the folder of the object files; it is the folder of the command file
            self.assertEqual(len({c.parent for c in commands.values()}), 2, "both builds write their object files in the same folder")
        self.assertEqual(left, [], "a build leaves files behind")

    def test_two_tests_with_their_own_source(self):
        self.check(["first.cpp", "second.cpp"])

    def test_two_sources_with_the_same_name(self):
        # the object file is named after the source, so these two would share it as well
        self.check(["a/same.cpp", "b/same.cpp"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
