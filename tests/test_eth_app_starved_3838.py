#!/usr/bin/env python3
"""TASK-3838 (ADR-399): a gateway on the network cable that has almost no memory and answers no web request restarts after 8 checks.

The program of test_eth_dead_recovery_3628.py: the REAL Ethernet.ino, networkStuff.ino and EthChipReset.h run against a model of the chip,
the driver, lwIP and WiFi. poll=5 is a page that asks every 5 s; an answer is a time stamp in the model. Which answer counts as sent, also
with two connections that time out together, is tested on the real web code in part 2 of test_app_starved_2038.py: WiFi and cable share it.

MQTT is connected in most scripts, but free=6000 leaves no room for a value (ADR-403, test_page_and_mqtt_dead_2038.py).

Two forms of the fault: with heap=1 no ping can be sent; without it the router answers every ping and hides the fault.
Old against new: OTGW_NETWORK_INO, OTGW_ETH_INO and OTGW_FW_DIR point at old code; class Stuck is red there, by its assertions.
Class Variants breaks the code in one place at a time; each variant must turn its check red.

Not covered: a real W5500, and how AsyncTCP and lwIP behave with a block under 4 KB. Our bench has no gateway with a cable.
Run: python tests/test_eth_app_starved_3838.py
"""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eth_dead_recovery_3628 as er  # noqa: E402
from test_eth_chip_reset_3740 import ALIVE, Base  # noqa: E402

REASON = "Ethernet: app starved, no progress"
FULL = "poll=5,free=6000,maxblock=2048,"
FULL_NO_PING = "poll=5,heap=1,maxblock=2048,"
DEAF = "mqtt=0,gwpings=0,arp=0,"   # the router answers nothing and there is no broker to prove that the wire works; other frames still come in
RARE = "poll=110,free=6000,maxblock=2048,"   # a request every 110 s: too old for the witness of 60 s, recent enough for this rule (120 s)
ANSWERED_ONCE = ALIVE + FULL + "run=400,answer=1,run=1,answer=0,run=900"
MEMORY_BACK = ALIVE + FULL + "run=400,maxblock=40000,run=61,maxblock=2048,run=900"
PAGE_CLOSED = ALIVE + FULL + "run=280,poll=0,run=200,poll=6,run=900"
# five pings are missed, then 7 stuck checks; the page closes 90 s before the 7th, so the 8th check finds no request of the last 120 s
MISSED_BEFORE = ALIVE + DEAF + "run=250,poll=5,maxblock=2048,run=320,poll=0,run=900"
PINGS_ONLY = ALIVE + DEAF + RARE + "answer=5,run=1800"
CHIP_FAULT = ALIVE + FULL + "run=300,fault=1,run=900"
CABLE_AWAY = ALIVE + FULL + "run=400,cable=0,run=15,cable=1,run=900"
TWO_PAGES = ALIVE + FULL + "run=600,poll=0,run=300,poll=5,run=600"
QUIET_NET = ALIVE + "quiet=1," + FULL + "run=900"
HOUR = "boot=0,run=3300,poll=5,free=6000,maxblock=2048,run=240,maxblock=40000,run=600"
HOUR_OTHER_ROUTER = "boot=0,run=3500,poll=5,free=6000,maxblock=2048,run=240,maxblock=40000,poll=0,othergw=1,run=120"
# five missed pings after 50 minutes, then the router is back and requests are answered while memory is low
HOUR_SILENCE = "boot=0,run=3000," + DEAF + "run=300,gwpings=1,arp=1,poll=5,answer=5,maxblock=2048,run=120,maxblock=40000,run=600"
HOUR_ANSWERED = ALIVE + "poll=5,answer=5,free=6000,maxblock=2048,run=3600"
KEPT = "boot=0," + DEAF + FULL + "run=900"                       # with the router of an earlier dead wire in memory


def restarted(r):
    return bool(r["RESTART"]) and r["RESTART"][1] == REASON


def after(r, step, nth=-1):
    """Seconds from a script step to the restart of this rule; None without one."""
    return r["RESTART"][0] - [t for t, e in r["EV"] if e == step][nth] if restarted(r) else None


def between(low, value, high):
    return value is not None and low <= value <= high


def pulses(r):
    return [t for t, w in r["DRV"] if w == "pulse"][1:]


def untouched(r):
    """No restart, no chip reset, no other network."""
    return (r["RESTART"], pulses(r), r["SWITCH"], r["STATE"]["wired"]) == (None, [], [], 1)


def once_at_the_cap(r):
    return untouched(r) and (r["STATE"]["verdicts"], r["STATE"]["step"]) == (1, 0)


def pings_start_at_0(r):
    first = pulses(r)[0] - [t for t, e in r["EV"] if e == "poll=0"][0] if pulses(r) else None
    return not restarted(r) and between(475, first, 610)


def eighth_ping(exe):
    """Scripts in which the memory goes while the eighth ping is still open; the last request is then 90 s old."""
    r = er.run(exe, ALIVE + DEAF + "run=900")
    start = [t for t, e in r["EV"] if e == "gwpings=0"][0]
    due = int(pulses(r)[0] - start)
    return [ALIVE + DEAF + "run=%d,poll=1,run=1,poll=0,run=%d,maxblock=2048,run=240" % (due - 90, 89 - s) for s in (1, 2, 3)]


class Stuck(Base):
    def test_eight_checks_and_one_restart(self):
        for fault in (FULL, FULL_NO_PING):
            for stored in (0, 1):
                with self.subTest(fault=fault, stored=stored):
                    r = self.go(ALIVE + fault + "run=900", stored=stored, up=stored)
                    self.assertTrue(restarted(r), "no restart by this rule: %s\n%s" % (r["RESTART"], r["OUT"][-2500:]))
                    self.assertTrue(between(415, after(r, "poll=5"), 485), r["RESTART"])
                    self.assertEqual((pulses(r), r["SWITCH"]), ([], []), r["OUT"][-2500:])
                    s = r["STATE"]
                    self.assertEqual((s["count"], s["step"], s["verdicts"], s["gw"]), (1, 4, 1, 0), r["OUT"][-2500:])
                    self.assertIn("dead verdict 1 of this boot stored", r["OUT"])     # the process ends in doRestart(): it was before

    def test_seven_checks_do_nothing(self):
        for fault in (FULL, FULL_NO_PING):
            r = self.go(ALIVE + fault + "run=415", stored=1, up=1)
            self.assertTrue(untouched(r), r["OUT"][-2500:])
            self.assertEqual(r["STATE"]["verdicts"], 0)

    def test_the_third_restart_is_the_last(self):
        r = self.go(ALIVE + FULL + "run=900", soft=1, count=2)
        self.assertTrue(restarted(r), r["OUT"][-2500:])
        self.assertEqual(r["STATE"]["count"], 3)

    def test_one_request_in_110_seconds_is_enough(self):
        r = self.go(ALIVE + RARE + "run=900")
        self.assertTrue(between(415, after(r, "poll=110"), 550), r["OUT"][-2500:])

    def test_the_router_of_an_earlier_dead_wire_is_not_kept(self):
        r = self.go(KEPT, soft=1, count=1, gw=er.GW)
        self.assertTrue(restarted(r), r["OUT"][-2500:])
        self.assertEqual((r["STATE"]["count"], r["STATE"]["gw"]), (2, 0))

    def test_the_network_thread_hangs_too(self):
        r = self.go(ALIVE + FULL + "lwipstuck=1,run=900")
        self.assertTrue(between(415, after(r, "poll=5"), 485), r["OUT"][-2500:])


class Quiet(Base):
    def test_an_answer_starts_the_count_again(self):
        r = self.go(ANSWERED_ONCE)
        self.assertTrue(between(535, after(r, "answer=0"), 605), r["OUT"][-2500:])       # 120 s, then 8 checks

    def test_memory_that_is_back_starts_the_count_again(self):
        r = self.go(MEMORY_BACK)
        self.assertTrue(between(415, after(r, "maxblock=2048"), 485), r["OUT"][-2500:])

    def test_no_request_starts_the_count_again(self):
        r = self.go(PAGE_CLOSED)
        self.assertTrue(between(415, after(r, "poll=6"), 485), r["OUT"][-2500:])

    def test_the_page_is_closed_and_the_router_is_silent(self):
        for more in ("", "heap=1,"):
            r = self.go(MISSED_BEFORE.replace("maxblock=2048,", more + "maxblock=2048,"))
            self.assertTrue(pings_start_at_0(r), "%s\n%s" % (pulses(r), r["OUT"][-2500:]))

    def test_while_requests_are_answered_pings_do_not_judge(self):
        for more in ("", "heap=1,"):
            for stored in (0, 1):
                r = self.go(PINGS_ONLY.replace("maxblock", more + "maxblock"), stored=stored, up=stored)
                self.assertTrue(untouched(r), r["OUT"][-2500:])

    def test_the_eighth_ping_is_open_when_the_memory_goes(self):
        for script in eighth_ping(self.exe):
            r = self.go(script)
            self.assertTrue(untouched(r), r["OUT"][-2500:])

    def test_no_request_or_enough_memory(self):
        for script in ("free=6000,maxblock=2048,run=5400", "poll=5,free=6000,maxblock=4096,run=5400", "poll=5,heap=1,maxblock=4096,run=5400"):
            r = self.go(ALIVE + script, stored=1, up=1)
            self.assertTrue(untouched(r), script + "\n" + r["OUT"][-2500:])

    def test_a_silent_router_without_requests_is_judged_as_before(self):
        r = self.go(ALIVE + DEAF + "maxblock=2048,run=600")
        self.assertTrue(pulses(r), r["OUT"][-2500:])
        self.assertFalse(restarted(r))

    def test_a_check_that_is_not_armed(self):
        r = self.go("boot=0," + DEAF + FULL + "run=1800")
        self.assertFalse(restarted(r), r["OUT"][-2500:])


class Between(Base):
    def test_extra_probes_that_are_answered(self):
        r = self.go(QUIET_NET)
        self.assertTrue(between(415, after(r, "poll=5"), 485), r["OUT"][-2500:])
        usual = self.go(QUIET_NET.replace("quiet=1,", ""))
        self.assertGreater(r["SUM"]["begun"], usual["SUM"]["begun"] + 8, "hardly an extra probe, so this proves nothing")

    def test_a_chip_reset_that_ends(self):
        r = self.go(CHIP_FAULT)
        self.assertEqual(len(pulses(r)), 1, "no chip reset, so this proves nothing\n" + r["OUT"][-2500:])
        self.assertTrue(between(415, after(r, "poll=5"), 560), r["OUT"][-2500:])

    def test_another_network_in_between(self):
        r = self.go(CABLE_AWAY, stored=1, up=1)
        self.assertTrue(between(440, after(r, "cable=1"), 600), r["OUT"][-2500:])


class NoRestart(Base):
    def test_one_record_and_nothing_else(self):
        for kw in (dict(soft=1, count=3), dict(soft=1, count=3, stored=1, up=1)):
            for fault in (FULL, FULL_NO_PING, DEAF + RARE):
                r = self.go(ALIVE + fault + "run=3500", **kw)
                self.assertTrue(once_at_the_cap(r), r["OUT"][-2500:])
        r = self.go(ALIVE + "powercut=1," + FULL + "run=3500")
        self.assertTrue(once_at_the_cap(r), r["OUT"][-2500:])

    def test_the_record_is_written_once(self):
        self.assertTrue(once_at_the_cap(self.go(TWO_PAGES, soft=1, count=3)))

    def test_stuck_checks_start_the_hour_again(self):
        self.assertEqual(self.go(HOUR, soft=1, count=1)["STATE"]["count"], 1)
        self.assertEqual(self.go(HOUR + ",run=3300", soft=1, count=1)["STATE"]["count"], 0)
        self.assertEqual(self.go(HOUR.replace("2048", "40000"), soft=1, count=1)["STATE"]["count"], 0, "the hour is never over, so this proves nothing")
        self.assertEqual(self.go(HOUR_OTHER_ROUTER, soft=1, count=1)["STATE"]["count"], 1)
        self.assertEqual(self.go(HOUR_OTHER_ROUTER.replace("2048", "40000"), soft=1, count=1)["STATE"]["count"], 0, "this proves nothing")

    def test_a_silence_that_is_forgotten_starts_the_hour_again(self):
        self.assertEqual(self.go(HOUR_SILENCE, soft=1, count=1)["STATE"]["count"], 1)
        self.assertEqual(self.go(HOUR_SILENCE + ",run=3300", soft=1, count=1)["STATE"]["count"], 0)

    def test_an_hour_of_answered_requests_and_pings_clears_the_count(self):
        self.assertEqual(self.go(HOUR_ANSWERED, soft=1, count=1)["STATE"]["count"], 0)


class Text(unittest.TestCase):
    def test_the_api_document_names_the_step(self):
        doc = " ".join((er.dl.FW_DIR.parent.parent / "docs" / "api" / "openapi.yaml").read_text(encoding="utf-8").split())
        self.assertIn("4 = restart because the memory was so full that no web request was answered for 8 checks and MQTT could not send", doc)
        self.assertIn("or as 4 but three restarts used up or a board that needs its power cut", doc)


# name: (old, new, script or function of the real program, arguments, check that the real code passes)
VARIANTS = {
    "seven checks": ("r.appStuck != WIFI_PROBE_FAILS_TO_ACT", "r.appStuck != 7", ALIVE + FULL + "run=415", {}, untouched),
    "seven checks, then the page closes": ("r.appStuck != WIFI_PROBE_FAILS_TO_ACT", "r.appStuck != 7", MISSED_BEFORE, {}, pings_start_at_0),
    "a request counts for 60 s": ("restRequestWithin(WIFI_APP_PROGRESS_MS)", "restRequestWithin(WIFI_WITNESS_WINDOW_MS)", ALIVE + RARE + "run=900", {},
                                  restarted),
    "an answer does not count": ("  if (linkAppProgress()) {\n    r.appStuck = 0;", "  if (false) {\n    r.appStuck = 0;", ANSWERED_ONCE, {},
                                 lambda r: between(535, after(r, "answer=0"), 605)),
    "an answer does not clear the count": ("  if (linkAppProgress()) {\n    r.appStuck = 0;", "  if (linkAppProgress()) {", ANSWERED_ONCE, {},
                                           lambda r: between(535, after(r, "answer=0"), 605)),
    "other checks keep the count": ("    if (ethReset) ethReset->appStuck = 0;\n", "", MEMORY_BACK, {},
                                    lambda r: between(415, after(r, "maxblock=2048"), 485)),
    "nobody has to ask": ("return asked && !mqttCanSend();", "return !mqttCanSend();", ALIVE + "free=6000,maxblock=2048,run=900", {}, untouched),
    "the memory is not looked at": ("platformMaxFreeBlock(), true)", "0, true)", ALIVE + "mqtt=0,poll=5,run=900", {}, untouched),
    "a check that is not armed judges": ("linkAppJudged(wifiArmedGateway != 0,", "linkAppJudged(true,", "boot=0," + DEAF + FULL + "run=900", {},
                                         lambda r: not restarted(r)),
    "missed pings are kept": ("  ethForgetMissedPings();\n  if (linkAppProgress())", "  if (linkAppProgress())", MISSED_BEFORE, {}, pings_start_at_0),
    "an answered extra probe clears the count": ("  if (!gatewayAnswered && ethAppJudged()) {",
                                                 "  if (gatewayAnswered && ethReset) ethReset->appStuck = 0;\n  if (!gatewayAnswered && ethAppJudged()) {",
                                                 QUIET_NET, {}, lambda r: between(415, after(r, "poll=5"), 485)),
    "no ping while requests are answered": ("    return false;\n  }\n  wifiProbeNextMs = now + WIFI_PROBE_INTERVAL_SEC * 1000UL;\n  wifiLinkAliveSinceMs",
                                            "    wifiProbeNextMs = now + 60000UL;\n    return true;\n  }\n  wifiProbeNextMs = now + 60000UL;\n  wifiLinkAliveSinceMs",
                                            HOUR_ANSWERED, dict(soft=1, count=1), lambda r: r["STATE"]["count"] == 0),
    "a forgotten silence leaves the hour": ("  if (wifiDeadProbes > 0 || wifiDeadReconnectDone || wifiWitnessLogged) wifiLinkAliveSinceMs = millis();\n", "",
                                            HOUR_SILENCE, dict(soft=1, count=1), lambda r: r["STATE"]["count"] == 1),
    "the hour of a router that is not armed goes on": ("  r.limits.troubleMs   = now;   // and so", "  // and so", HOUR_OTHER_ROUTER, dict(soft=1, count=1),
                                                       lambda r: r["STATE"]["count"] == 1),
    "the open ping counts": ("  if (!gatewayAnswered && ethAppJudged()) {", "  if (false) {", eighth_ping, {}, untouched),
    "an answered probe clears the count": ("  if (!gatewayAnswered && ethAppJudged()) {",
                                           "  if (gatewayAnswered && ethReset) ethReset->appStuck = 0;\n  if (!gatewayAnswered && ethAppJudged()) {",
                                           CHIP_FAULT, {}, lambda r: between(415, after(r, "poll=5"), 560)),
    "the count goes along to WiFi and back": ("      ethReset->appStuck         = 0;   // TASK-3838\n", "", CABLE_AWAY, dict(stored=1, up=1),
                                              lambda r: between(440, after(r, "cable=1"), 600)),
    "no limit": ("!restartNeedsPowerCut() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;\n  if (!restart &&", "!restartNeedsPowerCut();\n  if (!restart &&",
                 ALIVE + FULL + "run=900", dict(soft=1, count=3), once_at_the_cap),
    "the power cut is not asked": ("const bool restart = !restartNeedsPowerCut() && ", "const bool restart = ", ALIVE + "powercut=1," + FULL + "run=900", {},
                                   once_at_the_cap),
    "the restart is not counted": ("  g_rtcEthDead.count++;\n  doRestart(\"Ethernet: app", "  doRestart(\"Ethernet: app", ALIVE + FULL + "run=900", {},
                                   lambda r: restarted(r) and r["STATE"]["count"] == 1),
    "a record for every page": ("    r.appNoted = true;\n", "", TWO_PAGES, dict(soft=1, count=3), once_at_the_cap),
    "the hour goes on": ("  wifiLinkAliveSinceMs = now;   // the hour", "  // the hour", HOUR, dict(soft=1, count=1), lambda r: r["STATE"]["count"] == 1),
    "the router is kept": ("  g_rtcEthDead.gateway = 0;   // also not", "  g_rtcEthDead.gateway = wifiArmedGateway;   // also not",
                           ALIVE + FULL + "run=900", {}, lambda r: restarted(r) and r["STATE"]["gw"] == 0),
    "the router of an earlier start is kept": ("  g_rtcEthDead.gateway = 0;   // also not", "  // also not", KEPT, dict(soft=1, count=1, gw=er.GW),
                                               lambda r: restarted(r) and r["STATE"]["gw"] == 0),
    "after the exits": ("  if ((int32_t)(now - wifiProbeNextMs) >= 0 && ethAppStarvedCheck(now)) return;   // TASK-3838 (ADR-399)\n", "",
                        ALIVE + FULL + "run=900", {}, restarted),
}


# In these two the missed pings judge the wire after all, so the unit restarts by the rule for a dead wire.
BY_PING = {"missed pings are kept", "the open ping counts"}
PING_REASON = "Ethernet: link up but no traffic"


class Variants(unittest.TestCase):
    def test_each_wrong_variant_is_red_and_the_code_is_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = er.build(er.ETH, er.NET, tmp, "good")

            def one(item):
                i, (name, (old, new, script, kw, check)) = item
                scripts = script(good) if callable(script) else [script]
                right = [er.run(good, s, **kw) for s in scripts]
                if not all(map(check, right)):
                    return name + ": the real code fails this check"
                bad = er.build(er.ETH, er.swap(er.NET, old, new), tmp, "v%d" % i)
                wrong = [er.run(bad, s, **kw) for s in scripts]
                if all(map(check, wrong)):
                    return name + ": not noticed"
                reason = PING_REASON if name in BY_PING else REASON
                for r in wrong:
                    if r["RESTART"] and r["RESTART"][1] != reason:
                        return "%s: red for another reason: %s" % (name, r["RESTART"])
                print("VARIANT %-40s right %s | wrong %s" % (name, right[0]["RESTART"], [r["RESTART"] or pulses(r) for r in wrong]))
                return None

            with ThreadPoolExecutor(2) as pool:
                self.assertEqual([w for w in pool.map(one, enumerate(VARIANTS.items())) if w], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
