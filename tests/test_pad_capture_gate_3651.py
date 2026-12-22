"""TASK-3651: the TX pad capture is a bench tool, compiled only with -DOTGW_PAD_CAPTURE.

On beta.704 the capture linked the RMT RX driver interrupt code into IRAM on every board. On a Classic with PSRAM (.63)
that lowered the largest free internal block to 7668 B, under the 8192 B floor of /api/v2/device/info, which then
answered 503 on every call. These checks pin the gate in the source and, when the images are on this machine, check the
built images with scripts/check_static_ram.py.

Limits: the source checks prove the gate, not the heap; the image checks need the .elf files (skipped without them);
the largest free block itself is only shown on a unit (bench, TASK-3651 AC3).
"""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OTD = ROOT / "src" / "OTGW-firmware" / "OTDirect.ino"
INI = ROOT / "platformio.ini"
GATE = ROOT / "scripts" / "check_static_ram.py"
FIELD = ROOT.parent / "OTGW-field-data" / "_builds" / "artifacts-task3522"
ELF_704 = FIELD / "beta704-055793c" / "OTGW-firmware-esp32-combo-2.0.0-beta.704+055793c.elf"


def gate_problems(otd, ini):
    """Return the list of problems with the pad capture gate (empty = the gate holds)."""
    out = []
    m = re.search(r"#if (.*)\n#define OTD_PAD_CAPTURE 1\n#else\n#define OTD_PAD_CAPTURE 0\n#endif", otd)
    if not m:
        out.append("no OTD_PAD_CAPTURE switch")
    else:
        cond = m.group(1)
        for need in ("defined(_VERSION_PRERELEASE)", "defined(OTGW_PAD_CAPTURE)", "SOC_RMT_SUPPORTED"):
            if need not in cond:
                out.append("pad capture switch does not require " + need)
    begin = otd.find("// TASK-3522 pad capture begin")
    if begin < 0:
        out.append("pad capture block missing")
    else:
        guard = otd.rfind("#if", 0, begin)
        if otd[guard:otd.index("\n", guard)].strip() != "#if OTD_PAD_CAPTURE":
            out.append("pad capture block is not guarded by OTD_PAD_CAPTURE")
    for use in ("padCleared = otdPadClear();", "const bool whole = otdPadCopy(&p);"):
        i = otd.find(use)
        if i < 0:
            out.append("missing in the endpoint: " + use)
            continue
        guard = otd.rfind("#if", 0, i)
        line = otd[guard:otd.index("\n", guard)].strip()
        if line != "#if OTD_PAD_CAPTURE" and not (line == "#if !OTD_PAD_CAPTURE" and "#else" in otd[guard:i]):
            out.append("endpoint uses the pad capture outside the switch: " + use)
    combo = re.search(r"^\[env:esp32-combo\]\n(.*?)(?=^\[env:)", ini, re.M | re.S)
    if combo is None:
        out.append("no [env:esp32-combo] in platformio.ini")
    elif re.search(r"^\s*-DOTGW_PAD_CAPTURE\b", combo.group(1), re.M):
        out.append("the release env esp32-combo compiles the pad capture")
    return out


class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.otd = OTD.read_text(encoding="utf-8")
        cls.ini = INI.read_text(encoding="utf-8")

    def test_gate_holds(self):
        self.assertEqual(gate_problems(self.otd, self.ini), [])

    def test_old_guard_is_caught(self):
        old = self.otd.replace(" && defined(OTGW_PAD_CAPTURE)", "", 1)
        self.assertIn("pad capture switch does not require defined(OTGW_PAD_CAPTURE)", gate_problems(old, self.ini))

    def test_block_outside_the_switch_is_caught(self):
        old = self.otd.replace("#if OTD_PAD_CAPTURE\n// TASK-3522 pad capture begin",
                               "#if defined(_VERSION_PRERELEASE)\n// TASK-3522 pad capture begin", 1)
        self.assertIn("pad capture block is not guarded by OTD_PAD_CAPTURE", gate_problems(old, self.ini))

    def test_flag_in_the_release_env_is_caught(self):
        bad = self.ini.replace("  -DOPENTHERM_TX_RMT\n", "  -DOPENTHERM_TX_RMT\n  -DOTGW_PAD_CAPTURE\n", 1)
        self.assertIn("the release env esp32-combo compiles the pad capture", gate_problems(self.otd, bad))

    def test_beta704_source_is_red(self):
        """The 704 source (before TASK-3651) had no switch at all."""
        old = self.otd
        old = re.sub(r"// TASK-3651: the pad capture is a bench tool.*?#endif\n\n#if OTD_PAD_CAPTURE\n",
                     "#if defined(_VERSION_PRERELEASE) && defined(SOC_RMT_SUPPORTED) && SOC_RMT_SUPPORTED\n", old,
                     count=1, flags=re.S)
        self.assertIn("no OTD_PAD_CAPTURE switch", gate_problems(old, self.ini))


def run_gate(elf):
    return subprocess.run([sys.executable, "-I", str(GATE), str(elf)], capture_output=True, text=True)


@unittest.skipUnless(ELF_704.is_file() and (ROOT / "scripts" / "static_ram_baseline.json").is_file(),
                     "beta.704 image or baseline not on this machine")
class Image(unittest.TestCase):
    def test_beta704_image_is_red(self):
        r = run_gate(ELF_704)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("bench-only pad capture symbols", r.stdout)

    @unittest.skipUnless(os.environ.get("OTGW_STATIC_RAM_ELF"), "set OTGW_STATIC_RAM_ELF to a release image")
    def test_release_image_is_green(self):
        r = run_gate(Path(os.environ["OTGW_STATIC_RAM_ELF"]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
