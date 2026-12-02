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
CASES = ["SPLIT_SSID", "SPLIT_IP", "BYTES_KEPT", "NEWLINE", "NO_DELIMITER", "DELIMITER_LAST", "FLUSH_ALL", "LOST_LINE_NO_HALF", "LOST_LINE_NEXT_OK", "LOST_LINE_STAYS_DROPPED"]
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


LOST_WRITE_MUTANT = ("    len = teeKeepPoint(buf, len);\n    dropping = true;", "    // mutant: a lost write changes nothing, the bytes after it are recorded")


DEVICE = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")


def _body(src, sig):
    i = src.index(sig)
    return src[i:src.index("\n}\n", i)]


class DeviceWiring(unittest.TestCase):
    """The device side of the second read (M5): one lock wait per write, and a lost write drops the rest of its line."""

    def test_one_lock_per_write_and_a_lost_write_marks_the_line(self):
        body = _body(DEVICE, "static void remoteTelemetryTeeBytes(")
        self.assertEqual(body.count("platformMutexLock("), 1)
        self.assertIn("recLostPending = true", body)
        self.assertIn("recTee.loseLine()", body)
        for sig in ("size_t RemoteTelemetryTee::write(const uint8_t *buf, size_t size) {", "size_t RemoteTelemetryRecOnly::write(const uint8_t *buf, size_t size) {"):
            w = _body(DEVICE, sig)
            self.assertIn("remoteTelemetryTeeBytes(buf, size)", w, sig)
            self.assertNotIn("for (", w, sig)                              # no lock per byte

    def test_the_old_per_byte_lock_is_caught(self):
        old = DEVICE.replace("remoteTelemetryTeeBytes(buf, size);\n  return size;\n}\n\nRemoteTelemetryRecOnly", "for (size_t i = 0; i < size; i++) remoteTelemetryTeeBytes(buf + i, 1);\n  return size;\n}\n\nRemoteTelemetryRecOnly", 1)
        self.assertNotEqual(old, DEVICE, "the mutation point moved")
        self.assertIn("for (", _body(old, "size_t RemoteTelemetryTee::write(const uint8_t *buf, size_t size) {"))

    def test_a_failed_flush_lock_also_marks_the_line(self):
        self.assertIn("recLostPending = true", _body(DEVICE, "void remoteTelemetryTeeFlush() {"))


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

    def test_a_lost_write_that_keeps_recording_the_line_leaks_half_the_ssid(self):
        src = HEADER.read_text(encoding="utf-8")
        self.assertIn(LOST_WRITE_MUTANT[0], src, "the mutation point moved: update LOST_WRITE_MUTANT")
        inc = Path(tempfile.mkdtemp(prefix="rtel_tee_lost_"))
        (inc / "RemoteTelemetryTee.h").write_text(src.replace(*LOST_WRITE_MUTANT), encoding="utf-8")
        res = build_and_run([inc])
        leaked = {n for n in CASES if res.get(n, ("?",))[0] == "FAIL"}
        self.assertEqual(leaked, {"LOST_LINE_NO_HALF", "LOST_LINE_NEXT_OK", "LOST_LINE_STAYS_DROPPED"} & leaked, res)
        self.assertIn("LOST_LINE_NO_HALF", leaked, res)

    def test_a_flushall_that_ends_the_dropped_line_leaks_the_rest_of_it(self):
        # security review of d0ba28fa2: flushAll() (a new debug call) must not clear `dropping`; only a newline ends the dropped line
        src = HEADER.read_text(encoding="utf-8")
        self.assertEqual(src.count("    if (!len) return;"), 1, "the mutation point moved")
        inc = Path(tempfile.mkdtemp(prefix="rtel_tee_flush_"))
        (inc / "RemoteTelemetryTee.h").write_text(src.replace("    if (!len) return;", "    dropping = false;\n    if (!len) return;"), encoding="utf-8")
        res = build_and_run([inc])
        leaked = {n for n in CASES if res.get(n, ("?",))[0] == "FAIL"}
        self.assertEqual(leaked, {"LOST_LINE_STAYS_DROPPED"}, res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
