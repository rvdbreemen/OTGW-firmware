"""TASK-3230 / ADR-300 B2: rest_max_inflight in /api/v2/health is what the memory rule admits NOW.

The real restAdvertisedInflight() and restEffectiveInflightCap() are cut out of restAPI.ino and compiled on the host (once as a
production build, once as a prerelease build) with stubs for the heap and the in-flight counter. The health writer line is checked in the
source, because the value on the wire is what the web UI follows.

Properties:
  1. advertised == the cap restEffectiveInflightCap() returns with ONE request in flight (the same verdict, minus the liveness rule).
  2. advertised never exceeds the cap the rule returns for any in-flight count of 1 or more (the page is never told more than is admitted).
  3. the base cap only while maxblock >= 8192 and freeheap >= 8192 + 14336; otherwise 1.
Run against another restAPI.ino with OTGW_RESTAPI_INO=<path> (red run: the code before B2 has no restAdvertisedInflight()).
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

REST_INO = base.REST_INO

MAIN = r"""
#if !defined(_VERSION_PRERELEASE)
static bool restDebugToggleForceStarved() { return false; }
#endif
int main(int argc, char** argv) {
  if (argc < 4) return 2;
  restInFlight = (uint8_t)atoi(argv[1]);
  g_maxBlock = (uint32_t)atol(argv[2]);
  g_freeHeap = (uint32_t)atol(argv[3]);
  if (argc > 4 && strcmp(argv[4], "B") == 0) restDebugToggleForceStarved();
  printf("CAP %u ADV %u\n", (unsigned)restEffectiveInflightCap(), (unsigned)restAdvertisedInflight());
  return 0;
}
"""


class Advertised(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cap_def = base.block(src, r"^#ifndef REST_MAX_INFLIGHT\n.*?^#endif\n", "REST_MAX_INFLIGHT block")
        starved = base.block(src, r"^#if defined\(_VERSION_PRERELEASE\)\nstatic std::atomic<bool> s_restForceStarved.*?^#endif\n", "TASK-2921 block")
        cap_base = base.block(src, r"^#if defined\(_VERSION_PRERELEASE\)\nstatic inline uint8_t restCapBase\(\).*?^#endif\n", "restCapBase() block")
        fn = base.cut(src, "static inline uint8_t restEffectiveInflightCap(")
        adv = base.cut(src, "static inline uint8_t restAdvertisedInflight(")   # AssertionError on the code before B2
        m = re.search(r"^#if defined\(_VERSION_PRERELEASE\)\n// TASK-3104 parts A to C.*?^#endif\n", src, re.S | re.M)
        cls.src = src
        cls.tmp = tempfile.TemporaryDirectory()
        (Path(cls.tmp.name) / "restGateDiag.h").write_text(base.DIAG_H.read_text(encoding="utf-8"), encoding="utf-8")
        cls.exe = {}
        builds = [("prod", "")]
        if m:
            builds.append(("pre", "#define _VERSION_PRERELEASE \"beta.1\"\n"))
        for name, define in builds:
            body = cap_def + starved + cap_base + (m.group(0) if (m and name == "pre") else "") + fn + "\n" + adv + "\n"
            cpp = Path(cls.tmp.name) / (name + ".cpp")
            cpp.write_text(define + base.STUBS + '#include "restGateDiag.h"\n' + body + MAIN, encoding="utf-8")
            exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            cls.exe[name] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cap(self, build, inflight, mb, fh, starved=False):
        argv = [str(self.exe[build]), str(inflight), str(mb), str(fh)] + (["B"] if starved else [])
        r = subprocess.run(argv, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = re.search(r"CAP (\d+) ADV (\d+)", r.stdout)
        self.assertIsNotNone(m, r.stdout)
        return int(m.group(1)), int(m.group(2))

    # (maxblock, freeheap) -> advertised; includes the .63 steady state and the two cases where the old and the new rule differ
    POINTS = [
        ((12276, 22240), 1),   # .63 bench, free heap 288 B under the line
        ((9204, 19736), 1),    # .63 bench minimum
        ((17000, 21000), 1),   # old rule admitted 2 here (maxblock >= 16000), the memory rule refuses: free heap short
        ((12000, 30000), 4),   # old rule 1 (maxblock < 16000), the memory rule admits 4
        ((8192, 22528), 4),    # exactly at both thresholds
        ((8191, 60000), 1),    # block one byte short
        ((30000, 22527), 1),   # free heap one byte short
        ((60000, 60000), 4),
    ]

    def test_points(self):
        for build in self.exe:
            for (mb, fh), want in self.POINTS:
                with self.subTest(build=build, maxblock=mb, freeheap=fh):
                    self.assertEqual(self.run_cap(build, 1, mb, fh)[1], want)

    def test_equals_the_cap_with_one_in_flight_and_never_exceeds_it(self):
        for build in self.exe:
            for mb in (0, 4000, 8191, 8192, 12276, 16000, 24000, 60000):
                for fh in (0, 9000, 19736, 22240, 22527, 22528, 35000, 80000):
                    adv = self.run_cap(build, 1, mb, fh)[1]
                    cap1 = self.run_cap(build, 1, mb, fh)[0]
                    self.assertEqual(adv, cap1, (build, mb, fh))
                    for n in (1, 2, 3, 4):
                        cap, adv_n = self.run_cap(build, n, mb, fh)
                        self.assertEqual(adv_n, adv, "advertised must not depend on in-flight (%s %d %d %d)" % (build, n, mb, fh))
                        self.assertLessEqual(adv, cap, (build, n, mb, fh))

    def test_starved_key_advertises_one(self):
        if "pre" not in self.exe:
            self.skipTest("no prerelease build in this restAPI.ino")
        self.assertEqual(self.run_cap("pre", 0, 60000, 60000, starved=True)[1], 1)

    def test_health_field_is_the_advertised_value(self):
        self.assertRegex(self.src, r'je\.field\(F\("rest_max_inflight"\),\s*\(uint32_t\)restAdvertisedInflight\(\)\)')


if __name__ == "__main__":
    unittest.main()
