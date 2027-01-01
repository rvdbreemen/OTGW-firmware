#!/usr/bin/env python3
"""TASK-3508: the self-tune step topics on MQTT, with at least one step in the history.

Compiled from the real sources: the satCurveTune blocks of SATcontrol.ino (through tests/test_sat_curve_selftune.py), the publish
block inside satPublishMQTT() that sends sat/curve_tune/steps/*, and SATmqttPublish.h/.cpp. Stubs: the MQTT client (records topic,
payload and the retain flag), the clock, an outbox that is always empty and a pacer that always says yes.

Not covered: the conditions around the block (MQTT connected, SAT enabled, the control tick) and the client itself.

Mutants: the text of the publish block is changed in memory; every mutant must fail the check of the topic it touches.

Run: python tests/test_sat_tune_steps_mqtt_3508.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_curve_selftune as base  # noqa: E402  (STUBS, MAIN, extract(), compile_cpp(): the real tuner blocks)
from test_sat_mqtt_state import strip_includes  # noqa: E402
from test_sat_tune_step_history_3508 import hours  # noqa: E402

TOPIC = "sat/curve_tune/steps/"
BEGIN = "    {   // TASK-3508: step history, diagnostics only. Flat counters on change"
END = "    char topic[56];\n"

# Placed after the tuner blocks. F(x) is plain x in STUBS; the publish helpers have an overload pair, so F() needs its own type.
MQTT_STUBS = r"""
#undef F
class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
static uint32_t g_pubMs = 1000;
static uint32_t millis() { return g_pubMs; }
static uint32_t platformUptimeSeconds() { return g_pubMs / 1000u; }   // TASK-3792: the clock of the repeat times
static char* dtostrf(double v, signed char w, unsigned char p, char* b) { sprintf(b, "%*.*f", w, p, v); return b; }
static uint32_t platformHardwareRandom() { return 12345u; }
uint32_t mqttOutboxDepth() { return 0; }
bool mqttConnectPaceHold() { return false; }
bool sendMQTTData(const char* topic, const char* json, const bool retain) { g_logf("MQTT %d %s %s", (int)retain, topic, json); return true; }
bool sendMQTTData(const __FlashStringHelper* topic, const char* json, const bool retain) {
  return sendMQTTData(reinterpret_cast<const char*>(topic), json, retain); }
"""
MQTT_AFTER = r"""
bool mqttPaceAllows() { return true; }
bool mqttPaceSatEnabled() { return true; }
static void publishPass() {
  SatTuneProgress tp;
  satCurveTuneGetProgress(tp);   // the copy satControlLoop() makes for REST and MQTT
  g_logf("PASS");
"""


def source():
    return base.SAT_INO.read_text(encoding="utf-8")


def publish_block(src):
    """The step part of the self-tune publish block, up to the excluded-hours loop."""
    i = src.index(BEGIN)
    return src[i:src.index(END, i)]


def build(workdir, name, block, tuner=None):
    src_dir = base.SAT_INO.parent
    h, cpp = ((src_dir / f).read_text(encoding="utf-8") for f in ("SATmqttPublish.h", "SATmqttPublish.cpp"))
    anchor = '    else if (!strcmp(tok, "NC"))'
    assert anchor in base.MAIN, "the token list of the shared MAIN changed"
    main = base.MAIN.replace(anchor, '    else if (!strcmp(tok, "PUB")) publishPass();\n'
                                     '    else if (!strncmp(tok, "PMS:", 4)) g_pubMs += (uint32_t)atol(tok + 4);\n' + anchor, 1)
    text = (base.STUBS + (tuner or base.extract(source())) + MQTT_STUBS + strip_includes(h).replace("#pragma once", "") + strip_includes(cpp)
            + MQTT_AFTER + block + "}\n" + main)
    f = Path(workdir) / f"{name}.cpp"
    f.write_text(text, encoding="utf-8")
    return base.compile_cpp(f, Path(workdir) / f"{name}.exe")


# 2 raises, then 3 lowers: count 5, run -3 and sign_flips 1 are three different values, so a swapped source shows.
STEPS = ["E:1765990000"] + hours(3.0, 24) + hours(-3.0, 36)
RING = [[1765990000, 2.0, 2.2], [1765990000, 2.2, 2.4], [1765990000, 2.4, 2.2], [1765990000, 2.2, 2.0], [1765990000, 2.0, 1.8]]


class Topics(unittest.TestCase):
    runs = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.block = publish_block(source())
        cls.exe = build(cls.tmp.name, "real", cls.block)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def passes(self, tokens, exe=None, stored=None):
        """One dict per PUB token: topic (without the common prefix) -> payload. stored = the history file before the start."""
        Topics.runs += 1
        d = Path(self.tmp.name)
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{Topics.runs}.json"), SATTUNE_HIST_FILE=str(d / f"{Topics.runs}.steps.json"))
        if stored is not None:
            Path(env["SATTUNE_HIST_FILE"]).write_text(stored)
        out = subprocess.run([str(exe or self.exe)], input="\n".join(["S"] + tokens), capture_output=True, text=True, check=True,
                             env=env).stdout
        res = []
        for line in out.splitlines():
            if line == "PASS":
                res.append({})
            m = re.match(r"MQTT (\d) (\S+) (.*)$", line)
            if m:
                self.assertEqual(m.group(1), "0", f"{m.group(2)} is not retained (docs/api/MQTT.md)")
                self.assertTrue(m.group(2).startswith(TOPIC), m.group(2))
                res[-1][m.group(2)[len(TOPIC):]] = m.group(3)
        return res

    # one check per topic, used on the real block and on the mutants
    def check_count(self, exe=None):
        self.assertEqual([p.get("count") for p in self.passes(["PUB"] + STEPS + ["PUB"], exe)], ["0", "5"])

    def check_run(self, exe=None):
        self.assertEqual([p.get("run") for p in self.passes(["PUB"] + STEPS + ["PUB"], exe)], ["0", "-3"])

    def check_sign_flips(self, exe=None):
        self.assertEqual([p.get("sign_flips") for p in self.passes(["PUB"] + STEPS + ["PUB"], exe)], ["0", "1"])

    def check_history(self, exe=None):
        first, second = self.passes(["PUB"] + STEPS + ["PUB"], exe)
        self.assertEqual(json.loads(first["history"])["history"], [])
        self.assertIn("history", second, "a step publishes the history text")
        h = json.loads(second["history"])
        self.assertEqual(h["history"], RING, "oldest step first")
        self.assertEqual((h["steps"], h["run"], h["sign_flips"], h["last_sign"]), (5, -3, 1, -1))

    def test_count(self):
        self.check_count()

    def test_run(self):
        self.check_run()

    def test_sign_flips(self):
        self.check_sign_flips()

    def test_history(self):
        self.check_history()

    def test_nothing_goes_out_again_without_a_change(self):
        self.assertEqual(self.passes(STEPS + ["PUB", "PUB"])[1], {})

    def test_heartbeat_repeats_all_values_without_a_change(self):
        first, again = self.passes(STEPS + ["PUB", "PMS:660001", "PUB"])
        self.assertEqual(sorted(first), ["confidence", "count", "history", "run", "sign_flips"])
        self.assertEqual(again, first)

    def test_a_manual_change_sends_run_and_history_only(self):
        second = self.passes(STEPS + ["PUB", "M:1.5", "S", "PUB"])[1]
        self.assertEqual(sorted(second), ["history", "run"])
        self.assertEqual(second["run"], "0")
        self.assertEqual(json.loads(second["history"])["history"], RING, "a manual change is no step")

    def check_restart(self, exe=None):
        """The real load reads the file, then the first publish carries its steps (bench: no boiler, so REST only)."""
        ring = [[1700000001, 1.51, 1.52], [1700000002, 1.52, 1.53], [1700000003, 1.53, 1.54]]
        stored = ('{"v":2,"steps":3,"run":2,"sign_flips":2,"last_sign":1,"band_hours":0,"confidence":0.00,'
                  '"history":[[1700000001,1.51,1.52],[1700000002,1.52,1.53],[1700000003,1.53,1.54]]}')
        first = self.passes(["PUB"], exe, stored=stored)[0]
        self.assertEqual((first.get("count"), first.get("run"), first.get("sign_flips")), ("3", "2", "2"))
        self.assertEqual(json.loads(first.get("history", "{}")).get("history"), ring)

    def test_a_stored_history_is_published_after_a_restart(self):
        self.check_restart()

    def test_restart_check_fails_without_the_load_and_without_the_publish(self):
        load = "if (_sat_tuneHistFor != (settings.sat.bSimulation ? 1 : 0)) satTuneHistLoad();"
        tuner = base.extract(source())
        self.assertEqual(tuner.count(load), 1, "the load call in satCurveTuneService() changed")
        for name, block, code in (("no_load", self.block, tuner.replace(load, "")), ("no_publish", "", tuner)):
            with self.subTest(mutant=name):
                exe = build(self.tmp.name, f"mut_{name}", block, code)
                with self.assertRaises(AssertionError) as caught:
                    self.check_restart(exe)
                print(f"  mutant {name}: red, {str(caught.exception).splitlines()[0][:110]}")

    MUTANTS = (   # topic whose check must fail, text in the block, replacement
        ("count", "(int32_t)tp.hist.steps", "(int32_t)tp.hist.n + 1"),
        ("run", "(int32_t)tp.hist.run", "(int32_t)abs(tp.hist.run)"),
        ("sign_flips", "(int32_t)tp.hist.flips", "(int32_t)tp.hist.lastSign"),
        ("history", "s_ct_hist_hb, histChanged, false", "s_ct_hist_hb, false, false"),
    )

    def test_a_mutant_of_each_topic_fails_its_own_check(self):
        for topic, old, new in self.MUTANTS:
            with self.subTest(mutant=topic):
                self.assertEqual(self.block.count(old), 1, f"mutant text not found once: {old}")
                exe = build(self.tmp.name, f"mut_{topic}", self.block.replace(old, new))
                with self.assertRaises(AssertionError) as caught:
                    getattr(self, f"check_{topic}")(exe)
                print(f"  mutant {topic}: red, {str(caught.exception).splitlines()[0][:110]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
