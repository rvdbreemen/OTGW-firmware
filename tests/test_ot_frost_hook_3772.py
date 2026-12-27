#!/usr/bin/env python3
"""TASK-3772 (ADR-379 point 2): which OpenTherm lines reach the frost guard as "what the thermostat asks and measures".

The real processOT() and printAndPublishOTframe(), cut from src/OTGW-firmware/OTGW-Core.ino and compiled with the stubs of
tests/test_ot_log_order.py; satFrostOnThermostatFrame() is replaced by a recorder. Lines as the PIC and OT-Direct give them.
Old-vs-new: OTGW_CORE_INO points at an OTGW-Core.ino from before TASK-3772; the cases that expect a call go red there.
NOT COVERED: that the PIC or OT-Direct makes these lines (OT-Direct: bridgeFrameToParser()); what the guard does with the values
(tests/test_sat_frost_thermostat_3772.py).
Run: python tests/test_ot_frost_hook_3772.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ot_log_order as O  # noqa: E402

STUB = "static void satFrostOnThermostatFrame(...) {}"
RECORDER = "static void satFrostOnThermostatFrame(uint8_t id, uint8_t type, uint16_t v) { printf(\"%u %u %04X\\n\", id, type, v); }"
U16 = "uint16_t u16() const { return 0; }"
# argv: <flags><line> ...; flags is r (replayed), s (suppressOutput, OT-Direct with PS=1) or - (neither). 100 ms between two lines.
MAIN = r'''
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    g_clock_ms = 10000 + 100 * i;
    const char* s = argv[i] + 1;
    processOT(s, (int)strlen(s), argv[i][0] == 's', false, argv[i][0] == 'r');
  }
  processOT("B40050000", 9, false, false, false);   // processOT() prints one line late: this pushes out the last one
  return 0;
}
'''
CH_ON, TSET_24, ROOM_5 = "T00000100", "T10011800", "T10180500"
EXPECT = {CH_ON: "0 0 0100", TSET_24: "1 1 1800", ROOM_5: "24 1 0500"}


class FrostHook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert O.PRE.count(STUB) == 1 and O.PRE.count(U16) == 1
        pre = O.PRE.replace(STUB, RECORDER).replace(U16, "uint16_t u16() const { return (uint16_t)((valueHB << 8) | valueLB); }")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(pre + O.region(O.CORE.read_text(encoding="utf-8")) + MAIN, encoding="utf-8")
        cls.exe = O.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if cls.exe is None:
            cls.tmp.cleanup()
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def calls(self, *lines):
        return subprocess.run([str(self.exe), *lines], capture_output=True, text=True, check=True, timeout=30).stdout.splitlines()

    def test_the_three_lines_of_the_thermostat_count(self):
        self.assertEqual(self.calls("-" + CH_ON, "-" + TSET_24, "-" + ROOM_5), [EXPECT[CH_ON], EXPECT[TSET_24], EXPECT[ROOM_5]])

    def test_a_line_with_the_parity_bit_counts(self):
        self.assertEqual(self.calls("-T90180500"), [EXPECT[ROOM_5]])

    def test_a_line_that_the_gateway_replaces_still_gives_the_value_of_the_thermostat(self):
        # CS=30 on the boiler side (R) while the thermostat asks 24 C: the guard must see 24, not 30
        self.assertEqual(self.calls("-" + TSET_24, "-R10011E00", "-BD0011E00"), [EXPECT[TSET_24]])

    def test_it_counts_without_output_too(self):      # OT-Direct with PS=1
        self.assertEqual(self.calls("s" + ROOM_5, "s" + CH_ON), [EXPECT[ROOM_5], EXPECT[CH_ON]])

    def test_lines_that_are_not_from_the_thermostat_do_not_count(self):
        self.assertEqual(self.calls("-R10011E00", "-B50180500", "-A50180500", "-R00000100"), [])

    def test_a_parity_error_and_a_replayed_line_do_not_count(self):
        self.assertEqual(self.calls("-E10180500", "r" + CH_ON, "r" + TSET_24, "r" + ROOM_5), [])

    def test_other_message_ids_do_not_count(self):
        self.assertEqual(self.calls("-T00190000", "-T10101400"), [])


if __name__ == "__main__":
    unittest.main()
