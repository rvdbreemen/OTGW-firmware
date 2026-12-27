#!/usr/bin/env python3
"""TASK-3779 (ADR-422): a read of MsgID 25 by the thermostat on OT-Direct reaches satPm25NoteFrame(), which notes its time (t25ReadMs).

The gateway reads MsgID 25 itself only when the thermostat did not for 45 s, so a missing stamp would cost that thermostat its reads.
REAL code: processOT(), cut from OTGW-Core.ino with the stubs of tests/test_ot_log_order.py; satPm25NoteFrame() is replaced by a recorder
(the function itself: tests/test_sat_pm25_poll.py). TEXT only: that OT-Direct hands a thermostat frame over as one it did not make itself.
Run: python tests/test_otd_frame_stamps_25_3779.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ot_log_order as O  # noqa: E402

STUB = "static void satPm25NoteFrame(...) {}"
RECORDER = ("template <class Bus, class... Rest> static void satPm25NoteFrame(Bus&, char src, uint8_t type, uint8_t id, Rest...) "
            '{ printf("%c %u %u\\n", src, type, id); }')
# argv: <flag><line>; flag l = made by the gateway itself, r = replayed, s = without output (PS=1), - = none of these
MAIN = r"""
int main(int argc, char** argv) {
  processOT("T10010000", 9, false, false, false);   // the first frame after a start is only stored
  for (int i = 1; i < argc; i++) {
    g_clock_ms = 10000 + 100 * i;
    const char* s = argv[i] + 1;
    processOT(s, (int)strlen(s), argv[i][0] == 's', argv[i][0] == 'l', argv[i][0] == 'r');
  }
  return 0;
}
"""
ASKS_25 = "T00190000"


class Stamp25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert O.PRE.count(STUB) == 1
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(O.PRE.replace(STUB, RECORDER) + O.region(O.CORE.read_text(encoding="utf-8")) + MAIN, encoding="utf-8")
        cls.exe = O.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def calls(self, *lines):
        return subprocess.run([str(self.exe), *lines], capture_output=True, text=True, check=True, timeout=30).stdout.splitlines()

    def test_the_read_of_the_thermostat_arrives_with_and_without_output(self):
        self.assertEqual(self.calls("-" + ASKS_25), ["T 0 25"])
        self.assertEqual(self.calls("s" + ASKS_25), ["T 0 25"])

    def test_a_replayed_line_and_a_frame_of_the_gateway_itself_do_not(self):
        self.assertEqual(self.calls("r" + ASKS_25, "l" + ASKS_25, "-" + ASKS_25), ["T 0 25"], "only the last one counts")

    def test_our_own_read_of_25_does_not_look_like_one_of_the_thermostat(self):
        self.assertEqual(self.calls("-R00190000"), ["R 0 25"])

    def test_ot_direct_gives_a_thermostat_frame_as_one_it_did_not_make(self):
        otd = (O.CORE.parent / "OTDirect.ino").read_text(encoding="utf-8")
        core = O.CORE.read_text(encoding="utf-8")
        self.assertIn("const bool localAnswer = (prefix == 'A') || (prefix == 'B' && IS_LOOPBACK_MODE());", otd)
        self.assertIn("localAnswer ? OTFRAME_SRC_OTDIRECT_LOCAL : OTFRAME_SRC_OTDIRECT);", otd)
        self.assertTrue(re.search(r"processOT\([^;]*OTFRAME_SRC_OTDIRECT_LOCAL", core), "the queue tells processOT() which frames the gateway made")


if __name__ == "__main__":
    unittest.main()
