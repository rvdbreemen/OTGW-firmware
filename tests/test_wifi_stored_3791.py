#!/usr/bin/env python3
"""TASK-3791: device info says whether a WiFi network is stored, and that is true without a restart too.

REAL code on the model of test_net_switch_model.py: startWiFi(), resetWiFiSettings(), loopWifiPortal(), closeWifiPortal(),
wifiRadioOff(), loopWifi(), loopEthernet(). Added here: a network that is typed on the setup page and cannot be joined. The
core stores it before it connects (arduino-esp32 3.3.5: esp_wifi_set_config() in STA.cpp; flash or RAM is chosen once, when the
driver starts, WiFiGeneric.cpp:292), and WiFiManager then leaves its page open.

On code without wifiNetworkStored() the program reads the flag itself, so a wrong flag is a failed check and not a compile error.
NOT proven here: the order of storing and connecting inside the closed WiFi driver, and the start on a cable (TASK-3339,
test_boot_wire_first_3339.py).
Run: python tests/test_wifi_stored_3791.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_net_switch_model as m  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

REST = m.source("OTGW_REST_INO", "restAPI.ino")
JOINED = "stored=0 router=1 boot=1 run=20 save=1 run=20 show=end"
TYPED = "stored=0 router=0 boot=1 run=3 cable=1 run=60 cable=0 run=20 typed=1 run=5 cable=1 run=60 show=end"


def program(net=None):
    p = m.program()
    if net:
        for old, new in net:
            p = m.one(p, old, new)
    p = m.one(p, "static bool g_userExit = false, g_userSave = false;", "static bool g_userExit = false, g_userSave = false, g_userTyped = false;")
    p = m.one(p, "    if (g_userSave) {", "    if (g_userTyped) { g_userTyped = false; g_saved = true; return false; }   // stored, not joined, the page stays\n    if (g_userSave) {")
    p = m.one(p, '    else if (!strcmp(k, "save")) g_userSave = true;', '    else if (!strcmp(k, "save")) g_userSave = true;\n    else if (!strcmp(k, "typed")) g_userTyped = true;')
    known = "wifiNetworkStored()" if "wifiNetworkStored()" in p else "wifiCredsStored"
    p = m.one(p, "logs=%u|keptdns=%u\\n", "logs=%u|keptdns=%u|known=%d\\n")
    return m.one(p, "g_logSamples, g_keptDns);", "g_logSamples, g_keptDns, (int)" + known + ");")


class Model(unittest.TestCase):
    built = {}

    @classmethod
    def exe(cls, name="real", net=None):
        if name not in Model.built:
            if "dir" not in Model.built:
                Model.built["dir"] = tempfile.TemporaryDirectory()
            d = Path(Model.built["dir"].name)
            cpp = d / (name + ".cpp")
            cpp.write_text(program(net), encoding="utf-8")
            Model.built[name] = compile_cpp(cpp, d / (name + (".exe" if os.name == "nt" else "")))
        if Model.built[name] is None:
            raise unittest.SkipTest("no host C++ compiler")
        return Model.built[name]

    def end(self, steps, exe=None):
        r = subprocess.run([str(exe or self.exe()), *steps.split()], capture_output=True, text=True, timeout=60)
        self.out = steps + "\n" + r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, self.out)
        self.assertNotIn("DEAD|", r.stdout, self.out)
        rows = [ln.split("|") for ln in r.stdout.splitlines()]
        self.restarts = [x[2] for x in rows if x[0] == "RESTART"]
        return dict(kv.split("=") for kv in next(x for x in rows if x[0] == "SHOW" and x[1] == "end")[2:])


class Stored(Model):
    def same(self, steps, stored):
        e = self.end(steps)
        self.assertEqual((e["saved"], e["known"]), (stored, stored), "stored in the driver, and what device info says: " + self.out)
        return e

    def test_joined_on_the_setup_page_without_a_restart(self):
        self.assertEqual(self.same("powercut=1 " + JOINED, "1")["net"], "wifi", self.out)
        self.assertEqual(self.restarts, [], self.out)

    def test_typed_but_not_joined_and_the_cable_comes_back(self):
        self.assertEqual(self.same(TYPED, "1")["net"], "cable", self.out)

    def test_after_a_start(self):
        for stored in "01":
            self.same("stored=%s router=1 boot=1 run=20 show=end" % stored, stored)

    def test_on_the_cable(self):
        for stored in "01":
            self.assertEqual(self.same("stored=%s router=1 boot=1 run=20 cable=1 run=60 show=end" % stored, stored)["net"], "cable", self.out)

    def test_cleared_on_the_cable_and_on_wifi(self):
        self.same("stored=1 router=1 boot=1 run=20 cable=1 run=60 resetwifi=1 run=20 show=end", "0")
        self.same("stored=1 router=1 boot=1 run=20 resetwifi=1 run=5 show=end", "0")

    def test_the_page_was_opened_and_nothing_was_typed(self):
        self.same(TYPED.replace("typed=1 ", ""), "0")


class Source(unittest.TestCase):
    def test_the_field_and_the_check_of_the_cable_read_the_same_flag(self):
        self.assertRegex(m.NET, r"(?m)^bool wifiNetworkStored\(\) *\{ *return wifiCredsStored; *\}")
        self.assertIn("ethDeadNextStep(wifiCredsStored,", m.NET)
        self.assertRegex(m.NET, r"ethResetNext\([^;]*wifiCredsStored")

    def test_the_document_has_the_field_once_and_reads_it_once(self):
        self.assertEqual(REST.count('F("wifi_stored")'), 1)
        self.assertRegex(REST, r'je\.field\(F\("wifi_stored"\), *live->wifiStored\);')
        live = REST[REST.index("struct DeviceInfoLive {"):REST.index("// [device-info-live:end]")]
        self.assertRegex(live, r"const bool +wifiStored += wifiNetworkStored\(\);")


class Variants(Model):
    """Each wrong variant must be refused by the case that is about it."""
    READ = "  wifiCredsStored = platformWifiStoredInDriver();   // TASK-3791"

    def judge(self, name, edits, steps, right):
        known = self.end(steps, self.exe(name, edits))["known"]
        self.assertNotEqual(known, right, "%s was not noticed: %s" % (name, self.out))

    def setUp(self):
        self.assertIn(self.READ, m.NET, "the line that this class takes away is not there")

    def line(self):
        return next(ln for ln in m.NET.split("\n") if ln.startswith(self.READ))

    def test_the_page_closes_without_a_new_look(self):
        self.judge("nolook", [(self.line(), "")], "powercut=1 " + JOINED, "1")
        self.judge("nolook", [(self.line(), "")], TYPED, "1")

    def test_the_page_always_means_stored(self):
        self.judge("always", [(self.line(), "  wifiCredsStored = true;")], TYPED.replace("typed=1 ", ""), "0")

    def test_the_board_without_a_restart_closes_the_page_by_hand(self):
        body = m.func(m.NET, "static void loopWifiPortal()")
        i = body.index("if (restartNeedsPowerCut()) {")
        self.assertIn("closeWifiPortal();", body[i:body.index("return;", i)])
        part = body[:body.index("closeWifiPortal();", i) + len("closeWifiPortal();")]
        self.judge("byhand", [(part, part[:-len("closeWifiPortal();")] + "delete s_wifiPortal; s_wifiPortal = nullptr;")],
                   "powercut=1 " + JOINED, "1")

    def test_a_clear_that_forgets_the_flag(self):
        body = m.func(m.NET, "bool resetWiFiSettings(void)")
        ln = next(x for x in body.split("\n") if re.match(r" +wifiCredsStored = false;", x))
        self.judge("clear", [(ln, "")], "stored=1 router=1 boot=1 run=20 cable=1 run=60 resetwifi=1 run=20 show=end", "0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
