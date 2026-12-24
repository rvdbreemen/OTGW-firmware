#!/usr/bin/env python3
"""TASK-3485 AC3 (ADR-363 point 2): a unit without stored WiFi that loses the cable opens the WiFi setup portal.

Runs the real loopEthernet(), switchToEthernet(), switchToWiFi(), startWiFi(), loopWifi() and loopWifiPortal() on the model
of test_net_switch_model.py. Added here: port 80. The portal and our own web server cannot both have it, and the portal says
nothing when its bind fails (NetworkServer.cpp of core 3.3.5): the network is there and the page is not.

The poll is 5 s and needs two checks, so "lost for over 5 s" is seen 5 to 10 s after the cable goes.
NOT proven here: that lwIP frees port 80 at a lost link on a real unit, how long the portal start holds the loop, and the
120 s that port 80 can stay taken after the portal page was used.
Run: python tests/test_wire_lost_opens_portal_3485.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_net_switch_model import one, program  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

ON_CABLE = "stored=0 boot=1 run=3 cable=1 run=60"


def with_port_80():
    p = one(program(), "enum { LISTEN = 1 }; struct FakeWebServer { void end() {} int state() { return 0; } }; static FakeWebServer server;", "")
    p = one(p, "struct WiFiManager {\n  bool active = false, server = false;",
            "#ifndef LISTEN\n#define LISTEN 1\n#endif\n"
            "static bool g_portalHasPort = false;\n"
            "struct WebServerModel { bool up = false; void begin() { if (!g_portalHasPort) up = true; } void end() { up = false; }\n"
            "                        int state() { return up ? LISTEN : 0; } };\n"
            "static WebServerModel server;\n"
            "struct WiFiManager {\n  bool active = false, server = false, serves = false;")
    p = one(p, "  ~WiFiManager() {}", "  ~WiFiManager() { if (serves) g_portalHasPort = false; }")
    p = one(p, "active = true; wifiMode(g_mode | 2); server = true;",
            "active = true; wifiMode(g_mode | 2); server = true; serves = !::server.up; g_portalHasPort = serves;")
    p = one(p, "    server = false; WiFi.softAPdisconnect(false);",
            "    server = false; if (serves) { serves = false; g_portalHasPort = false; } WiFi.softAPdisconnect(false);")
    p = one(p, 'startMDNS("otgw"); regEth', 'startMDNS("otgw"); server.begin(); regEth')
    p = one(p, "  loopWifi(); loopEthernet();\n",   # handleWebserverListener(), every 5 s while a network is up
            "  loopWifi(); loopEthernet();\n  static uint32_t webAt = 0;\n"
            "  if ((uplink() || state.net.bAPFallback) && !server.up && g_ms >= webAt) { server.begin(); webAt = g_ms + 5000; }\n")
    p = one(p, "logs=%u|keptdns=%u\\n", "logs=%u|keptdns=%u|page=%d|web=%d|fallback=%d\\n")
    p = one(p, "g_logSamples, g_keptDns);",
            "g_logSamples, g_keptDns, s_wifiPortal != nullptr && s_wifiPortal->active && s_wifiPortal->serves, server.up, state.net.bAPFallback);")
    return p


class WireLost(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        if WireLost.exe is None:
            WireLost.tmp = tempfile.TemporaryDirectory()
            d = Path(WireLost.tmp.name)
            cpp = d / "wire.cpp"
            cpp.write_text(with_port_80(), encoding="utf-8")
            WireLost.exe = compile_cpp(cpp, d / ("wire.exe" if os.name == "nt" else "wire"))
        if WireLost.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, steps):
        r = subprocess.run([str(WireLost.exe), *steps.split()], capture_output=True, text=True, timeout=60)
        self.out = steps + "\n" + r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, self.out)
        self.assertNotIn("DEAD|", r.stdout, self.out)
        return [ln.split("|") for ln in r.stdout.splitlines()]

    def shown(self, rows, tag):
        row = next((r for r in rows if r[0] == "SHOW" and r[1] == tag), None)
        self.assertIsNotNone(row, self.out)
        return dict(kv.split("=") for kv in row[2:])

    def assertPortalWithPage(self, rows, tag):
        s = self.shown(rows, tag)
        self.assertEqual((s["net"], s["portal_open"], s["ap"], s["stopped"], s["page"], s["fallback"]), ("wifi", "1", "1", "0", "1", "0"),
                         "%s: expected the setup portal with a page, not our own access point: %s" % (tag, self.out))

    def opened_after(self, rows):
        out = [float(r[1]) for r in rows if r[0] == "CABLE" and r[2] == "out"][-1]
        return [float(r[1]) for r in rows if r[0] == "PORTAL" and r[2] == "open"][-1] - out

    def test_the_portal_opens_within_10_seconds_and_answers(self):
        for noportal in (0, 1):   # wifinoportal is about a stored network; without one the portal is the only way in
            rows = self.go("noportal=%d %s cable=0 run=12 show=out" % (noportal, ON_CABLE))
            self.assertPortalWithPage(rows, "out")
            self.assertTrue(5 <= self.opened_after(rows) <= 10.5, "opened after %.1f s: %s" % (self.opened_after(rows), self.out))

    def test_the_portal_stays_open_and_our_own_access_point_never_comes(self):
        self.assertPortalWithPage(self.go(ON_CABLE + " cable=0 run=900 show=late"), "late")

    def test_the_cable_closes_the_portal_and_our_page_is_back(self):
        rows = self.go(ON_CABLE + " cable=0 run=20 show=out cable=1 run=60 show=back")
        self.assertPortalWithPage(rows, "out")
        s = self.shown(rows, "back")
        self.assertEqual((s["net"], s["portal"], s["ap"], s["web"]), ("cable", "0", "0", "1"), self.out)

    def test_outage_exit_cable_back_and_a_second_outage(self):
        rows = self.go(ON_CABLE + " cable=0 run=20 show=first exit=1 run=5 show=exit cable=1 run=60 show=back cable=0 run=20 show=second")
        for tag in ("first", "exit", "second"):
            self.assertPortalWithPage(rows, tag)
        self.assertEqual(self.shown(rows, "back")["net"], "cable", self.out)

    def test_the_portal_opens_after_the_stored_network_was_cleared_on_the_cable(self):
        """A board that does not restart after "clear WiFi" goes on on the cable. After that there is no network to go back to."""
        rows = self.go("stored=1 router=0 boot=1 run=3 cable=1 run=60 resetwifi=1 run=20 show=cleared cable=0 run=12 show=out run=300 show=late")
        s = self.shown(rows, "cleared")
        self.assertEqual((s["net"], s["saved"]), ("cable", "0"), self.out)
        for tag in ("out", "late"):
            self.assertPortalWithPage(rows, tag)

    def test_the_portal_waits_for_a_radio_that_does_not_start_at_once(self):
        """The radio is stopped on the cable. Once the portal is open nothing starts it, so it has to run before that."""
        for fails, latest in ((0, 10.5), (1, 16), (3, 26)):   # tried at once, then every 5 s
            rows = self.go(ON_CABLE + " startfails=%d cable=0 run=40 show=out" % fails)
            self.assertPortalWithPage(rows, "out")
            self.assertLessEqual(self.opened_after(rows), latest, self.out)

    # The rest holds before the change and has to hold after it.
    def test_a_short_break_opens_nothing(self):
        rows = self.go(ON_CABLE + " cable=0 run=3 cable=1 run=30 show=end")
        opened = [r for r in rows if r[0] == "PORTAL" and r[2] == "open"]
        self.assertEqual((len(opened), self.shown(rows, "end")["net"]), (1, "cable"), self.out)   # the one of the boot

    def test_a_stored_network_never_leads_to_the_portal(self):
        rows = self.go("stored=1 router=0 boot=1 cable=1 run=60 cable=0 run=50 show=trying run=40 show=away")
        self.assertEqual([r for r in rows if r[0] == "PORTAL"], [], self.out)
        self.assertEqual(self.shown(rows, "trying")["ap"], "0", self.out)
        self.assertEqual(self.shown(rows, "away")["fallback"], "1", self.out)

    def test_nothing_is_erased(self):
        for stored in (0, 1):
            rows = self.go("stored=%d router=0 boot=1 run=3 cable=1 run=60 cable=0 run=90 show=end" % stored)
            self.assertEqual([r for r in rows if r[0] == "ERASED"], [], self.out)
            self.assertEqual(self.shown(rows, "end")["saved"], str(stored), self.out)

    def test_mutant_our_web_server_stays_open(self):
        """ADR-386 Must: our web server closes before the portal opens. Without that the network is there and the page is not."""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "mutant.cpp"
            cpp.write_text(one(with_port_80(), "    server.end();   // the portal needs port 80", "    // the portal needs port 80"), encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / ("mutant.exe" if os.name == "nt" else "mutant"))
            r = subprocess.run([str(exe), *(ON_CABLE + " cable=0 run=12 show=out").split()], capture_output=True, text=True, timeout=60)
            self.out = r.stdout + r.stderr
            s = self.shown([ln.split("|") for ln in r.stdout.splitlines()], "out")
            self.assertEqual((s["portal_open"], s["page"]), ("1", "0"), self.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
