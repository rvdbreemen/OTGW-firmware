#!/usr/bin/env python3
"""TASK-2901 poc.34 (Robert 2026-11-20): a full send queue gives up its oldest record, never the one the upload is
sending, and capture goes on; once the upload is back the queue drains oldest first.

Compiles the real rtel::slotFree / slotOldest / slotForNew of RemoteTelemetryPolicy.h (only the Slot part: the rest of
the header uses GCC builtins) and runs an outage: 8 slots, 20 records closed while nothing is delivered, the oldest
queued record "on the wire" for the first 10 closes. Then the upload comes back and drains.
Expect: no record is refused, 12 are given up and they are always the oldest not on the wire, the record on the
wire survives, and the drain delivers the 8 newest records in seq order.
Red on 18a955cbf (no slotForNew). RTEL_SRC=<dir> tests another copy.
Run: python tests/test_remote_telemetry_queue_evict.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))

MAIN = r"""
#include <cstdio>
int main() {
  static uint8_t mem[8][4];
  rtel::Slot s[8];
  for (int i = 0; i < 8; i++) s[i] = {mem[i], 0, 0, 0, false, false};
  uint64_t seq = 100, onWire = 0;
  for (int k = 0; k < 20; k++) {
    rtel::Slot *o = rtel::slotOldest(s, 8);
    onWire = (k < 10 && o) ? o->seq : 0;           // the upload holds the oldest record for the first 10 closes
    uint64_t oldestFree = 0;                        // the oldest queued record that is not on the wire
    for (int i = 0; i < 8; i++) if (s[i].busy && s[i].seq != onWire && (!oldestFree || s[i].seq < oldestFree)) oldestFree = s[i].seq;
    bool ev = false;
    rtel::Slot *f = rtel::slotForNew(s, 8, onWire, ev);
    if (!f) { printf("R %llu\n", (unsigned long long)seq); seq++; continue; }
    if (ev) printf("E %llu %llu %llu\n", (unsigned long long)f->seq, (unsigned long long)oldestFree, (unsigned long long)onWire);
    f->seq = seq++; f->busy = true;
  }
  for (;;) {                                        // the upload is back: drain oldest first
    rtel::Slot *o = rtel::slotOldest(s, 8);
    if (!o) break;
    printf("D %llu\n", (unsigned long long)o->seq);
    o->busy = false;
  }
  return 0;
}
"""


def extract(pol):
    a = pol.index("struct Slot {")
    end = pol.index("inline Slot *slotForNew") if "inline Slot *slotForNew" in pol else pol.index("inline Slot *slotOldest")
    e = pol.index("\n}\n", end) + 3
    return "namespace rtel {\n" + pol[a:e] + "}\n"


class Evict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pol = (SRC / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "e.cpp"
        cpp.write_text("#include <cstddef>\n#include <cstdint>\n" + extract(pol) + MAIN, encoding="utf-8")
        try:
            exe = compile_cpp(cpp, Path(cls.tmp.name) / ("e.exe" if os.name == "nt" else "e"))
        except AssertionError as err:            # slotForNew missing on the old code: a compile failure is the red
            raise AssertionError(f"does not compile against this RemoteTelemetryPolicy.h: {str(err)[:300]}")
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        cls.out = [l.split() for l in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rows(self, k):
        return [list(map(int, r[1:])) for r in self.out if r[0] == k]

    def test_nothing_refused(self):
        self.assertEqual(self.rows("R"), [], "a closed record was refused: capture would lose it")

    def test_evicts_the_oldest_not_on_the_wire(self):
        ev = self.rows("E")
        self.assertEqual(len(ev), 12)
        for given_up, oldest_free, on_wire in ev:
            self.assertEqual(given_up, oldest_free)
            self.assertNotEqual(given_up, on_wire)

    def test_drain_in_order_and_record_on_the_wire_kept(self):
        d = [r[0] for r in self.rows("D")]
        self.assertEqual(d, sorted(d))
        self.assertEqual(d, list(range(112, 120)), "after the outage the queue holds the 8 newest records")
        # the record on the wire (100, protected for the first 10 closes) was only given up once it was off the wire
        ev = self.rows("E")
        idx = next(i for i, r in enumerate(ev) if r[0] == 100)
        self.assertTrue(all(r[2] == 0 for r in ev[idx:idx + 1]), "100 was given up while on the wire")


if __name__ == "__main__":
    unittest.main(verbosity=2)
