#!/usr/bin/env python3
"""Flip review M5 (2026-12-02): the debug tee line buffer of RemoteTelemetryDevice.h.

tests/remote_telemetry_tee.cpp compiles the REAL rtel::TeeLine (src/OTGW-firmware/RemoteTelemetryTee.h, the buffer the device feeds under
remoteTelemetryLock) and the REAL scrub (localRecording.h, diagScrubAll). Lines go in byte by byte; every flushed chunk is scrubbed and recorded.

Green: an SSID that starts at byte 252 and an address that starts at byte 254 of a line never reach the record in parts (a full 256-byte buffer
is cut after the last delimiter and the unfinished token is carried to the next chunk), and the carry loses or doubles no byte.
Red on the first version of the tee: a mutant copy of the header flushes a full buffer at its last byte (what the device did before M5);
it must leak the halves of the SSID and of the address, and only that.
Run: python tests/test_remote_telemetry_tee.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
HEADER = FW / "RemoteTelemetryTee.h"
CPP = HERE / "remote_telemetry_tee.cpp"
CASES = ["SPLIT_SSID", "SPLIT_IP", "BYTES_KEPT", "NEWLINE", "NO_DELIMITER", "DELIMITER_LAST", "FLUSH_ALL"]
FIRST_VERSION = ("const size_t cut = teeCutPoint(buf, len);", "const size_t cut = len;   // the first version: flush at the last byte")


def build_and_run(inc_dirs):
    out_dir = Path(tempfile.mkdtemp(prefix="rtel_tee_"))
    exe = out_dir / ("tee.exe" if sys.platform.startswith("win") else "tee")
    ok, log = host_cxx_build([CPP], exe, includes=[*inc_dirs, FW], workdir=out_dir)
    if not ok:
        raise unittest.SkipTest("no host C++ compiler or the harness does not build:\n" + log[-800:])
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    res = {}
    for line in p.stdout.splitlines():
        m = re.match(r"(\w+) (ok|FAIL)(?: (.*))?$", line.strip())
        if m:
            res[m.group(1)] = (m.group(2), m.group(3) or "")
    return res


class TeeBuffer(unittest.TestCase):
    def test_the_real_buffer_keeps_every_token_whole_and_every_byte(self):
        res = build_and_run([])
        self.assertEqual(sorted(res), sorted(CASES), res)
        for name in CASES:
            self.assertEqual(res[name][0], "ok", f"{name}: {res[name][1]}")

    def test_the_first_version_leaks_the_halves_of_the_ssid_and_the_address(self):
        src = HEADER.read_text(encoding="utf-8")
        self.assertIn(FIRST_VERSION[0], src, "the mutation point moved: update FIRST_VERSION")
        inc = Path(tempfile.mkdtemp(prefix="rtel_tee_mut_"))
        (inc / "RemoteTelemetryTee.h").write_text(src.replace(*FIRST_VERSION), encoding="utf-8")
        res = build_and_run([inc])
        leaked = {n for n in CASES if res.get(n, ("?",))[0] == "FAIL"}
        self.assertEqual(leaked, {"SPLIT_SSID", "SPLIT_IP"}, res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
