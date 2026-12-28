#!/usr/bin/env python3
"""TASK-3534.1 H7 (ADR-355 prototype): the RMT OpenTherm TX path is chosen per board profile and is OFF by default.

STRUCTURE evidence (the source text is read, not compiled or run): BOARD_CAP_OT_TX_RMT is set on the otgw32 profile and the fixed OTGW32
build only, never on the Classic or DIYLESS profiles; every otMaster/otSlave begin in OTDirect.ino is followed by the capability-gated
helper; no platformio.ini env turns OPENTHERM_TX_RMT on. NOT proven here: that the firmware compiles with the flag (no build until the
coordinator gives the slot) or what the pad does.
Red/green: OTGW_BOARDS_H and OTGW_OTD_INO point at mutated copies of the sources.
Run: python tests/test_board_cap_ot_tx_rmt.py
"""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARDS = Path(os.environ.get("OTGW_BOARDS_H", ROOT / "src" / "libraries" / "Platform" / "src" / "boards.h"))
OTD = Path(os.environ.get("OTGW_OTD_INO", ROOT / "src" / "OTGW-firmware" / "OTDirect.ino"))
PIO = ROOT / "platformio.ini"


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def profile_caps(src):
    """slug -> text of the caps line of each row in kBoardProfiles."""
    body = src[src.index("kBoardProfiles[BOARD_PROFILE_COUNT] = {"):]
    body = body[:body.index("\n  };")]
    rows = re.split(r'\n    \{ "', "\n" + body)[1:]
    out = {}
    for row in rows:
        slug = row.split('"', 1)[0]
        caps = [ln for ln in row.splitlines() if "BOARD_CAP_" in ln and "PIN_" not in ln.split("BOARD_CAP_")[0]]
        out[slug] = " ".join(caps)
    return out


class BoardCapOtTxRmt(unittest.TestCase):
    def test_define_exists_and_is_unique_bit(self):
        src = read(BOARDS)
        bits = re.findall(r"#define (BOARD_CAP_\w+)\s+(0x[0-9A-Fa-f]+)", src)
        names = dict(bits)
        self.assertIn("BOARD_CAP_OT_TX_RMT", names)
        self.assertEqual(len(set(names.values())), len(names), "two capabilities share a bit")

    def test_only_otgw32_profile_has_it(self):
        caps = profile_caps(read(BOARDS))
        self.assertEqual(set(caps), {"otgw32", "otgw-original", "diyless-s3mini"} | (set(caps) - {"otgw32", "otgw-original", "diyless-s3mini"}))
        self.assertIn("BOARD_CAP_OT_TX_RMT", caps["otgw32"])
        for slug, c in caps.items():
            if slug != "otgw32":
                self.assertNotIn("BOARD_CAP_OT_TX_RMT", c, f"profile {slug} must stay on the GPTimer path")
        self.assertIn("diyless-s3mini", caps)

    def test_fixed_builds(self):
        fixed = re.findall(r"#define BOARD_FIXED_CAPS\s+\(([^)]*)\)", read(BOARDS))
        with_rmt = [f for f in fixed if "BOARD_CAP_OT_TX_RMT" in f]
        self.assertEqual(len(with_rmt), 1)
        self.assertIn("BOARD_CAP_W5500", with_rmt[0])           # the fixed OTGW32 build
        for f in fixed:
            if "BOARD_CAP_PIC" in f:
                self.assertNotIn("BOARD_CAP_OT_TX_RMT", f)

    def test_every_begin_is_followed_by_the_gated_helper(self):
        src = read(OTD)
        lines = src.splitlines()
        begins = [i for i, ln in enumerate(lines) if re.match(r"\s*otMaster\.begin\(masterISR\);", ln) or re.match(r"\s*otSlave\.begin\(slaveISR, handleSlaveRequest\);", ln)]
        self.assertGreaterEqual(len(begins), 7)
        for i in begins:
            who = "otMaster" if "otMaster" in lines[i] else "otSlave"
            self.assertIn(f"otdEnableRmtTx({who});", lines[i + 1], f"line {i + 1}: begin without the RMT helper")
        helper = src[src.index("static inline void otdEnableRmtTx("):]
        helper = helper[:helper.index("\n}\n")]
        self.assertIn("#if defined(OPENTHERM_TX_RMT)", helper)
        self.assertIn("boardProfileHas(comboActivePinMap(), BOARD_CAP_OT_TX_RMT)", helper)

    def test_flag_is_set_for_the_combo_env_only(self):
        """The flag compiles the RMT transmitter in; it changes the layout of the OpenTherm object, so the sketch and the
        library must both see it: it is a build flag of the env, never a #define in a source file."""
        pio = read(PIO)
        envs = re.split(r"(?m)^\[env:", pio)
        with_flag = [e.split("]")[0] for e in envs[1:] if re.search(r"(?m)^\s*-DOPENTHERM_TX_RMT\s*$", e)]
        self.assertEqual(with_flag, ["esp32-combo"])
        self.assertEqual(len(re.findall(r"(?m)^\s*-DOPENTHERM_TX_RMT\s*$", pio)), 1)
        for f in (OTD, BOARDS):
            self.assertIsNone(re.search(r"#\s*define\s+OPENTHERM_TX_RMT\b", read(f)))

    def test_transmitter_state_is_visible(self):
        """ADR-355 Must 6: which transmitter is in use and the RMT counters are on the debug endpoint and in the telnet dump."""
        src = read(OTD)
        for getter in ("rmtTxActive()", "rmtTxFramesDone()", "rmtTxAllocFailures()", "rmtTxTransmitFailures()",
                       "rmtTxStallAborts()", "rmtTxLatePadSwitches()", "rmtTxRecoverFailures()"):
            self.assertGreaterEqual(src.count("ot." + getter), 2, getter)
        self.assertIn('je.beginObject(F("tx"));', src)
        self.assertIn('PSTR("ot_tx: %s tx=%s', src)
        # a change of transmitter at run time is logged once, from the loop
        self.assertIn("left the RMT transmitter", src)
        self.assertEqual(src.count("otdRmtTxWatch();"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
