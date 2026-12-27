#!/usr/bin/env python3
"""TASK-3254: SAT publishes where its outside temperature came from: retained topic sat/outside_src, values
sensor / weather / none (read-only display field, next to sat/room_temp_source of TASK-3015).

REAL CODE: the sat_loop harness (tests/sat_loop_build.py) compiles the real SATcontrol.ino whole, so satResolveOutsideTemp(),
satControlLoop() and the real satPublishMQTT() run. STUBBED here (text patch of the assembled program, src/ is never written):
the string publish helper prints "PUB <topic> <retained> <value>" instead of counting; MQTT is marked connected; the driver
gets the commands `stale`, `ext` and `ot27` that choose which source delivers the outside temperature. The mapping code is
not re-implemented. Not modelled: the broker, the outbox, the REST snapshot (it calls the same name function right after the
same resolve; the source check below pins that).

Cases (run 150 s after boot):
  weather  - only the weather fetch delivers: "weather"
  external - an external push (MQTT/REST) delivers: "sensor"
  ot27     - OpenTherm MsgID 27 delivers: "sensor"
  mapping  - every letter of the resolver (S E O W R N) maps to sensor / weather / none (the real function, compiled alone)
  lost     - the source is lost for more than an hour: SAT is held back, the run-time topic keeps its last value (like sat/outside_temp)
Source checks: /api/v2/sat/status carries outside_src next to outside_temp, taken right after the resolve; the topic is retained.
Red on the code before TASK-3254 (no sat/outside_src topic, no REST field), green with it. Run: python tests/test_sat_outside_src_3254.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402

SAT_INO = HERE.parent / "src" / "OTGW-firmware" / "SATcontrol.ino"
_TMP = tempfile.TemporaryDirectory()
_CACHE = {}


def patched_program():
    d = B.rd(HERE / "sat_loop_driver.inc")
    old = "static void weather() {"
    assert d.count(old) == 1
    d = d.replace(old, "static bool g_stale = false, g_ext = false, g_ot27 = false;\n"
                       "static void weather() {\n"
                       "  if (g_ext) { state.sat.bExternalOutdoorValid = true; state.sat.fExternalOutdoor = 6.0f; state.sat.iExternalOutdoorLastMs = g_ms ? g_ms : 1; }\n"
                       "  if (g_ot27) { OTcurrentSystemState.Toutside = 7.0f; state.otBus.iToutsideBoilerMs = g_ms ? g_ms : 1; }\n"
                       "  if (g_stale) { state.sat.weather.bValid = false; return; }", 1)
    old = '    else return 2;'
    assert d.count(old) == 1
    d = d.replace(old, '    else if (!strcmp(cmd, "stale")) g_stale = atoi(a) != 0;\n'
                       '    else if (!strcmp(cmd, "ext")) g_ext = atoi(a) != 0;\n'
                       '    else if (!strcmp(cmd, "ot27")) g_ot27 = atoi(a) != 0;\n' + old)
    old = "  initSAT();\n"
    assert d.count(old) == 1
    d = d.replace(old, "  settings.mqtt.bEnable = true; state.mqtt.bConnected = true;\n" + old)
    src = B.assemble(driver=d)
    sig = "const __FlashStringHelper*, const char*, SATShadowS&, bool"
    m = re.search(r"\b(?:static|inline) bool publishIfChangedS\(" + re.escape(sig) + r"\) \{ g_mqttPublishes\+\+; return false; \}", src)
    assert m, "string publish stub not found"
    text = m.group(0)
    new = text.replace("(" + sig + ")", "(const __FlashStringHelper* t_, const char* v_, SATShadowS&, bool r_)", 1).replace(
        "g_mqttPublishes++;", 'g_mqttPublishes++; printf("PUB %s %d %s' + chr(92) + 'n", (const char*)t_, (int)r_, v_);', 1)
    assert new != text
    return src.replace(text, new, 1)


def exe():
    if "x" in _CACHE:
        return _CACHE["x"]
    d = Path(_TMP.name)
    (d / "t.cpp").write_text(patched_program(), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler found")
    if rc != 0:
        raise RuntimeError("host compile failed:\n%s" % out[-3000:])
    _CACHE["x"] = d / "t.exe"
    return _CACHE["x"]


def last_src(script):
    """(retained, value) of the last sat/outside_src publish, or None when the topic never goes out."""
    out = subprocess.run([str(exe())], input="\n".join(script) + "\n", capture_output=True, text=True, check=True).stdout
    rows = [l.split() for l in out.splitlines() if l.startswith("PUB sat/outside_src ")]
    return (int(rows[-1][2]), rows[-1][3]) if rows else None


class OutsideSrc(unittest.TestCase):
    def expect(self, script, value):
        got = last_src(script)
        self.assertIsNotNone(got, "sat/outside_src was never published")
        self.assertEqual(got, (1, value), "retained=1 and the source name")

    def test_weather(self):
        self.expect(["run 150000", "snap end"], "weather")

    def test_external_push_is_sensor(self):
        self.expect(["ext 1", "run 150000", "snap end"], "sensor")

    def test_ot27_is_sensor(self):
        self.expect(["ot27 1", "run 150000", "snap end"], "sensor")

    def test_mapping_of_every_resolver_letter(self):   # the real satOutsideSourceName(), cut out of SATcontrol.ino, for each letter
        NL, CR = chr(10), chr(13)
        src = SAT_INO.read_text(encoding="utf-8").replace(CR + NL, NL)
        a = src.index("static const char* satOutsideSourceName()")
        fn = src[a:src.index(NL + "}" + NL, a) + 3]
        main = ("int main() { for (const char* c = " + chr(34) + "SEOWRN" + chr(34) + "; *c; c++) { _sat_outsideSrc = *c; printf(" +
                chr(34) + "%c %s" + chr(92) + "n" + chr(34) + ", *c, satOutsideSourceName()); } }")
        prog = "#include <cstdio>" + NL + "static char _sat_outsideSrc = " + chr(39) + "N" + chr(39) + ";" + NL + fn + main + NL
        d = Path(_TMP.name)
        (d / "m.cpp").write_text(prog, encoding="utf-8")
        rc, out = B.cl_compile(d / "m.cpp", d / "m.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler found")
        self.assertEqual(rc, 0, out[-2000:])
        got = dict(l.split() for l in subprocess.run([str(d / "m.exe")], capture_output=True, text=True, check=True).stdout.splitlines())
        self.assertEqual(got, {"S": "sensor", "E": "sensor", "O": "sensor", "W": "weather", "R": "none", "N": "none"})

    def test_lost_source_stops_the_run_time_topic(self):   # documented limit: held back, the retained topic keeps its last value like sat/outside_temp
        self.expect(["run 100000", "stale 1", "run 4000000", "snap end"], "weather")


class SourceChecks(unittest.TestCase):
    def test_rest_field_next_to_outside_temp(self):
        s = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn('je.field(F("outside_src")', s, "REST /api/v2/sat/status has no outside_src field")
        i, j = s.index('je.field(F("outside_temp")'), s.index('je.field(F("outside_src")')
        self.assertLess(i, j)
        self.assertLess(j - i, 200, "outside_src is not next to outside_temp")
        a = s.index("const bool outsideHave = satResolveOutsideTemp(&snap->outsideTemp")
        b = s.index("snap->outsideSrc", a)
        self.assertLess(b - a, 400, "the name is not taken right after the resolve it describes")


if __name__ == "__main__":
    unittest.main(verbosity=2)
