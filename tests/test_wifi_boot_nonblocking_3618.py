#!/usr/bin/env python3
"""TASK-3618 (route 1, 2.0.0): setup() never waits for WiFi and the config portal does not block.

Robert, 2026-12-20: "Het hele doel was dat de OT engine blijft werken onafhankelijk van wifi beschikbaarheid." Before
this task startWiFi() ran in setup() before initOTDirect() and blocked:
  * saved network unreachable (router down after a power cut): a WiFi.status() loop of timeOut/2 = 120 s;
  * no credentials (first boot, triple reset): WiFiManager's blocking portal for timeOut = 240 s, then a restart,
    so the unit restarted every four minutes, never ran the OT engine and a wired OTGW32 never reached initEthernet().

Part 1 compiles the real startWiFi() (cut out of networkStuff.ino with the TASK-1455 block, through the harness of
test_wifi_skip_portal.py) and times one boot with the router down for good:
  * saved network: startWiFi() returns within 1 s and hands over to loopWifi() (wifiBootConnectPending);
  * no credentials: the portal starts non-blocking, without a timeout, startWiFi() returns, nothing restarts.
Part 2 drives the real loopWifi() (cut from "enum WifiState_t {" through loopWifi(), harness of test_wifi_deadlink.py):
  * the handover is picked up: with the router down the AP fallback starts after the two 30 s attempts (ADR-047,
    TASK-2931), with the router up the station connects and no AP fallback starts;
  * while the portal runs, loopWifi() only services it (process()) and leaves the station alone.

Old-vs-fix: OTGW_NETWORK_INO points at the networkStuff.ino before TASK-3618; part 1 then shows the 120 s wait and the
240 s portal ending in a restart, and part 2 does not compile the old code's missing hooks (skipped as "old code").

Not covered: WiFiManager's real non-blocking portal (process(), its DNS and web server on port 80) and the OT engine
running while it does. Those are bench checks (TASK-3618 AC1-AC5).

Run: python tests/test_wifi_boot_nonblocking_3618.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402
import test_wifi_deadlink as dl  # noqa: E402
import test_wifi_skip_portal as sp  # noqa: E402

NET_INO = sp.NET_INO


class BootDoesNotWait(unittest.TestCase):
    setUpClass = classmethod(sp.SkipPortalBoot.setUpClass.__func__)
    tearDownClass = classmethod(sp.SkipPortalBoot.tearDownClass.__func__)

    def run_boot(self, **kw):
        # A blocking portal on the old code ends the process with RESTART before DONE: keep its output.
        args = [str(self.exe[kw.pop("build", "rel")]), "boot", "0", "0", "0", str(kw.get("saved", 1)),
                str(kw.get("force", 0)), "0", "0", "0"]
        out = subprocess.run(args, capture_output=True, text=True, check=True).stdout
        return sp.parse(out), out

    def test_saved_network_router_down_returns_at_once(self):
        for build in ("rel", "pre"):
            r, out = self.run_boot(build=build)
            self.assertIn("DONE", r, out[-600:])
            self.assertLessEqual(r["DONE"]["sec"], 1,
                                 "%s: startWiFi() blocked setup() %d s with the router down" % (build, r["DONE"]["sec"]))
            self.assertEqual(r["DONE"]["pending"], 1, build)
            self.assertNotIn("portal", r["EV"], build)
            self.assertNotIn("ap_fallback", r["EV"], build)

    def test_no_credentials_portal_does_not_block_or_restart(self):
        for force in (0, 1):
            r, out = self.run_boot(saved=0, force=force)
            self.assertNotIn("RESTART", r, "force=%d: the portal timed out and restarted the unit" % force)
            self.assertIn("DONE", r, out[-600:])
            self.assertLessEqual(r["DONE"]["sec"], 1, "force=%d: the portal blocked setup()" % force)
            self.assertEqual(r.get("PORTAL"), {"blocking": 0, "tmo": 0})
            self.assertEqual(r["DONE"]["portalobj"], 1)


class LoopWifiTakesOver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = NET_INO.read_text(encoding="utf-8")
        if "wifiBootConnectPending" not in src:
            raise unittest.SkipTest("old code: no boot handover to loopWifi()")
        cut = dl.cut_state_machine(src)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "h.cpp"
        cpp.write_text("#define TASK1450 1\n#define TASK1455 1\n" + dl.STATE_STUBS.replace("@TIMERS@", sp.TIMERS)
                       + cut + "\nstatic void printSkipMark() {}\n" + dl.STATE_MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "h.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_sc(self, sc):
        out = subprocess.run([str(self.exe), sc, "0", "0", "0", "0"], capture_output=True, text=True, check=True).stdout
        return dl.parse(out), out

    def test_router_down_ap_fallback_after_two_attempts(self):
        r, out = self.run_sc("boot_pending_down")
        boot = [t for t, e in r["EV"] if e == "boot"][0]
        ap = [t for t, e in r["EV"] if e == "ap_fallback"]
        self.assertTrue(ap, "loopWifi() never started the AP fallback after the boot handover\n" + out[-1500:])
        self.assertGreaterEqual(ap[0] - boot, 55, "AP fallback too early: %d s" % (ap[0] - boot))
        self.assertLessEqual(ap[0] - boot, 75, "AP fallback too late: %d s" % (ap[0] - boot))
        self.assertIsNone(r["RESTART"])

    def test_router_up_connects_without_ap(self):
        r, out = self.run_sc("boot_pending_up")
        self.assertNotIn("ap_fallback", [e for _, e in r["EV"]], out[-1500:])
        self.assertEqual(r["SUM"]["ap"], 0)
        self.assertIsNone(r["RESTART"])

    def test_portal_running_only_services_the_portal(self):
        r, out = self.run_sc("portal_running")
        ticks = [int(l.split("|")[1]) for l in out.splitlines() if l.startswith("PORTALTICKS|")]
        self.assertEqual(ticks, [3000], "loopWifi() did not service the portal on every pass")
        self.assertEqual(r["SUM"]["ap"], 0, "loopWifi() started the AP fallback next to the portal")
        self.assertEqual(r["SUM"]["forced"], 0)
        self.assertIsNone(r["RESTART"])


class SourceGates(unittest.TestCase):
    def test_setup_still_calls_startwifi_before_the_engine(self):
        ino = (sp.FW_DIR / "OTGW-firmware.ino").read_text(encoding="utf-8")
        s = ino.find("void setup() {")
        w, e = ino.find("startWiFi(", s), ino.find("initOTDirect()", s)
        self.assertTrue(0 < w < e, "order in setup() changed: check TASK-3618 again")

    def test_portal_saved_config_restarts_without_supervisor_mark(self):
        net = NET_INO.read_text(encoding="utf-8")
        a = net.find("static void loopWifiPortal()")
        self.assertGreater(a, 0)
        body = net[a:net.find("\n}\n", a)]
        self.assertIn("process()", body)
        self.assertIn('doRestart("WiFi: configured through the config portal")', body)
        self.assertNotIn("wifiMarkSkipPortal", body, "a portal save is no supervisor restart (ADR-211)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
