#!/usr/bin/env python3
"""TASK-3534.1 / ADR-355: host test of the OpenTherm library RMT TX path (H1-H6).

HOST evidence only: the REAL OpenTherm.cpp is compiled and driven; Arduino, gptimer, RMT and the GPIO matrix are stubs that encode our
reading of the IDF (see the header of test_opentherm_rmt_tx.cpp). It does not prove edge timing, pad behaviour, polarity or glitches.
Builds twice: flag ON (RMT stubs on the include path) and flag OFF (no RMT header reachable: proves the library needs none).
Red/green: OTGW_OT_LIB_SRC points at another copy of the library src/ folder (an older commit extracted with git show).
Run: python test/host/opentherm_rmt/test_opentherm_rmt_tx.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

LIB_SRC = Path(os.environ.get("OTGW_OT_LIB_SRC", HERE.parents[2] / "src" / "libraries" / "OpenTherm" / "src"))
TEST = HERE / "test_opentherm_rmt_tx.cpp"


def build_and_run(flag_on):
    out = Path(tempfile.mkdtemp(prefix="otrmt_on_" if flag_on else "otrmt_off_"))
    exe = out / ("t.exe" if sys.platform.startswith("win") else "t")
    includes = [HERE / "stubs", LIB_SRC]
    if flag_on:
        includes.insert(1, HERE / "stubs_rmt")
    ok, log = host_cxx_build([TEST, LIB_SRC / "OpenTherm.cpp"], exe, includes=includes,
                            defines=["OPENTHERM_TX_RMT"] if flag_on else [], workdir=out, std="c++20")
    if not ok:
        return False, "BUILD FAILED\n" + log[-4000:]
    r = subprocess.run([str(exe)], capture_output=True, text=True, errors="replace", timeout=60)
    return r.returncode == 0, r.stdout + r.stderr


class OpenThermRmtHost(unittest.TestCase):
    def test_flag_on_h1_to_h6(self):
        ok, log = build_and_run(True)
        print(log)
        self.assertTrue(ok, log[-3000:])

    def test_done_interrupt_path_has_no_flash_calls(self):
        """The decision record's Must 3: the done callback and what it calls use no digitalWrite() and no micros()."""
        src = (LIB_SRC / "OpenTherm.cpp").read_text(encoding="utf-8", errors="replace")
        for name in ("void IRAM_ATTR OpenTherm::handBackPad()", "bool IRAM_ATTR OpenTherm::onRmtTxDone("):
            body = src[src.index(name):]
            body = body[:body.index("\n}\n".replace("\\n", "\n")) if "\r\n}" not in body else body.index("\r\n}")]
            code = "\n".join(ln.split("//")[0] for ln in body.splitlines())
            self.assertNotIn("digitalWrite(", code, name)
            self.assertNotIn("micros(", code, name)
            self.assertNotIn("Serial", code, name)

    def test_flag_off_h5_no_rmt_header(self):
        ok, log = build_and_run(False)
        print(log)
        self.assertTrue(ok, log[-3000:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
