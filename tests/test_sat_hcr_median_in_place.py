#!/usr/bin/env python3
"""Host test for SATcycles.ino _hcrIntraMedian(): the daily median, sorted in the sample ring itself.

The real globals and the real function are cut out of SATcycles.ino and compiled; nothing is re-implemented.
The harness fills the ring the way satHCRAddSample() does (from an empty ring, head wraps at the end), and the
reference is sorted(last 1440 samples)[n // 2] in Python. A mutant that sorts one element too few must go red.

OTGW_SATCYCLES_INO points at another copy of the source for an old-vs-new run: the median test passes on both,
the no-scratch-array test is red on the old code.

Run: python tests/test_sat_hcr_median_in_place.py
"""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import _vcvars  # noqa: E402
from test_sat_tail_percentile import compile_cpp  # noqa: E402  (shared compiler discovery)

REPO = Path(__file__).resolve().parent.parent
CYCLES_INO = Path(os.environ.get("OTGW_SATCYCLES_INO", REPO / "src" / "OTGW-firmware" / "SATcycles.ino"))
SIZE = 1440

BOARDS_H = REPO / "src" / "libraries" / "Platform" / "src" / "boards.h"


def head():
    """The ring size and index type as the ESP32-S3 build has them; boards.h must hold one value for each."""
    text = BOARDS_H.read_text(encoding="utf-8")
    size = set(re.findall(r"^\s*#define HCR_INTRADAY_SIZE\s+(\d+)", text, re.M))
    idx = set(re.findall(r"^\s*typedef\s+(\w+)\s+SAT_RING_IDX_T;", text, re.M))
    if size != {str(SIZE)} or len(idx) != 1:
        raise AssertionError("boards.h: HCR_INTRADAY_SIZE %s, SAT_RING_IDX_T %s" % (size, idx))
    return "#include <cstdint>\n#include <cstdio>\n#define HCR_INTRADAY_SIZE %d\ntypedef %s SAT_RING_IDX_T;\n" % (SIZE, idx.pop())

MAIN = r"""
int main() {   // stdin: per case "count v0 v1 ..."
  int count;
  while (scanf("%d", &count) == 1) {
    _hcr_sHead = 0; _hcr_sCount = 0;
    for (int i = 0; i < count; i++) {
      float v; if (scanf("%f", &v) != 1) return 1;
      _hcr_samples[_hcr_sHead] = v;
      _hcr_sHead = (_hcr_sHead + 1) % HCR_INTRADAY_SIZE;
      if (_hcr_sCount < HCR_INTRADAY_SIZE) _hcr_sCount++;
    }
    printf("%.2f\n", _hcrIntraMedian());
  }
  return 0;
}
"""


def extract(src):
    names = r"^static (?:float|uint16_t|SAT_RING_IDX_T)\s+(?:_hcr_samples|_hcr_sHead|_hcr_sCount)\b[^;\n]*;"
    globs = re.findall(names, src, re.M)
    fn = re.search(r"^static float _hcrIntraMedian\(\)\s*\{.*?^\}\s*$", src, re.S | re.M)
    if len(globs) != 3 or not fn:
        raise AssertionError("ring globals or _hcrIntraMedian() not found in SATcycles.ino")
    return "\n".join(globs) + "\n", fn.group(0) + "\n"


def cases():
    rng = random.Random(42)
    out = [[], [1.25], [2.0, 1.0], [3.0, 1.0, 2.0], [0.5] * 96]
    for n in (96, SIZE - 1, SIZE, SIZE + 1, 2000, 2 * SIZE):
        out.append([round(rng.uniform(-3, 3), 2) for _ in range(n)])
    out.append([i / 100 for i in range(SIZE, 0, -1)])
    return out


def run(code):
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "t.cpp", Path(d) / "t.exe"
        cpp.write_text(code, encoding="utf-8")
        res = compile_cpp(cpp, exe, False)
        if res is None:
            if shutil.which("g++") or shutil.which("clang++") or _vcvars():
                raise AssertionError("the harness does not compile")
            raise unittest.SkipTest("no host compiler")
        text = "\n".join(" ".join([str(len(c))] + ["%.2f" % v for v in c]) for c in cases())
        r = subprocess.run([str(exe)], input=text, capture_output=True, text=True, timeout=60)
        return [float(x) for x in r.stdout.split()]


def expected():
    out = []
    for c in cases():
        last = sorted(c[-SIZE:])
        out.append(last[len(last) // 2] if last else 0.0)
    return out


class HcrMedian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = CYCLES_INO.read_text(encoding="utf-8")
        cls.globs, cls.fn = extract(cls.src)

    def test_median_matches_reference(self):
        self.assertEqual(run(head() + self.globs + self.fn + MAIN), expected())

    def test_mutant_goes_red(self):
        mutant = self.fn.replace("i < n; i++) {\n    float key", "i + 1 < n; i++) {\n    float key")
        self.assertNotEqual(mutant, self.fn)
        self.assertNotEqual(run(head() + self.globs + mutant + MAIN), expected())

    def test_no_scratch_array(self):
        self.assertNotRegex(self.fn, r"\bstatic\b[^\n]*\[", "the median must not keep its own copy of the ring")

    def test_only_caller_empties_the_ring(self):
        self.assertEqual(len(re.findall(r"= _hcrIntraMedian\(\)", self.src)), 1)
        after = self.src.split("= _hcrIntraMedian()", 1)[1]
        reset = after.index("_hcr_sCount = 0;")
        self.assertNotIn("return", after[:reset])
        self.assertNotIn("satHCRSaveState", after[:reset])
        self.assertNotIn("_hcr_samples", after[:reset])


if __name__ == "__main__":
    unittest.main()
