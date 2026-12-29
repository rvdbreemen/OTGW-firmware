#!/usr/bin/env python3
"""TASK-3874: the flow-return delta average must not wrap when a flame runs past 65535 samples.

The real SATcycles.ino satCycleSample() and the real flame-on/off path run on the shared
tests/test_sat_cycle_classifier.py harness for 70000 one-second samples with flow 50 C and return 30 C
(delta 20 C each). The stored 4-hour window average is 20 C in 1/256 C units = 5120.
Old-vs-fix: OTGW_SATCYCLES_INO=<old SATcycles.ino> python tests/test_sat_cycle_deltasamples_3874.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_cycle_classifier as base  # noqa: E402


class CycleDeltaSamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe, cls.kind = base.build(Path(cls.tmp.name))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_average_does_not_wrap_after_65535_samples(self):
        r = subprocess.run([str(self.exe), "deltawrap"], capture_output=True, text=True, check=True, timeout=120)
        self.assertEqual(r.stdout.strip(), "avg256=5120", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
