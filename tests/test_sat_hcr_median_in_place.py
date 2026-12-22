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


# The first part of the real satHCRAddSample(), up to the day boundary, from every start state a reset on the other task can leave.
ADD_STUBS = """
static struct { struct { bool bActive; float fError; } sat; } state;
#define PSTR(x) x
#define SATTraceTf(...) do {} while (0)
"""
ADD_MAIN = r"""
int main() {   // per line: head and count before, then head, count and the slot that got the sample
  const int cases[][2] = {{0, 0}, {5, 5}, {7, 0}, {0, 7}, {1439, 0}, {1439, 1439}, {3, 1440}, {1439, 1440}};
  state.sat.bActive = true; state.sat.fError = -9.0f;
  for (auto& c : cases) {
    for (int i = 0; i < HCR_INTRADAY_SIZE; i++) _hcr_samples[i] = 0;
    _hcr_sHead = c[0]; _hcr_sCount = c[1];
    satHCRAddSample();
    int at = -1; for (int i = 0; i < HCR_INTRADAY_SIZE; i++) if (_hcr_samples[i] == 9.0f) at = i;
    printf("%d %d %d\n", (int)_hcr_sHead, (int)_hcr_sCount, at);
  }
  return 0;
}
"""
ADD_EXPECTED = [(1, 1, 0), (6, 6, 5), (1, 1, 0), (8, 8, 7), (1, 1, 0), (0, 1440, 1439), (4, 1440, 3), (0, 1440, 1439)]
REPAIR = "if (_hcr_sCount < HCR_INTRADAY_SIZE) _hcr_sHead = _hcr_sCount;"


def add_sample(src):
    m = re.search(r"^void satHCRAddSample\(\)\s*\{.*?(?=^  // Check for day boundary)", src, re.S | re.M)
    if not m:
        raise AssertionError("satHCRAddSample() or its day boundary comment not found")
    return m.group(0) + "}\n"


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


def run_raw(code, text=""):
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "t.cpp", Path(d) / "t.exe"
        cpp.write_text(code, encoding="utf-8")
        res = compile_cpp(cpp, exe, False)
        if res is None:
            if shutil.which("g++") or shutil.which("clang++") or _vcvars():
                raise AssertionError("the harness does not compile")
            raise unittest.SkipTest("no host compiler")
        r = subprocess.run([str(exe)], input=text, capture_output=True, text=True, timeout=60)
        return r.stdout


def run(code):
    text = "\n".join(" ".join([str(len(c))] + ["%.2f" % v for v in c]) for c in cases())
    return [float(x) for x in run_raw(code, text).split()]


def run_add(globs, fn):
    out = run_raw(head() + ADD_STUBS + globs + fn + ADD_MAIN)
    return [tuple(int(x) for x in line.split()) for line in out.splitlines()]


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

    def test_a_sample_after_a_reset_on_the_other_task(self):
        self.assertEqual(run_add(self.globs, add_sample(self.src)), ADD_EXPECTED)

    def test_mutant_without_the_repair_goes_red(self):
        fn = add_sample(self.src)
        self.assertIn(REPAIR, fn)
        self.assertNotEqual(run_add(self.globs, fn.replace(REPAIR, "")), ADD_EXPECTED)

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
