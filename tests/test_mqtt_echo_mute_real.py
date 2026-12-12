#!/usr/bin/env python3
"""TASK-3423 AC2 and TASK-3430 AC8: the two MQTT echo lines of a location command ("Message arrived on topic [..] = [..]" and "MQTT SAT cmd: %s [%s]") reach
telnet and never the remote telemetry recorder, and so does the trace line of the sun elevation command ("SAT: sun elevation set to ...").
HOST evidence, not bench evidence.

What runs, said plainly. MQTTstuff.ino cannot be compiled on the host as a whole (GNU statement expressions in the DEBUG macros, WiFi,
espMqttClient). So this test cuts the REAL text of the pieces that decide the question out of the firmware files and compiles them with small stubs:
  RemoteTelemetryDevice.h  remoteTelemetryMute(), remoteTelemetryMuted(), remoteTelemetryTeeBytes(), RemoteTelemetryTee::write() (x2)
  MQTTstuff.ino            the `if (state.debug.bMQTT) {...}` block of handleMQTTcallback(), and the SAT sub-command branch up to the dispatch
  SATcontrol.ino           satHandleSunElevation() (TASK-3430), its mute pair around the trace line
  RemoteTelemetryTee.h     rtel::TeeLine, the real line buffer (included, not cut)
NOT run here: the DEBUG macros and remoteTelemetryPrintf() (MQTTDebugTf reaches it in the firmware; the harness prints through the tee bytes path,
whose gate is the same remoteTelemetryMuted() call), and the task switching of the real RTOS. The step that closes that gap is the bench
(AC6): an MQTT weather_lat command with a synthetic value, then the downloaded recording holds no such value.
This replaces the stub-only behaviour case of tests/remote_telemetry_location_leak.cpp (architect second read, 2026-12-12: that case was green on the
old code, because it stubbed the mute and compiled none of MQTTstuff.ino).
Red/green: OTGW_MQTT_INO, OTGW_SAT_INO and OTGW_DEVICE_H point at older copies; the old MQTTstuff.ino (before 22017da94) must show the value IN the recorder.
Run: python tests/test_mqtt_echo_mute_real.py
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
CPP = HERE / "mqtt_echo_mute_real.cpp"
DEVICE = Path(os.environ.get("OTGW_DEVICE_H", FW / "RemoteTelemetryDevice.h"))
MQTT = Path(os.environ.get("OTGW_MQTT_INO", FW / "MQTTstuff.ino"))
SAT = Path(os.environ.get("OTGW_SAT_INO", FW / "SATcontrol.ino"))


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def block(src, start, frm=0):
    """The brace-balanced block that opens with the first '{' after `start` (searched from `frm`)."""
    i = src.index(start, frm)
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        depth += (src[k] == "{") - (src[k] == "}")
        if depth == 0:
            return src[i:k + 1]
    raise ValueError("unbalanced block")


def pieces(device, mqtt, sat):
    mute = device[device.index("static volatile TaskHandle_t remoteTelemetryMuteTask[2]"):]
    mute = mute[:mute.index("\n}\n", mute.index("static inline bool remoteTelemetryMuted() {")) + 3]
    cb = mqtt.index("static void handleMQTTcallback(")
    arrival = block(mqtt, "if (state.debug.bMQTT)", cb)
    a = mqtt.index("if (readMQTTTopicToken(topicCursor, satSubCmd, sizeof(satSubCmd))) {")
    a = mqtt.index("{", a) + 1
    b = mqtt.index("// ADR-078 dispatch.", a)
    parts = [mute,
             cut(device, "static void remoteTelemetryTeeBytes(const uint8_t *buf, size_t size) {"),
             cut(device, "size_t RemoteTelemetryTee::write(uint8_t c) {"),
             cut(device, "size_t RemoteTelemetryTee::write(const uint8_t *buf, size_t size) {"),
             "static void arrivalSite(char* topic, byte* payload, unsigned int length) {\n" + arrival + "\n}\n",
             "static void satCmdSite(const char* satSubCmd, const char* msgPayload) {\n" + mqtt[a:b] + "\n}\n",
             cut(sat, "bool satHandleSunElevation(const char* value)")]
    return "\n".join(parts)


def run_harness(device, mqtt, sat):
    out = Path(tempfile.mkdtemp(prefix="mqtt_echo_mute_"))
    (out / "real_pieces.inc").write_text(pieces(device, mqtt, sat), encoding="utf-8")
    exe = out / ("echo.exe" if sys.platform.startswith("win") else "echo")
    ok, log = host_cxx_build([CPP], exe, includes=[out, FW], workdir=out)
    if not ok:
        return None, log
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    return rows, p.stdout


class EchoLinesAreTelnetOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(read(DEVICE), read(MQTT), read(SAT))
        if cls.rows is None:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + cls.log[-1500:])

    def check(self, *names):
        for n in names:
            self.assertEqual(self.rows[n], "ok", "%s: %s\n%s" % (n, self.rows[n], self.log))

    def test_the_harness_sees_text(self):
        self.check("CONTROL_RECORDED")

    def test_the_arrival_line_is_on_telnet_and_not_in_the_recorder(self):
        self.check("ARRIVAL_TELNET_KEEPS_TOPIC_AND_VALUE", "ARRIVAL_VALUE_NOT_RECORDED", "ARRIVAL_LINE_NOT_RECORDED", "ARRIVAL_MUTE_RELEASED")

    def test_the_sat_command_line_is_on_telnet_and_not_in_the_recorder(self):
        self.check("SATCMD_TELNET_KEEPS_COMMAND_AND_VALUE", "SATCMD_VALUE_NOT_RECORDED", "SATCMD_LINE_NOT_RECORDED", "SATCMD_MUTE_RELEASED")

    def test_the_sun_elevation_trace_line_is_on_telnet_and_not_in_the_recorder(self):
        self.check("SUN_HANDLER_RAN", "SUN_TELNET_KEEPS_LINE", "SUN_VALUE_NOT_RECORDED", "SUN_MUTE_RELEASED", "SUN_BAD_VALUE_REJECTED_QUIETLY")

    def test_the_mute_belongs_to_the_loop_task_only(self):
        self.check("OTHER_TASK_STILL_RECORDED")


class Mutants(unittest.TestCase):
    """The real text with a mute removed (a copy, edited) must go red."""

    def go(self, mqtt=None, sat=None):
        rows, log = run_harness(read(DEVICE), mqtt if mqtt is not None else read(MQTT), sat if sat is not None else read(SAT))
        self.assertIsNotNone(rows, log)
        return rows

    def test_arrival_without_its_mute_reaches_the_recorder(self):
        m = read(MQTT)
        i = m.index("static void handleMQTTcallback(")
        bad = m[:i] + m[i:].replace("remoteTelemetryMute(true);", "", 1)
        self.assertNotEqual(bad, m)
        self.assertNotEqual(self.go(bad)["ARRIVAL_VALUE_NOT_RECORDED"], "ok")

    def test_command_line_without_its_mute_reaches_the_recorder(self):
        m = read(MQTT)
        i = m.index("if (readMQTTTopicToken(topicCursor, satSubCmd, sizeof(satSubCmd))) {")
        bad = m[:i] + m[i:].replace("remoteTelemetryMute(true);", "", 1)
        self.assertNotEqual(bad, m)
        self.assertNotEqual(self.go(bad)["SATCMD_VALUE_NOT_RECORDED"], "ok")

    def test_a_mute_that_is_never_released_is_caught(self):
        m = read(MQTT)
        i = m.index("if (readMQTTTopicToken(topicCursor, satSubCmd, sizeof(satSubCmd))) {")
        bad = m[:i] + m[i:].replace("remoteTelemetryMute(false);", "", 1)
        self.assertNotEqual(bad, m)
        self.assertNotEqual(self.go(bad)["SATCMD_MUTE_RELEASED"], "ok")

    def test_sun_trace_without_its_mute_reaches_the_recorder(self):
        s = read(SAT)
        i = s.index("bool satHandleSunElevation(const char* value)")
        bad = s[:i] + s[i:].replace("remoteTelemetryMute(true);", "", 1)
        self.assertTrue(bad != s, "mutation did not change SATcontrol.ino (anchor missing)")
        self.assertNotEqual(self.go(sat=bad)["SUN_VALUE_NOT_RECORDED"], "ok")

    def test_sun_trace_mute_never_released_is_caught(self):
        s = read(SAT)
        i = s.index("bool satHandleSunElevation(const char* value)")
        bad = s[:i] + s[i:].replace("remoteTelemetryMute(false);", "", 1)
        self.assertTrue(bad != s, "mutation did not change SATcontrol.ino (anchor missing)")
        self.assertNotEqual(self.go(sat=bad)["SUN_MUTE_RELEASED"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
