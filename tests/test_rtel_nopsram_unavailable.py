#!/usr/bin/env python3
"""TASK-3350: on a board without PSRAM, remote telemetry and the local recorder say plainly that they are unavailable.

Bench .76 (OTGW32, no PSRAM), 2026-12-10 (Robert, DM answer A: they stay unavailable as built, the product must say so):
  - POST /api/v2/settings remotetelemetry=true with the right consentVersion answered HTTP 200 and echoed true while
    the read-back stayed false (remoteTelemetryRequestOptIn returns silently without PSRAM).
  - POST /api/v2/diag/recording/start was refused with only "free heap would drop below 5120 B".

Checks:
  1  the REAL remoteTelemetryLocalStart() (RemoteTelemetryDevice.h), compiled against stubs on a board without PSRAM and
     too little heap: it answers DIAG_REFUSED_NO_PSRAM (4), not DIAG_REFUSED_HEAP (2)           (red on the old code)
  2  the REAL diagStartReasonText() (localRecording.h): the reason of that result names PSRAM     (red on the old code)
  3  a board with PSRAM is not touched: its start still gives 0
  5  hard close (Robert, interactive 07:17): a board without PSRAM is refused even when the heap would fit, nothing allocated
  4  REST wiring (source check of the remotetelemetry branch in restAPI.ino; a host build cannot run the web server):
     On without PSRAM is answered with 409 and an error, before remoteTelemetryRequestOptIn() is called; Off stays 200.
     The bench run on .76 shows the real answer.

RTEL_SRC points at another tree (old-vs-fix). Run: python tests/test_rtel_nopsram_unavailable.py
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
import test_remote_telemetry_local_start_leak as leak  # noqa: E402

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def block(src, head):
    i = src.index(head)
    depth, j = 0, src.index("{", i)
    for k in range(j, len(src)):
        depth += src[k] == "{"
        depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(head)


MAIN = r"""
int main(int argc, char **argv) {
  g_init_ok = true;
  if (argv[1][0] == 'p') { g_has_psram = true; g_psram_free = 1930000; }
  else if (argv[1][0] == 'h') { g_free = 120000; g_maxblock = 120000; }   // no PSRAM, heap that would fit the recorder and its ring
  else { g_free = 60000; g_maxblock = 31732; }          // .61 / .76 style: no PSRAM, too little heap
  uint8_t r = remoteTelemetryLocalStart();
  printf("r=%u reason=[%s] live=%d ringcap=%u on=%d\n", r, diagStartReasonText((DiagStartResult)r), g_live, remoteTelemetryRing.cap, (int)remoteTelemetryLocalOn);
  return 0;
}
"""


class LocalStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rec = read("localRecording.h")
        enum = block(rec, "enum DiagStartResult")
        reason = block(rec, "inline const char* diagStartReasonText")
        pre = re.sub(r"enum \{ DIAG_START_OK.*?\};\n", "", leak.PRE, count=1)
        dev = read("RemoteTelemetryDevice.h")
        body = (leak.extract(dev, "static bool remoteTelemetryRingEnsure() {") + leak.extract(dev, "static bool remoteTelemetrySeqPeek(uint64_t &out) {")
                + leak.extract(dev, "uint8_t remoteTelemetryLocalStart() {"))   # LocalStart calls both (ADR-315)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "nopsram.cpp"
        cpp.write_text(pre.replace("#define PSTR(s) s", "#define PSTR(s) s\n" + enum + ";") + reason + "\n" + body + MAIN,
                       encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("nopsram.exe" if os.name == "nt" else "nopsram"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout.strip()
        print(f"  {c}: {out}")
        m = re.match(r"r=(\d+) reason=\[(.*)\] live=(-?\d+) ringcap=(\d+) on=(\d)", out)
        self.last = {"live": int(m.group(3)), "ringcap": int(m.group(4)), "on": int(m.group(5))}
        return int(m.group(1)), m.group(2)

    def test_1_no_psram_start_is_refused_for_the_missing_psram(self):
        r, _ = self.run_case("n")
        self.assertEqual(r, 4, "DIAG_REFUSED_NO_PSRAM expected on a board without PSRAM")

    def test_2_reason_names_psram(self):
        _, reason = self.run_case("n")
        self.assertIn("PSRAM", reason, "the reason must name the missing PSRAM")

    def test_5_no_psram_is_refused_even_when_the_heap_would_fit(self):
        # Robert, 2026-12-10 07:17 (interactive): hard closed in firmware, the heap rule does not open the recorder on a board without PSRAM
        r, reason = self.run_case("h")
        self.assertEqual(r, 4, "a board without PSRAM started the recorder because the heap would fit")
        self.assertIn("PSRAM", reason)
        self.assertEqual(self.last, {"live": 0, "ringcap": 0, "on": 0}, "a refused start must allocate nothing")

    def test_3_psram_board_still_starts(self):
        r, reason = self.run_case("p")
        self.assertEqual((r, reason), (0, ""))


class RestWiring(unittest.TestCase):
    def test_4_on_without_psram_is_409_before_the_opt_in(self):
        rest = read("restAPI.ino")
        i = rest.index('strcasecmp_P(field, PSTR("remotetelemetry")) == 0')
        br = rest[i:rest.index("remoteTelemetryRequestOptIn(", i) + 40]
        self.assertRegex(br, r"EVALBOOLEAN\(newValue\)\s*&&\s*!platformHasPsram\(\)", "no PSRAM check before the opt-in")
        self.assertRegex(br, r"webSend\(409", "On without PSRAM must answer 409")
        self.assertLess(br.index("platformHasPsram"), br.index("RequestOptIn("))


if __name__ == "__main__":
    unittest.main(verbosity=2)
