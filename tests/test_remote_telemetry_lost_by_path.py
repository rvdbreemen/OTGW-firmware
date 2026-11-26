#!/usr/bin/env python3
"""TASK-3092: the recorder says WHY it lost an item.

The proof run of 2026-11-26 lost 2 of 8267 items and the unit could not say why. Every remoteTelemetryLoseItem() call now
carries a reason, the counts are kept per reason and shown in /api/v2/health remote_telemetry:
  lost_lock  the recorder lock was not free within REMOTE_TELEMETRY_LOCK_WAIT_MS
  lost_full  no room in the buffer
  lost_cut   the text was longer than the buffer and was cut

  L1  no call without a reason; every reason is one of LOSE_LOCK, LOSE_FULL, LOSE_CUT
  L2  the REAL function (block "lose item begin/end", compiled on the host) counts per reason, adds to the pending total
      that goes into the next record and to the dropped total; an unknown reason is counted as a cut
  L3  health carries the three counters (RemoteTelemetry.h struct, the read in RemoteTelemetryDevice.h, restAPI.ino)
Mutants: lock counted as full; the pending total not incremented.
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

SRC = HERE.parent / "src" / "OTGW-firmware"
DEV = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")

MAIN = r"""
int main() {
  remoteTelemetryLoseItem(LOSE_LOCK); remoteTelemetryLoseItem(LOSE_LOCK);
  remoteTelemetryLoseItem(LOSE_FULL);
  remoteTelemetryLoseItem(LOSE_CUT); remoteTelemetryLoseItem(LOSE_CUT); remoteTelemetryLoseItem(LOSE_CUT);
  remoteTelemetryLoseItem(77);
  printf("lock %u full %u cut %u pending %u dropped %u\n", remoteTelemetryLostBy[LOSE_LOCK], remoteTelemetryLostBy[LOSE_FULL],
         remoteTelemetryLostBy[LOSE_CUT], remoteTelemetryLostPending, (unsigned)remoteTelemetryDroppedItems);
  return 0;
}
"""


def block():
    a, b = DEV.find("static uint32_t remoteTelemetryLostPending"), DEV.find("// ---- lose item end ----")
    return DEV[a:b] if a >= 0 and b >= 0 else None


def run(code, tag):
    shim = ("#ifdef _MSC_VER\n#define __ATOMIC_RELAXED 0\n#define __atomic_fetch_add(p, v, o) ((*(p)) += (v))\n#define __atomic_load_n(p, o) (*(p))\n#endif\n")   # the firmware uses GCC builtins; the host test is single threaded
    src = ("#include <cstdint>\n#include <cstdio>\n" + shim + "static uint32_t remoteTelemetryDroppedItems = 0;\n" + code + MAIN)
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / f"lost_{tag}.cpp"
        cpp.write_text(src, encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp) / (f"lost_{tag}.exe" if os.name == "nt" else f"lost_{tag}"))
        if exe is None:
            return None
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip()


WANT = "lock 2 full 1 cut 4 pending 7 dropped 7"


class LostByPath(unittest.TestCase):
    def test_l1_every_call_has_a_reason(self):
        self.assertNotIn("remoteTelemetryLoseItem()", DEV)
        calls = re.findall(r"remoteTelemetryLoseItem\(([^)]*)\)", DEV)
        calls = [c for c in calls if c != "uint8_t why"]
        self.assertGreaterEqual(len(calls), 15)
        for c in calls:
            self.assertIn(c, ("LOSE_LOCK", "LOSE_FULL", "LOSE_CUT"))

    def test_l2_counts_per_reason(self):
        code = block()
        self.assertIsNotNone(code, "no lose item block")
        out = run(code, "real")
        if out is None:
            self.skipTest("no host C++ compiler")
        self.assertEqual(out, WANT)

    def mutant(self, name, old, new):
        code = block()
        self.assertIn(old, code)
        out = run(code.replace(old, new, 1), name)
        if out is None:
            self.skipTest("no host C++ compiler")
        self.assertNotEqual(out, WANT, f"mutant {name} still passes")

    def test_mutant_lock_counted_as_full(self):
        self.mutant("lockfull", "enum { LOSE_LOCK = 0, LOSE_FULL = 1,", "enum { LOSE_LOCK = 1, LOSE_FULL = 1,")

    def test_mutant_pending_not_incremented(self):
        self.mutant("pending", "__atomic_fetch_add(&remoteTelemetryLostPending, 1u, __ATOMIC_RELAXED);", "")

    def test_l3_health_carries_the_counters(self):
        hdr = (SRC / "RemoteTelemetry.h").read_text(encoding="utf-8")
        self.assertIn("uint32_t lostLock, lostFull, lostCut;", hdr)
        for f in ("h.lostLock =", "h.lostFull =", "h.lostCut ="):
            self.assertIn(f, DEV)
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        for k in ("lost_lock", "lost_full", "lost_cut"):
            self.assertIn(f'je.field(F("{k}")', rest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
