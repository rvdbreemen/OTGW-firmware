#!/usr/bin/env python3
"""TASK-3516 AC3 (ADR-353 rule 5, Robert "A: accepteer" 2026-12-17): every backoff wait draws from a per-unit generator
seeded once at boot from the factory MAC mixed with a hardware random value; never the telemetry id, not stored, not sent.

Why the MAC is in the seed (rule 5): the hardware RNG is only fully random while the radio runs, which is not the case on a
wired unit with WiFi off. The worst case is modelled here: a hardware RNG that returns the same value on every unit.

Compiles the REAL remoteTelemetryBackoff() of src/OTGW-firmware/RemoteTelemetryDevice.h, and the REAL remoteTelemetryRandom()
when it exists, with the REAL src/OTGW-firmware/RemoteTelemetryPolicy.h; the MAC and the hardware RNG are stubs.
  1  100 units with different MACs and the same hardware value get 100 different schedules (8 waits each)
  2  the same unit gets different schedules at two boots (another hardware value)
  3  equal jitter keeps every wait at 50 to 100 percent of its base
  4  the generator state stays inside remoteTelemetryRandom(): no debug line, health field, record or NVS key holds it
Mutants: a seed from the MAC alone fails 2; a seed from the hardware value alone fails 1.
Run: python tests/test_remote_telemetry_prng.py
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

SRC = HERE.parent / "src" / "OTGW-firmware"
DEV = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
POLICY = (SRC / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8")

PRE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
#define F(x) (reinterpret_cast<const __FlashStringHelper *>(x))
#define PSTR(x) (x)
class __FlashStringHelper;
#define DebugTf(...) do {} while (0)
#define DebugTln(...) do {} while (0)
static uint32_t g_now = 0;
static uint32_t millis() { return g_now; }
static uint32_t g_hw = 12345u;                                   // the hardware RNG: one value on every unit (radio off)
static uint32_t platformHardwareRandom() { return g_hw; }
static uint8_t g_mac[6] = {0x24, 0x6f, 0x28, 0, 0, 0};
static void platformGetMacAddress(uint8_t *mac) { memcpy(mac, g_mac, 6); }
enum { SVC_OFF, SVC_PROBE, SVC_UP, SVC_BACKOFF, SVC_UID_TAKEN };
static int remoteTelemetrySvc = SVC_PROBE;
static uint8_t remoteTelemetryBackoffStep = 0;
static uint32_t remoteTelemetryNextProbe = 0;
static bool remoteTelemetryWanted = true, remoteTelemetryActive = true, remoteTelemetryLastSkipped = false;
static volatile bool remoteTelemetryStopped = false, remoteTelemetryBlockedNow = false;
static const uint32_t REMOTE_TELEMETRY_SKIP_RETRY_MS = 30000;
static char remoteTelemetryUid[16] = "testunit01";
static void remoteTelemetryPause(bool) {}
static void remoteTelemetryUpdateActive() {}
static void remoteTelemetryEvUploadPause(bool, const char *) {}
static uint32_t remoteTelemetryCapMs() { return rtel::BACKOFF_MAX_MS; }
"""

MAIN = r"""
int main(int argc, char **argv) {
  // argv: mac3 mac4 mac5 hw ; prints the waits of 8 failures in a row after one boot
  g_mac[3] = (uint8_t)atoi(argv[1]); g_mac[4] = (uint8_t)atoi(argv[2]); g_mac[5] = (uint8_t)atoi(argv[3]);
  g_hw = (uint32_t)strtoul(argv[4], nullptr, 10);
  for (int i = 0; i < 8; i++) {
    const uint8_t step = remoteTelemetryBackoffStep;
    remoteTelemetryBackoff(F("service unreachable"), false);
    printf("W %u %u\n", (unsigned)step, (unsigned)(remoteTelemetryNextProbe - g_now));
    g_now = remoteTelemetryNextProbe;
  }
  return 0;
}
"""


def build(dev, policy_path, tmp, name):
    heads = ["static void remoteTelemetryBackoff("]
    body = ""
    if "static uint32_t remoteTelemetryRandom() {" in dev:
        a = dev.index("static uint32_t remoteTelemetryRng")
        body += dev[a:dev.index("\n", a) + 1] + leak.extract(dev, "static uint32_t remoteTelemetryRandom() {")
    body += "".join(leak.extract(dev, h) for h in heads)
    cpp = Path(tmp) / f"{name}.cpp"
    cpp.write_text(PRE.replace("@HDR@", str(policy_path).replace("\\", "/")) + body + MAIN, encoding="utf-8")
    return compile_cpp(cpp, Path(tmp) / (f"{name}.exe" if os.name == "nt" else name))


def schedule(exe, unit, hw):
    out = subprocess.run([str(exe), str(unit >> 16 & 255), str(unit >> 8 & 255), str(unit & 255), str(hw)],
                         capture_output=True, text=True, check=True).stdout
    return tuple((int(p[1]), int(p[2])) for p in (l.split() for l in out.splitlines()) if p[:1] == ["W"])


class Prng(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(DEV, SRC / "RemoteTelemetryPolicy.h", cls.tmp.name, "prng")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def mutant_exe(self, name, old, new):
        self.assertEqual(POLICY.count(old), 1, old)
        p = Path(self.tmp.name) / f"{name}.h"
        p.write_text(POLICY.replace(old, new), encoding="utf-8")
        return build(DEV, p, self.tmp.name, name)

    def test_1_hundred_units_hundred_schedules(self):
        s = {schedule(self.exe, u, 12345) for u in range(100)}
        print(f"  100 units, one hardware value: {len(s)} different schedules")
        self.assertEqual(len(s), 100)

    def test_2_two_boots_two_schedules(self):
        a, b = schedule(self.exe, 7, 12345), schedule(self.exe, 7, 99991)
        self.assertNotEqual(a, b)

    def test_3_equal_jitter_50_to_100_percent(self):
        for u in range(20):
            for step, w in schedule(self.exe, u, 4242 + u):
                base = min(60000 << min(step, 8), 15 * 60000)
                self.assertTrue(base // 2 <= w <= base, (u, step, w, base))

    def test_4_the_state_stays_inside(self):
        self.assertIn("static uint32_t remoteTelemetryRandom() {", DEV, "AC3: one per-unit generator")
        uses = [m.start() for m in re.finditer(r"remoteTelemetryRng\b", DEV)]
        fn = DEV.index("static uint32_t remoteTelemetryRandom() {")
        end = DEV.index("\n}\n", fn)
        decl = DEV.index("static uint32_t remoteTelemetryRng") + len("static uint32_t ")
        self.assertTrue(all(i == decl or fn <= i <= end for i in uses), "the generator state is read only by remoteTelemetryRandom()")
        tree = "".join(p.read_text(encoding="utf-8", errors="replace") for p in SRC.glob("*.*") if p.suffix in (".h", ".ino", ".cpp"))
        self.assertEqual(len(re.findall(r"remoteTelemetryRng\b", tree)), len(uses), "no other file touches it")
        for line in DEV[fn:end].splitlines():
            self.assertNotRegex(line, r"Debug|prefs|je\.field|printf", "no debug line, NVS key or health field in the generator")
        self.assertNotIn("platformHardwareRandom(), cap", DEV, "every backoff wait draws from the per-unit generator")
        self.assertNotIn("platformHardwareRandom(), rtel::BACKOFF_PAUSE_MAX_MS", DEV)

    def test_5_mutant_mac_only_seed_repeats_at_every_boot(self):
        exe = self.mutant_exe("maconly", "x ^= (uint64_t)hw << 16;", "")
        self.assertEqual(schedule(exe, 7, 12345), schedule(exe, 7, 99991), "the mutant must repeat: then test 2 catches it")

    def test_6_mutant_hw_only_seed_is_the_same_on_every_unit(self):
        exe = self.mutant_exe("hwonly", "uint64_t x = mac48;", "uint64_t x = 0;")
        self.assertLess(len({schedule(exe, u, 12345) for u in range(100)}), 100, "the mutant must collide: then test 1 catches it")


if __name__ == "__main__":
    unittest.main(verbosity=2)
