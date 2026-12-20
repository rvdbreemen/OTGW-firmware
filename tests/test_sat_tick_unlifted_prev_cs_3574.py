#!/usr/bin/env python3
"""TASK-3574 AC2 (follow-up of TASK-3563, entry 596 and 672, ADR-359): the control tick stores the value BEFORE the pre-flame lift as the
previous CS. The real tick lines of SATcontrol.ino (from `_sat_lastControlCS = finalSetpoint;` to the end of the `_sat_carryUnfloored`
block) are cut out and compiled on the host; nothing is re-implemented. The harness around them only declares the variables the lines use.

Why this test exists: tests/test_sat_cold_floor_no_return_3563.py compiles the two floor functions and checks `_sat_carryUnfloored`, but not the
tick lines that turn it into the previous CS. Remove those lines and the floor would be carried into the flame-on tick (a previous CS of 18
sent as 28.2 before the flame and kept after it), with every other test still green.

Run: python tests/test_sat_tick_unlifted_prev_cs_3574.py     (OTGW_SAT_INO points at another SATcontrol.ino: red runs on a scratch copy)
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

INO = Path(os.environ.get("OTGW_SAT_INO", HERE.parent / "src" / "OTGW-firmware" / "SATcontrol.ino"))
START = "_sat_lastControlCS = finalSetpoint;"
END_RE = re.compile(r"_sat_lastControlCS = keep;\s*\n\s*\}")

MAIN = r"""
#include <cstdio>
#include <cstdlib>
static const float SAT_MIN_SETPOINT = 10.0f;
static float _sat_lastControlCS = 0.0f;
static float _sat_carryUnfloored = 0.0f;
int main(int argc, char** argv) {
  // argv: finalSetpoint carryUnfloored maxSetpoint
  float finalSetpoint = (float)atof(argv[1]);
  _sat_carryUnfloored = (float)atof(argv[2]);
  float maxSetpoint = (float)atof(argv[3]);
  CUT
  printf("%.1f\n", _sat_lastControlCS);
  return 0;
}
"""


def cut(text: str) -> str:
    a = text.find(START)
    if a < 0:
        raise AssertionError("tick line not found in SATcontrol.ino: " + START)
    m = END_RE.search(text, a)
    if not m:
        raise AssertionError("end of the _sat_carryUnfloored block not found after the tick line")
    return text[a:m.end()]


class Tick(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.block = cut(src)
        cpp = Path(cls.tmp.name) / "tick.cpp"
        cpp.write_text(MAIN.replace("CUT", cls.block), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "tick.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def prev(self, final, carry, maxsp=62.0):
        return float(subprocess.run([str(self.exe), str(final), str(carry), str(maxsp)], capture_output=True, text=True, check=True).stdout)

    def test_a_lifted_value_is_not_carried_the_unlifted_one_is(self):
        # radiators: previous CS 18 was sent as 28.2 before the flame; the next tick must start from 18 (entry 596)
        self.assertEqual(self.prev(28.2, 18.0), 18.0)

    def test_nothing_lifted_keeps_the_final_setpoint(self):
        self.assertEqual(self.prev(40.0, 0.0), 40.0)

    def test_the_unlifted_value_is_clamped_to_the_min_and_max_setpoint(self):
        self.assertEqual(self.prev(28.2, 5.0), 10.0)
        self.assertEqual(self.prev(62.0, 80.0, 62.0), 62.0)

    def test_the_cut_holds_the_two_statements_of_the_rule(self):
        self.assertIn("_sat_lastControlCS = finalSetpoint;", self.block)
        self.assertIn("_sat_lastControlCS = keep;", self.block)


class Mutants(unittest.TestCase):
    """The suite above must go red on a SATcontrol.ino copy without the tick lines, run as a subprocess against OTGW_SAT_INO."""

    def red(self, mutate):
        src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        a = src.find(START)
        m = END_RE.search(src, a)
        block = src[a:m.end()]
        mutated = src[:a] + mutate(block) + src[m.end():]
        self.assertNotEqual(mutated, src)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "SATcontrol.ino"
            f.write_text(mutated, encoding="utf-8")
            r = subprocess.run([sys.executable, str(Path(__file__)), "Tick"], env=dict(os.environ, OTGW_SAT_INO=str(f)), capture_output=True, text=True)
        return r.returncode, r.stderr[-300:]

    def test_removing_the_carry_block_goes_red(self):
        rc, _ = self.red(lambda b: START)
        self.assertNotEqual(rc, 0)

    def test_storing_the_lifted_value_instead_goes_red(self):
        rc, _ = self.red(lambda b: b.replace("_sat_lastControlCS = keep;", "_sat_lastControlCS = finalSetpoint;"))
        self.assertNotEqual(rc, 0)

    def test_dropping_the_clamp_goes_red(self):
        rc, _ = self.red(lambda b: b.replace("if (keep < SAT_MIN_SETPOINT) keep = SAT_MIN_SETPOINT;", ""))
        self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
