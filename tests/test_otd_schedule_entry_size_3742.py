#!/usr/bin/env python3
"""TASK-3742 part (e): an entry of the OT-Direct schedule takes 8 B and still says the same.

The real struct, table and interval constants of OTDirect.ino are compiled on the host. What the table must hold is read from
the text of its rows (R_ENTRY / W_ENTRY, the Data-ID and the name of the interval), so not from the code under test.
Also checked: a write of one flag leaves the other flags, the Data-ID and the interval alone, and an interval that is
not one of the four does not compile.
Not covered here: the bytes in the image; those come from the symbol table of the build.

Run: python tests/test_otd_schedule_entry_size_3742.py      OTGW_FW_DIR=<folder> tests another copy of the firmware.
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
import hostcc  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR") or HERE.parent / "src" / "OTGW-firmware")
NAMES = ("OT_STATUS_INTERVAL_MS", "OT_TEMP_INTERVAL_MS", "OT_SLOW_INTERVAL_MS", "OT_WRITE_INTERVAL_MS")
FLAGS = ("disabled", "isWrite", "valueSet", "thermostatWrites")
MAIN = r"""
template <typename T> auto ms(const T& e, int) -> decltype(e.intervalMs()) { return e.intervalMs(); }   // new: a function
template <typename T> uint32_t ms(const T& e, long) { return (uint32_t)e.intervalMs; }                  // old: a field
int main() {
  printf("size %u\n", (unsigned)sizeof(OTScheduleEntry));
  for (const OTScheduleEntry& e : otSchedule)
    printf("row %u %d %u %d%d %u %u\n", e.msgId, (int)e.isWrite, (unsigned)ms(e, 0), (int)e.disabled, (int)e.valueSet, (unsigned)e.cachedValue, (unsigned)e.lastSentMs);
"""
FLAG_CHECK = r"""
  OTScheduleEntry& e = otSchedule[1];
  const uint8_t id = e.msgId; const uint32_t iv = ms(e, 0); unsigned bad = 0;
  for (int m = 0; m < 16; m++) for (int f = 0; f < 4; f++) for (int v = 0; v < 2; v++) {
    e.disabled = m & 1; e.isWrite = m & 2; e.valueSet = m & 4; e.thermostatWrites = m & 8; e.cachedValue = 0xA55A; e.lastSentMs = 0xFFFFFFFFu;
    if (f == 0) e.disabled = v; if (f == 1) e.isWrite = v; if (f == 2) e.valueSet = v; if (f == 3) e.thermostatWrites = v;
    const int want = (m & ~(1 << f)) | (v << f);
    const int got = (int)e.disabled | (int)e.isWrite << 1 | (int)e.valueSet << 2 | (int)e.thermostatWrites << 3;
    bad += got != want || e.msgId != id || ms(e, 0) != iv || e.cachedValue != 0xA55A || e.lastSentMs != 0xFFFFFFFFu;
  }
  printf("flags %u\n", bad);
"""


class ScheduleEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = (FW / "OTDirect.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        consts = [re.search(r"^static constexpr uint32_t %s\s*=\s*(\d+);" % n, src, re.M) for n in NAMES]
        cls.value = {n: int(m.group(1)) for n, m in zip(NAMES, consts)}
        a = src.index("struct OTScheduleEntry {")
        cls.table = src[a:src.index("#undef R_ENTRY", a)]
        cls.pre = "#include <cstdint>\n#include <cstdio>\n" + "\n".join(m.group(0) for m in consts) + "\n"
        cls.rows = [(int(i), int(k == "W"), cls.value[n])
                    for k, i, n in re.findall(r"^\s*([RW])_ENTRY\(\s*(\d+)\s*,\s*(\w+)\s*\)", cls.table, re.M)]
        cls.out = cls.build("t", cls.table, FLAG_CHECK if "thermostatWrites" in cls.table else "")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def build(cls, name, table, extra=""):
        d = Path(cls.tmp.name) / name
        d.mkdir()
        (d / "t.cpp").write_text(cls.pre + table + MAIN + extra + "}\n", encoding="utf-8")
        exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", (), ["/utf-8"])
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler found")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n")

    def test_every_row_has_its_id_direction_and_interval(self):
        self.assertGreater(len(self.rows), 100)
        self.assertEqual(sorted({r[2] for r in self.rows}), sorted(self.value.values()))     # all four intervals are in use
        got = [line for line in self.out if line.startswith("row ")]
        self.assertEqual(got, ["row %d %d %d 00 0 0" % r for r in self.rows])

    def test_an_entry_takes_8_bytes(self):
        self.assertIn("size 8", self.out)

    def test_a_write_of_one_flag_leaves_the_rest_alone(self):
        self.assertIn("flags 0", self.out)

    def test_an_interval_outside_the_four_does_not_compile(self):
        bad = re.sub(r"R_ENTRY\(\s*28\s*,\s*OT_TEMP_INTERVAL_MS\s*\)", "R_ENTRY(28, 20000)", self.table)
        self.assertNotEqual(bad, self.table)
        with self.assertRaises(Exception) as ctx:
            self.build("bad", bad)
        self.assertNotIsInstance(ctx.exception, (unittest.SkipTest, FileExistsError))


if __name__ == "__main__":
    unittest.main(verbosity=1)
