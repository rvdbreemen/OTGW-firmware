#!/usr/bin/env python3
"""TASK-3210 (ADR-302 decision 8): HOST evidence that the OT-Direct bridge echo line ("> PR=A"), the ring-full line and the line about a
command that SAT refuses ("CmdQueue: CS=45.5 refused") never enter the remote telemetry recorder, while telnet still shows them. NOT bench
evidence.

What runs, said plainly. The firmware cannot be compiled on the host as a whole (GNU statement expressions in DEBUG_GATED, FreeRTOS, WiFi).
So this test cuts the REAL text of the pieces that decide the question out of the firmware files and compiles them with small stubs around:
  RemoteTelemetryDevice.h  remoteTelemetryMute(), remoteTelemetryMuted(), remoteTelemetryTeeBytes(), RemoteTelemetryTee::write() (x2)
  OTDirect.ino             otDirectBridgeEvent()                                  (the echo line)
  OTGW-Core.ino            the `if (!otdCmdTextPush(...)) {...}` block of sendPICSerial()   (the ring-full line)
  OTDirect.ino             handleOTDirectCommand() up to the setpoint commands, with the refusal while SAT is on
  SATcontrol.ino           satNoteExternalRefused();  OTGW-firmware.h  satBlocksExternalCommand()
  RemoteTelemetryTee.h     rtel::TeeLine, the real line buffer (included, not cut)
The stubs are the FreeRTOS task handle, the lock, the telnet sink, the log buffer and the recorder's chunk sink. NOT run here: the DEBUG macros
and remoteTelemetryPrintf() that OTDebugTf() reaches in the firmware (the harness prints through the tee bytes path; both gates call the same
remoteTelemetryMuted()), and the task switching of the real RTOS. The step that closes this gap is the bench: a command through port 25238 on a
unit with PSRAM and recording on, then a decode of the download.
Red/green: OTGW_DEVICE_H, OTGW_OTDIRECT_INO and OTGW_CORE_INO point at older copies of the files; the old tree (before 5b58c9db8) must show the echo
and the ring-full line IN the recorder, and OTDirect.ino at 35c76280a the refused command.
Run: python tests/test_remote_telemetry_bridge_mute_real.py
"""
import os
import sys
import tempfile
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "remote_telemetry_bridge_mute_real.cpp"
DEVICE = Path(os.environ.get("OTGW_DEVICE_H", FW / "RemoteTelemetryDevice.h"))
OTDIRECT = Path(os.environ.get("OTGW_OTDIRECT_INO", FW / "OTDirect.ino"))
CORE = Path(os.environ.get("OTGW_CORE_INO", FW / "OTGW-Core.ino"))
SATCONTROL = FW / "SATcontrol.ino"
FIRMWARE_H = FW / "OTGW-firmware.h"
HANDLER = "bool handleOTDirectCommand(const char* buf, int len, bool satOwn) {"
HANDLER_END = "  // =====================================================================\n  // Setpoint write commands"


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def block(src, start):
    """The brace-balanced block that opens with the first '{' after `start`."""
    i = src.index(start)
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        depth += (src[k] == "{") - (src[k] == "}")
        if depth == 0:
            return src[i:k + 1]
    raise ValueError("unbalanced block")


def pieces(device, otdirect, core):
    mute = device[device.index("static volatile TaskHandle_t remoteTelemetryMuteTask[2]"):]
    mute = mute[:mute.index("\n}\n", mute.index("static inline bool remoteTelemetryMuted() {")) + 3]
    parts = [mute,
             cut(device, "static void remoteTelemetryTeeBytes(const uint8_t *buf, size_t size) {"),
             cut(device, "size_t RemoteTelemetryTee::write(uint8_t c) {"),
             cut(device, "size_t RemoteTelemetryTee::write(const uint8_t *buf, size_t size) {"),
             cut(otdirect, "static void otDirectBridgeEvent(char prefix, const char* msg, size_t len) {"),
             "static void ringFullSite(const char* buf, int len) {\n" + block(core, "if (!otdCmdTextPush(buf, len, false))") + "\n}\n",
             cut(read(FIRMWARE_H), "inline bool satBlocksExternalCommand(const char* buf, int len) {"),
             cut(read(SATCONTROL), "void satNoteExternalRefused(const char* buf, int len)\n{"),
             otdirect[otdirect.index(HANDLER):otdirect.index(HANDLER_END)] + "  return true;\n}\n"]
    return "\n".join(parts)


def run_harness(device, otdirect, core):
    out = Path(tempfile.mkdtemp(prefix="rtel_mute_real_"))
    (out / "real_pieces.inc").write_text(pieces(device, otdirect, core), encoding="utf-8")
    exe = out / ("mute.exe" if sys.platform.startswith("win") else "mute")
    ok, log = host_cxx_build([CPP], exe, includes=[out, FW], workdir=out)
    if not ok:
        return None, log
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    return rows, p.stdout


class BridgeEchoAndRingFullNotRecorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(read(DEVICE), read(OTDIRECT), read(CORE))
        if cls.rows is None:
            raise unittest.SkipTest("no host C++ compiler or the harness does not build:\n" + cls.log[-1200:])

    def test_the_harness_sees_text_and_the_mute_is_released(self):
        self.assertEqual(self.rows["CONTROL_RECORDED"], "ok", self.log)
        self.assertEqual(self.rows["ECHO_MUTE_RELEASED"], "ok", self.log)
        self.assertEqual(self.rows["RINGFULL_MUTE_RELEASED"], "ok", self.log)

    def test_the_bridge_echo_line_is_on_telnet_and_not_in_the_recorder(self):
        self.assertEqual(self.rows["ECHO_TELNET"], "ok", self.log)
        self.assertEqual(self.rows["ECHO_NOT_RECORDED"], "ok", self.log)

    def test_the_ring_full_line_of_a_bridge_command_is_on_telnet_and_not_in_the_recorder(self):
        self.assertEqual(self.rows["RINGFULL_BRIDGE_TELNET"], "ok", self.log)
        self.assertEqual(self.rows["RINGFULL_BRIDGE_NOT_RECORDED"], "ok", self.log)

    def test_the_ring_full_line_of_another_command_stays_recorded(self):
        self.assertEqual(self.rows["RINGFULL_NONBRIDGE_RECORDED"], "ok", self.log)

    def test_a_bridge_command_refused_by_sat_is_on_telnet_and_not_in_the_recorder(self):
        self.assertEqual(self.rows["REFUSED_BRIDGE_REFUSED"], "ok", self.log)
        self.assertEqual(self.rows["REFUSED_BRIDGE_TELNET"], "ok", self.log)
        self.assertEqual(self.rows["REFUSED_BRIDGE_NOT_RECORDED"], "ok", self.log)
        self.assertEqual(self.rows["REFUSED_MUTE_RELEASED"], "ok", self.log)

    def test_a_rest_or_mqtt_command_refused_by_sat_stays_recorded(self):
        self.assertEqual(self.rows["REFUSED_NONBRIDGE_RECORDED"], "ok", self.log)

    def test_the_mute_belongs_to_the_muted_task_only(self):
        self.assertEqual(self.rows["MUTE_IS_PER_TASK"], "ok", self.log)
        self.assertEqual(self.rows["MUTE_HOLDS_ON_LOOP_TASK"], "ok", self.log)


class Mutants(unittest.TestCase):
    """The harness must go red when a site loses its mute (a copy of the real text, edited)."""

    def go(self, device=None, otdirect=None, core=None):
        rows, log = run_harness(device or read(DEVICE), otdirect or read(OTDIRECT), core or read(CORE))
        if rows is None:
            self.skipTest("no host C++ compiler")
        return rows

    def test_echo_without_its_mute_reaches_the_recorder(self):
        ot = read(OTDIRECT)
        i = ot.index("static void otDirectBridgeEvent(")
        bad = ot[:i] + ot[i:].replace("remoteTelemetryMute(true);", "", 1)
        self.assertNotEqual(self.go(otdirect=bad)["ECHO_NOT_RECORDED"], "ok")

    def test_ring_full_without_its_mute_reaches_the_recorder(self):
        core = read(CORE)
        bad = core.replace("if (otdBridgeLine) remoteTelemetryMute(true);", "", 1)
        self.assertNotEqual(self.go(core=bad)["RINGFULL_BRIDGE_NOT_RECORDED"], "ok")

    def test_an_unguarded_ring_full_mute_would_hide_a_non_bridge_command(self):
        core = read(CORE)
        bad = core.replace("if (otdBridgeLine) remoteTelemetryMute(true);", "remoteTelemetryMute(true);", 1).replace("if (otdBridgeLine) remoteTelemetryMute(false);", "remoteTelemetryMute(false);", 1)
        self.assertNotEqual(self.go(core=bad)["RINGFULL_NONBRIDGE_RECORDED"], "ok")

    def refusal_mutant(self, old, new):
        ot = read(OTDIRECT)
        i = ot.index("satBlocksExternalCommand(buf, len)", ot.index(HANDLER))
        j = ot.index(HANDLER_END)
        self.assertEqual(ot[i:j].count(old), 1)
        return self.go(otdirect=ot[:i] + ot[i:j].replace(old, new) + ot[j:])

    def test_refusal_without_its_mute_reaches_the_recorder(self):
        rows = self.refusal_mutant("if (otdBridgeLine) remoteTelemetryMute(true);", "")
        self.assertNotEqual(rows["REFUSED_BRIDGE_NOT_RECORDED"], "ok")

    def test_an_unguarded_refusal_mute_would_hide_a_rest_or_mqtt_command(self):
        rows = self.refusal_mutant("if (otdBridgeLine) remoteTelemetryMute(true);", "remoteTelemetryMute(true);")
        self.assertNotEqual(rows["REFUSED_NONBRIDGE_RECORDED"], "ok")

    def test_a_refusal_mute_that_is_never_released_is_caught(self):
        rows = self.refusal_mutant("if (otdBridgeLine) remoteTelemetryMute(false);", "")
        self.assertNotEqual(rows["REFUSED_MUTE_RELEASED"], "ok")

    def test_a_mute_that_is_never_released_is_caught(self):
        ot = read(OTDIRECT)
        i = ot.index("static void otDirectBridgeEvent(")
        bad = ot[:i] + ot[i:].replace("remoteTelemetryMute(false);", "", 1)
        self.assertNotEqual(self.go(otdirect=bad)["ECHO_MUTE_RELEASED"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
