#!/usr/bin/env python3
"""TASK-3280.1 (U2 of the telemetry text whitelist, ADR-312 condition 3, ADR-326): HOST evidence that text living in RAM reaches the
remote telemetry recording today, and the assertions the whitelist (TASK-3280.2) must satisfy. NOT bench evidence.

What runs, said plainly. The firmware cannot be compiled on the host as a whole (GNU statement expressions in DEBUG_GATED, FreeRTOS, WiFi).
So this test cuts the REAL text of the recorder out of RemoteTelemetryDevice.h, one contiguous piece from remoteTelemetryNowUs() to
remoteTelemetryEvResponse(), and compiles it with small stubs around (tests/remote_telemetry_ram_text_real.cpp):
  real: remoteTelemetryPrintf() with its token and raw branches, the tee (write -> remoteTelemetryTeeBytes -> chunk sink), the text events
        (EvPicCmd, EvOtdCmd, EvResponse), the scrub (localRecording.h), the encoder and the record (RemoteTelemetryCodec.h)
  stub: the recorder lock, the task mute, the telnet sink, the slot queue head, the clock
The fake memory map puts three regions at the addresses the unit uses, so the REAL window check remoteTelemetryInFlash() runs on real
pointers: fake .rodata at 0x3C000000, a PSRAM-like region at 0x3C800000 (inside the 16 MB window, outside the .rodata bounds) and a RAM
region at 0x3FC80000. NOT run here: the DEBUG macros, the PIC and OT-Direct writers (the harness calls the functions they call), the
upload, the task switching. The step that closes this gap is the bench (TASK-3280 U7): one PSRAM buffer address on a unit, a command
through port 25238, a decode of the download.

Two kinds of case. CONTROL_* and SETUP_* hold today and after the whitelist. A *_HANDLED case needs the RAM text absent AND its loss visible
(counted as a lost item, or a literal neighbour of the same line or event still present), so the marker and the counted drop both pass
and a silent drop fails. The gap cases (*_HANDLED) FAIL on the code
before TASK-3280.2: they carry unittest.expectedFailure so that the suite stays green until the whitelist lands; when it lands they turn
into an "unexpected success", which fails the suite until TASK-3280.2 removes the markers (a ratchet, no assertion changes).
The red run is OTGW_RAM_TEXT_STRICT=1: the markers are not applied and the gap cases fail for real.
Red/green on another tree: OTGW_DEVICE_H points at another copy of RemoteTelemetryDevice.h.
Run: python tests/test_remote_telemetry_ram_text_real.py          (suite mode)
     OTGW_RAM_TEXT_STRICT=1 python tests/test_remote_telemetry_ram_text_real.py          (the red run)
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "remote_telemetry_ram_text_real.cpp"
DEVICE = Path(os.environ.get("OTGW_DEVICE_H", FW / "RemoteTelemetryDevice.h"))
STRICT = os.environ.get("OTGW_RAM_TEXT_STRICT") == "1"

START = "static int64_t remoteTelemetryNowUs() {"
END = "void remoteTelemetryEvResponse(const char *text, size_t n) { remoteTelemetryEvText(rtel::EV_RESPONSE, text, n); }\n"

_cache = {}


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def piece(device):
    a = device.index(START)
    b = device.index(END, a) + len(END)
    return device[a:b]


def run_harness(device_path):
    if device_path in _cache:
        return _cache[device_path]
    out = Path(tempfile.mkdtemp(prefix="rtel_ram_text_"))
    (out / "real_pieces.inc").write_text(piece(read(device_path)), encoding="utf-8")
    exe = out / ("ramtext.exe" if sys.platform.startswith("win") else "ramtext")
    ok, log = host_cxx_build([CPP], exe, includes=[out, FW], workdir=out)
    if not ok:
        _cache[device_path] = (None, log)
        return _cache[device_path]
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    if "SETUP_FAIL" in p.stdout:   # the fake memory map could not be placed (a container without that address range)
        _cache[device_path] = (None, "SKIP " + p.stdout.strip())
        return _cache[device_path]
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    _cache[device_path] = (rows, p.stdout + (p.stderr or ""))
    return _cache[device_path]


def gap(fn):
    """A case that fails before TASK-3280.2. Strict mode (the red run) runs it for real."""
    return fn if STRICT else unittest.expectedFailure(fn)


class RamTextInTheRecording(unittest.TestCase):
    rows = None

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(DEVICE)
        if cls.rows is None and cls.log.startswith("SKIP "):
            raise unittest.SkipTest(cls.log[5:])
        if cls.rows is None:
            raise AssertionError("the harness did not build:\n" + cls.log[-3000:])

    def case(self, name):
        self.assertIn(name, self.rows, f"case {name} missing from the harness output:\n{self.log}")
        self.assertTrue(self.rows[name].startswith("ok"), f"{name} FAIL: {self.rows[name]}")

    # ---- the harness is sound: the fake map matches the unit, the scan sees text that must stay --------------------------------------
    def test_setup_the_real_window_check_takes_the_psram_like_range_for_flash(self):
        self.case("SETUP_WINDOW_SEES_PSRAM_AS_FLASH")

    def test_setup_the_psram_like_region_is_outside_the_rodata_bounds(self):
        self.case("SETUP_PSRAM_OUTSIDE_RODATA_BOUNDS")

    def test_setup_the_percent_s_line_takes_the_token_branch(self):
        self.case("SETUP_T1_TAKES_THE_TOKEN_BRANCH")

    def test_control_a_flash_literal_percent_s_argument_is_kept(self):
        self.case("CONTROL_T1_FLASH_LITERAL_ARG_KEPT")

    def test_control_a_flash_literal_tee_segment_is_kept(self):
        self.case("CONTROL_T3_FLASH_LITERAL_SEGMENT_KEPT")

    def test_control_a_valid_pr_answer_is_kept(self):
        self.case("CONTROL_T4_VALID_PR_ANSWER_KEPT")

    def test_control_a_valid_cs_answer_is_kept(self):
        self.case("CONTROL_T4_VALID_CS_ANSWER_KEPT")

    def test_control_a_valid_command_is_kept(self):
        self.case("CONTROL_T4_VALID_COMMAND_KEPT")

    # ---- the gap: RAM text reaches the recording today (TASK-3280.2 closes it) ------------------------------------------------------
    # Each case holds one predicate: the RAM text is absent AND the loss is visible (a lost item counted, or a literal neighbour of the
    # same line or event still there). The marker route and the counted-drop route both pass; a silent drop fails.
    @gap
    def test_t1_a_ram_percent_s_argument_is_handled(self):
        self.case("T1_RAM_STRING_HANDLED")

    @gap
    def test_t1_a_percent_s_in_the_psram_like_range_is_handled(self):
        self.case("T1_PSRAM_RANGE_STRING_HANDLED")

    @gap
    def test_t3_a_ram_tee_segment_is_handled(self):
        self.case("T3_RAM_SEGMENT_HANDLED")

    @gap
    def test_t3_a_tee_segment_in_the_psram_like_range_is_handled(self):
        self.case("T3_PSRAM_RANGE_SEGMENT_HANDLED")

    @gap
    def test_t4_an_invalid_pr_answer_is_handled(self):
        self.case("T4_INVALID_PR_ANSWER_HANDLED")

    @gap
    def test_t4_a_tc_command_with_letters_is_handled(self):
        self.case("T4_TC_COMMAND_WITH_LETTERS_HANDLED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
