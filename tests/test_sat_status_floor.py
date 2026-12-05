"""/api/v2/sat/status: the largest-free-block floor of the handler (bench 2026-12-05, .63, build 557).

satSendStatusJSON() refused every request with 503 "low heap" for a minute at a largest block of 7-8 KB, because its guard was the 8192
of device/info although the handler (chunked) only allocates the 2640 B snapshot SatStatusSnap plus the response object and one TCP
window. The real guard line of satSendStatusJSON() is cut out of SATcontrol.ino and compiled with the real sendApiBusy() and
sendApiBusyLowHeap() of restAPI.ino (stubs for the response calls and the heap). Checks, for block sizes around the floor:
  1. a block of 7000 B is admitted (old code: refused); the floor constant is below 8192 and above REST_BUSY_MIN_MAXBLOCK (4096);
  2. a block under the floor is refused with 503 "low heap" and counted; under 4096 the connection is aborted (still counted);
  3. exactly the floor is admitted, one byte below is refused.
Run against another SATcontrol.ino with OTGW_SAT_INO=<path> (red run: the code before has the 8192 guard).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rest_admission_rule as base  # noqa: E402
import test_rest_lowheap_count as lh  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", lh.SRC_DIR / "SATcontrol.ino"))

MAIN = r"""
static int g_admitted = 0;
static void satStatusGuard() {
  GUARD_LINE
  g_admitted = 1;
}
int main(int argc, char** argv) {
  g_maxBlock = (uint32_t)atol(argv[1]);
  satStatusGuard();
  printf("ADMIT %d LOWHEAP %u ABORT %d S503 %d MSG %s\n", g_admitted, (unsigned)state.heapdiag.iRestLowHeapCount, g_aborts, g_503, g_msg);
  return 0;
}
"""


class SatStatusFloor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rest = base.REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        minblock = base.block(rest, r"^static const uint32_t REST_BUSY_MIN_MAXBLOCK = \d+;\n", "REST_BUSY_MIN_MAXBLOCK")
        busy = minblock + base.cut(rest, "static void sendApiBusy(") + "\n" + base.cut(rest, "static void sendApiBusyLowHeap(") + "\n"
        fn = re.search(r"^void satSendStatusJSON\(\)\n\{.*?restSendChunked", sat, re.S | re.M)
        assert fn, "satSendStatusJSON() not found"
        g = re.search(r"^[ \t]*if \(platformMaxFreeBlock\(\) < [A-Za-z0-9_]+\) \{ sendApiBusyLowHeap\(\); return; \}$", fn.group(0), re.M)
        assert g, "guard line of satSendStatusJSON() not found"
        const = re.search(r"^static const uint32_t SAT_STATUS_MIN_BLOCK = (\d+);$", sat, re.M)
        cls.floor = int(const.group(1)) if const else 8192   # the old code has the literal 8192 in the guard
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "g.cpp"
        cpp.write_text(lh.STUBS + (const.group(0) + "\n" if const else "") + busy + MAIN.replace("GUARD_LINE", g.group(0).strip()),
                       encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / ("g.exe" if os.name == "nt" else "g"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.exe = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def probe(self, block):
        out = subprocess.run([str(self.exe), str(block)], capture_output=True, text=True, timeout=20).stdout.strip()
        m = re.match(r"ADMIT (\d) LOWHEAP (\d+) ABORT (\d+) S503 (\d+) MSG ?(.*)", out)
        self.assertIsNotNone(m, out)
        return dict(admit=int(m.group(1)), lowheap=int(m.group(2)), abort=int(m.group(3)), s503=int(m.group(4)), msg=m.group(5))

    def test_7000_bytes_is_admitted(self):
        self.assertEqual(self.probe(7000)["admit"], 1, "a 7000 B block must serve sat/status")

    def test_floor_bounds(self):
        self.assertLess(self.floor, 8192)
        self.assertGreater(self.floor, 4096)

    def test_edges(self):
        self.assertEqual(self.probe(self.floor)["admit"], 1)
        r = self.probe(self.floor - 1)
        self.assertEqual((r["admit"], r["lowheap"], r["s503"], r["msg"]), (0, 1, 1, "low heap"))

    def test_below_4096_aborts_and_is_counted(self):
        r = self.probe(4095)
        self.assertEqual((r["admit"], r["lowheap"], r["abort"], r["s503"]), (0, 1, 1, 0))


if __name__ == "__main__":
    unittest.main()
