#!/usr/bin/env python3
"""TASK-3129: the static sat/* settings echo (sat/zone_count, sat/weather_lat, sat/weather_lon, ...) is published while SAT is held back
by the outside-temperature gate or the boiler-link gate, and ONLY the settings echo: no run-time topic (setpoint, PID, flame ...) goes out.

REAL CODE: the sat_loop harness (tests/sat_loop_build.py) compiles the real SATcontrol.ino, SATcycles.ino and SATpid.ino whole, so
satControlLoop() with its gates and the real satPublishMQTT() run. STUBBED here (text patch of the assembled program, src/ is never
written): the publish helpers print "PUB <topic>" instead of counting; MQTT is marked enabled and connected; the driver gets a command
`stale 1` (the outside temperature stops being refreshed, so the restart gate holds) next to the existing `link 0` (no boiler reply).
The gate and publish code are not re-implemented. Not modelled: the broker, the outbox, the connect-pace window, the heartbeat timing.

Cases (run 150 s after boot, the 60 s boot silence included):
  healthy   - control reaches the tick: zone_count and weather_lat go out (the good case: shows the recorder sees a publish at all)
  stale     - outside temperature never arrives: the restart gate holds SAT back
  linkdown  - no boiler reply: the OT-link gate holds SAT back
Run: python tests/test_sat_static_echo_3129.py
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

_TMP = tempfile.TemporaryDirectory()
_CACHE = {}
TOPICS = ("sat/zone_count", "sat/weather_lat", "sat/weather_lon", "sat/valve_offset", "sat/min_pressure")


def patched_program(overrides=None):
    d = B.rd(HERE / "sat_loop_driver.inc")
    # the outside temperature can stop arriving
    old = "static void weather() {"
    assert d.count(old) == 1
    d = d.replace(old, "static bool g_stale = false;\nstatic void weather() {\n  if (g_stale) { state.sat.weather.bValid = false; return; }", 1)
    old = '    else return 2;'
    assert d.count(old) == 1
    d = d.replace(old, '    else if (!strcmp(cmd, "stale")) g_stale = atoi(a) != 0;\n'
                       '    else if (!strcmp(cmd, "rearm")) satEchoRearm();\n'
                       '    else if (!strcmp(cmd, "epoch")) g_satShadowEpoch++;\n' + old)
    old = "  initSAT();\n"
    assert d.count(old) == 1
    d = d.replace(old, "  settings.mqtt.bEnable = true; state.mqtt.bConnected = true;\n" + old)
    src = B.assemble(driver=d, overrides=overrides)
    # the publish stubs print the topic (the harness only counted)
    n = 0
    BS = chr(92)
    # (signature of the stub, the same with named parameters, the value expression): the stub prints "PUB <topic> <retained> <value>"
    for sig, named, val in (
            ("const __FlashStringHelper*, float, SATShadowF&, float, uint8_t, bool", "const __FlashStringHelper* t_, float v_, SATShadowF&, float, uint8_t, bool r_", "(double)v_"),
            ("const __FlashStringHelper*, int32_t, SATShadowI&, bool", "const __FlashStringHelper* t_, int32_t v_, SATShadowI&, bool r_", "(double)v_"),
            ("const __FlashStringHelper*, bool, SATShadowB&, bool", "const __FlashStringHelper* t_, bool v_, SATShadowB&, bool r_", "(double)v_"),
            ("const __FlashStringHelper*, const char*, SATShadowS&, bool", "const __FlashStringHelper* t_, const char*, SATShadowS&, bool r_", "0.0"),
            ("const __FlashStringHelper*, bool, SATShadowB&, const char*, const char*, bool",
             "const __FlashStringHelper* t_, bool v_, SATShadowB&, const char*, const char*, bool r_", "(double)v_")):
        m = re.search(r"static bool publishIfChanged\w+\(" + re.escape(sig) + r"\) \{ g_mqttPublishes\+\+; return false; \}", src)
        assert m, sig
        text = m.group(0)
        new = text.replace("(" + sig + ")", "(" + named + ")", 1).replace(
            "g_mqttPublishes++;", 'g_mqttPublishes++; printf("PUB %s %d %g' + BS + 'n", (const char*)t_, (int)r_, ' + val + ');', 1)
        assert new != text
        src = src.replace(text, new, 1)
        n += 1
    assert n == 5
    j = "static bool publishJsonAttrIfChanged(const __FlashStringHelper*, const char*, uint32_t&, bool, bool) { g_mqttPublishes++; return false; }"
    assert src.count(j) == 1
    src = src.replace(j, "static bool publishJsonAttrIfChanged(const __FlashStringHelper* t_, const char*, uint32_t&, bool, bool r_) { g_mqttPublishes++; printf(" + chr(34) + "PUB %s %d 0" + chr(92) + "n" + chr(34) + ", (const char*)t_, (int)r_); return false; }", 1)
    return src


def build(name="base", overrides=None):
    if name in _CACHE:
        return _CACHE[name]
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(patched_program(overrides), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler found")
    if rc != 0:
        raise RuntimeError("host compile failed for %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


def pubs(exe, script):
    """Topics in publish order, and {topic: (retained, value)} of the first publish of each topic."""
    out = subprocess.run([str(exe)], input=("\n").join(script) + "\n", capture_output=True, text=True, check=True).stdout
    rows = [l.split() for l in out.splitlines() if l.startswith("PUB ")]
    first = {}
    for r in rows:
        first.setdefault(r[1], (int(r[2]), float(r[3])))
    return [r[1] for r in rows], out, first


# Topics whose value comes from the control loop (setpoint, PID, flame, room, cycles, pressure, power ...). While SAT is held back they carry
# zeros and defaults, so the static-only pass must not publish them.
RUNTIME = ("sat/setpoint", "sat/heating_curve", "sat/pid_output", "sat/target", "sat/error", "sat/pid_p", "sat/boiler_status", "sat/cycle_class",
           "sat/pwm_duty", "sat/4h_cycles", "sat/room_temp", "sat/outside_temp", "sat/outside_src", "sat/kp", "sat/flame_status", "sat/valves_open", "sat/window_open",
           "sat/pressure", "sat/current_modulation", "sat/power", "sat/energy_total", "sat/pwm_state", "sat/modulation_state", "sat/requested_setpoint",
           "sat/max_setpoint", "sat/setpoint_sync", "sat/pid_attributes", "sat/cycle_attributes", "sat/climate_attributes")


class StaticEcho(unittest.TestCase):
    def test_healthy_publishes(self):          # the good case: the recorder sees the static block and the run-time topics at all
        p, out, first = pubs(build(), ["run 150000", "snap end"])
        for t in ("sat/zone_count", "sat/weather_lat"):
            self.assertTrue(t in p, "healthy control published no %s (recorder or setup broken)" % t)
        missing = [t for t in RUNTIME if t not in p]
        self.assertFalse(missing, "healthy control published no run-time topic %s: the RUNTIME list or the recorder is wrong" % missing)

    def gated(self, script, label):
        p, out, healthy = pubs(build(), ["run 150000", "snap end"])
        p, out, first = pubs(build(), script)
        self.assertIn("bActive=0", out)        # the gate really held SAT back
        for t in TOPICS:
            self.assertTrue(t in p, "%s: no %s publish in 150 s (%d publishes, %d distinct topics)" % (label, t, len(p), len(set(p))))
        self.assertEqual(p.count("sat/zone_count"), 1, "the echo is one-shot, not periodic")
        leaked = sorted(t for t in RUNTIME if t in p)
        self.assertFalse(leaked, "%s: run-time topics published while SAT is held back: %s" % (label, leaked))
        for t, (ret, val) in first.items():    # every gated topic is a retained settings echo with the same value the control tick publishes
            self.assertEqual(ret, 1, "%s: %s published without the retain flag" % (label, t))
            self.assertIn(t, healthy, "%s: %s is not a topic of the normal pass" % (label, t))
            self.assertAlmostEqual(val, healthy[t][1], places=4, msg="%s: %s value differs from the control tick's" % (label, t))
        return first

    def test_outside_stale_publishes(self):    # AC1: red on the old code (0 publishes), green with the fix
        first = self.gated(["stale 1", "run 150000", "snap end"], "outside temperature stale")
        self.assertGreaterEqual(len(first), 40, "the static block is the settings echo, tens of topics")

    def test_link_down_publishes(self):
        self.gated(["link 0", "run 150000", "snap end"], "boiler link down")

    def test_rearm_and_epoch(self):            # a SAT setting change and a broker republish request each give one more echo, nothing periodic
        p, out, first = pubs(build(), ["stale 1", "run 100000", "rearm", "run 200000", "epoch", "run 300000", "snap end"])
        self.assertEqual(p.count("sat/zone_count"), 3, "boot echo + one after a setting change + one after the republish request")
        self.assertFalse([t for t in RUNTIME if t in p], "run-time topics published while SAT is held back")


if __name__ == "__main__":
    unittest.main(verbosity=2)
