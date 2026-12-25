#!/usr/bin/env python3
"""TASK-2038 (ADR-403): a dead web page restarts the gateway only when MQTT cannot send either. The same scripts on WiFi and on the cable.

WiFi: the REAL state machine of networkStuff.ino with the fakes of test_wifi_deadlink.py. Cable: the REAL Ethernet.ino, networkStuff.ino and
EthChipReset.h in the model of test_eth_dead_recovery_3628.py. Both run the REAL mqttHasRoom() and mqttCanSend() of MQTTstuff.ino.

A script says what happens, in order. poll=5: a web request every 5 s that gets no answer. refuse=5: the same, but the web server refuses it
for lack of memory, so that only its counter goes up. answer=60: an MQTT message comes in every 60 s; it leaves the same time stamp as a web
request that was answered. broker=0: MQTT is not connected. The memory figures of LOW are those of a bench run of 2026-12-25.

Old against new: OTGW_FW_DIR, OTGW_NETWORK_INO and OTGW_ETH_INO point at code from before ADR-403.
Class Variants breaks the code in one place at a time; each variant must turn its check red.

Not covered: a real unit, how AsyncTCP and lwIP behave with this little memory, and a connection that is refused before anything of it is
read (ADR-393): that one is not in the counter. Our bench has no gateway with a cable.
Run: python tests/test_page_and_mqtt_dead_2038.py
"""
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eth_dead_recovery_3628 as er  # noqa: E402
import test_wifi_deadlink as dl  # noqa: E402

LOW = "heap=2,free=4636,maxblock=1908,"          # no ping can be sent either
PIECES = "free=40000,maxblock=1500,"             # enough in total, but the MQTT library and the web server refuse below 2048 B
LARGER_PIECES = "free=40000,maxblock=3000,"      # room for a value, too little for a web page
CRITICAL = "heap=3,free=2500,maxblock=2200,"     # under 3072 B free: the firmware holds back every value
JUST_ABOVE = "heap=2,free=3500,maxblock=2200,"
HOUR = "run=3600"
WIFI_REASON, WIRE_REASON = "WiFi: app starved, no progress", "Ethernet: app starved, no progress"

WIFI_MAIN = r"""
static uint32_t g_pollMs = 0, g_refuseMs = 0, g_answerMs = 0; static bool g_broker = true;
static void pass() {
  if (g_pollMs && g_ms % g_pollMs == 0) g_restAt = g_ms;
  if (g_refuseMs && g_ms % g_refuseMs == 0) otgw_asyncws_parse_refused++;
  if (g_answerMs && g_ms % g_answerMs == 0) g_progressAt = g_ms;
  state.mqtt.bConnected = g_broker && WiFi.status() == WL_CONNECTED;
  loopWifi();
  g_ms += 100;
}
static bool is(const char *step, const char *name) { return !strcmp(step, name); }
int main(int argc, char **argv) {
  if (argc < 2) return 2;
  g_softReset = true; g_ms = 20000;
  g_rtcWifiDeadRestarts.magic = 0x4F544452UL; g_rtcWifiDeadRestarts.count = 0;
  captureWifiDeadRestarts();
  for (char *step = strtok(argv[1], ","); step; step = strtok(nullptr, ",")) {
    char *eq = strchr(step, '=');
    if (!eq) return 4;
    const int v = atoi(eq + 1);
    ev(step);
    *eq = 0;
    if (is(step, "run")) { const uint32_t end = g_ms + 1000UL * v; while (g_ms < end) pass(); }
    else if (is(step, "until")) { while (wifiDeadProbes < v && g_ms < 7200000UL) pass(); if (wifiDeadProbes != v) return 6; }   // v checks counted
    else if (is(step, "poll")) g_pollMs = 1000UL * v;
    else if (is(step, "refuse")) g_refuseMs = 1000UL * v;
    else if (is(step, "refused")) otgw_asyncws_parse_refused += v;       // v of them, now
    else if (is(step, "answer")) { g_answerMs = 1000UL * v; if (v) g_progressAt = g_ms; }
    else if (is(step, "mqtt")) settings.mqtt.bEnable = v;
    else if (is(step, "broker")) g_broker = v;
    else if (is(step, "psram")) g_psram = v;
    else if (is(step, "heap")) { g_heap = (HeapHealthLevel)v; g_freeHeap = v ? 6000 : 56448; }
    else if (is(step, "free")) g_freeHeap = (uint32_t)v;
    else if (is(step, "maxblock")) g_maxBlock = (uint32_t)v;
    else return 5;
  }
  dumpRtc("RTC");
  printf("SUM|forced=%d|restarts=0|begun=%d|ap=%d|viol=%d\n", g_forced, g_begun, g_apFallback, g_violations);
  for (int i = 0; i < g_forced && i < 16; i++) printf("FORCEDAT|%u\n", (unsigned)(g_forcedAt[i] / 1000));
  return 0;
}
"""


def changed(text, pairs):
    for old, new in pairs:
        text = er.swap(text, old, new)
    return text


class Wifi:
    name, reason = "WiFi", WIFI_REASON
    healthy = "run=300,"

    @staticmethod
    def program():
        head = '#define _VERSION_PRERELEASE "beta.1"\n#define TASK1450 1\n'
        main = dl.STATE_MAIN[:dl.STATE_MAIN.index("// One loop pass every 100 ms")] + WIFI_MAIN
        return head + dl.STATE_STUBS.replace("@TIMERS@", dl.TIMERS) + dl.cut_state_machine(er.NET) + main

    @classmethod
    def run(cls, exe, script):
        p = subprocess.run([str(exe), cls.healthy + script], capture_output=True, text=True)
        assert p.returncode != 6, "the number of counted checks in until= never came: " + script
        p.check_returncode()
        return dl.parse(p.stdout)

    @classmethod
    def acts(cls, r):
        """One new connection after 8 checks and a restart after 8 more, both by this rule."""
        begin = fault(r)
        return (r["SUM"]["forced"] == 1 and r["RESTART"] is not None and r["RESTART"][1] == cls.reason
                and 415 <= r["FORCEDAT"][0] - begin <= 610 and 450 <= r["RESTART"][0] - r["FORCEDAT"][0] <= 570)

    @staticmethod
    def rests(r):
        return (r["SUM"]["forced"], r["RESTART"]) == (0, None)


class Wire:
    name, reason = "cable", WIRE_REASON
    healthy = "boot=0,run=300,"

    @staticmethod
    def program():
        return er.program(er.ETH, er.NET)

    @classmethod
    def run(cls, exe, script):
        return er.run(exe, cls.healthy + script)

    @classmethod
    def acts(cls, r):
        """A restart after 8 checks, without a reset of the network chip and without a change to WiFi."""
        return (r["RESTART"] is not None and r["RESTART"][1] == cls.reason and 415 <= r["RESTART"][0] - fault(r) <= 610
                and cls.pulses(r) == 0 and r["SWITCH"] == [])

    @classmethod
    def rests(cls, r):
        return (r["RESTART"], cls.pulses(r), r["SWITCH"], r["STATE"]["wired"], r["STATE"]["verdicts"]) == (None, 0, [], 1, 0)

    @staticmethod
    def pulses(r):
        return len([w for _, w in r["DRV"] if w == "pulse"]) - 1      # the first one is the start of the chip


def fault(r):
    """The moment the requests start, the last time when a script has more than one."""
    return [t for t, e in r["EV"] if e.split("=")[0] in ("poll", "refuse") and not e.endswith("=0")][-1]


def build(side, workdir, name, *pairs):
    cpp = Path(workdir) / (name + ".cpp")
    cpp.write_text(changed(side.program(), pairs), encoding="utf-8")
    exe = dl.compile_cpp(cpp, Path(workdir) / (name + ".exe"))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


REFUSED, ASKED = "refuse=5,", "poll=5,"
PSRAM_ROOM = "psram=1," + REFUSED + LOW + HOUR
NO_ROOM = REFUSED + LOW + HOUR
SMALL_PIECES = REFUSED + PIECES + HOUR
LITTLE_IN_TOTAL = ASKED + "free=6000,maxblock=2048," + HOUR
PSRAM_CRITICAL = "psram=1," + REFUSED + CRITICAL + HOUR
STILL_SENDING = ASKED + LARGER_PIECES + HOUR
SWITCHED_OFF = "psram=1,mqtt=0," + REFUSED + PIECES + HOUR
NOT_CONNECTED = "psram=1,broker=0," + REFUSED + PIECES + HOUR
RARE = "mqtt=0,refuse=110," + PIECES + HOUR
# seven checks count, one more request is refused, then for ten minutes no check is judged (little memory, but a larger piece) and nobody asks
OLD_REFUSAL = LOW + "until=7,refused=1,maxblock=6000,run=600,maxblock=1908,run=300"


class Rule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.exe = {side: build(side, tmp.name, side.__name__) for side in (Wifi, Wire)}

    def both(self, script, want, sides=(Wifi, Wire)):
        for side in sides:
            with self.subTest(side=side.name, script=script):
                r = side.run(self.exe[side], script)
                print("%-5s %-90s forced %s restart %s" % (side.name, script, r["FORCEDAT"], r["RESTART"]))
                self.assertTrue(getattr(side, want)(r), "%s: forced at %s, restart %s\n%s" % (want, r["FORCEDAT"], r["RESTART"], r.get("OUT", "")[-2000:]))

    # page and MQTT both dead
    def test_every_request_is_refused_and_mqtt_is_off_or_not_connected(self):
        for script in (SWITCHED_OFF, NOT_CONNECTED, "mqtt=0," + REFUSED + PIECES + HOUR, "broker=0," + REFUSED + PIECES + HOUR):
            self.both(script, "acts")

    def test_connected_but_no_memory_for_a_value(self):
        for script in (NO_ROOM, SMALL_PIECES, LITTLE_IN_TOTAL):
            self.both(script, "acts")

    def test_with_psram_no_value_goes_out_under_3072_bytes(self):
        self.both(PSRAM_CRITICAL, "acts")

    def test_one_refused_request_in_110_seconds_is_enough(self):
        self.both(RARE, "acts")

    def test_no_answer_and_mqtt_off(self):
        self.both("mqtt=0," + ASKED + LARGER_PIECES + HOUR, "acts")

    # the page is dead, MQTT can send
    def test_with_psram_and_mqtt_connected_nothing_happens(self):
        self.both(PSRAM_ROOM, "rests")
        self.both("psram=1," + ASKED + LARGER_PIECES + HOUR, "rests")

    def test_pieces_large_enough_for_a_value(self):
        self.both(STILL_SENDING, "rests")

    # the page is dead, but the gateway does something
    def test_an_mqtt_message_every_minute(self):
        self.both("answer=60," + REFUSED + LOW + HOUR, "rests")

    # nobody asks
    def test_no_request_no_judgement(self):
        self.both("mqtt=0," + PIECES + HOUR, "rests")
        self.both(LOW + HOUR, "rests")

    def test_requests_that_stop_after_the_seventh_check(self):
        # the checks of the cable run 30 s, 90 s, ... after the first refusal: the seventh after 390 s, the eighth after 450 s
        self.both("run=30,mqtt=0," + REFUSED + PIECES + "run=300,refuse=0,run=1800", "rests", (Wire,))
        self.both("run=30,mqtt=0," + REFUSED + PIECES + "run=345,refuse=0,run=1800", "acts", (Wire,))   # else the line above proves nothing
        self.both("mqtt=0," + REFUSED + PIECES + "until=5,refuse=0,run=1800", "rests", (Wifi,))          # two more in the 120 s after the last one

    def test_an_old_refusal_does_not_look_new_after_checks_that_were_skipped(self):
        self.both(OLD_REFUSAL, "rests", (Wifi,))

    # MQTT comes and goes
    def test_mqtt_that_is_back_for_one_check_starts_the_count_again(self):
        script = "psram=1,broker=0,run=30," + REFUSED + PIECES + "run=370,broker=1,run=60,broker=0,"      # back at the seventh check
        r = Wire.run(self.exe[Wire], script + HOUR)
        again = [t for t, e in r["EV"] if e == "broker=0"][-1]
        self.assertEqual((r["RESTART"] or ("", ""))[1], WIRE_REASON)
        self.assertTrue(415 <= r["RESTART"][0] - again <= 485, "%s after %d" % (r["RESTART"], again))
        r = Wifi.run(self.exe[Wifi], "psram=1,broker=0," + REFUSED + PIECES + "until=6,broker=1,run=65,broker=0," + HOUR)
        again = [t for t, e in r["EV"] if e == "broker=0"][-1]
        self.assertGreaterEqual(r["FORCEDAT"][0] - again, 415, "the six checks from before still counted")

    def test_free_memory_that_moves_around_3072_bytes_never_leads_to_a_restart(self):
        for first, second in ((CRITICAL, JUST_ABOVE), (JUST_ABOVE, CRITICAL)):   # at the eighth check MQTT can send, or it cannot
            script = "psram=1," + REFUSED + (first + "run=60," + second + "run=60,") * 30 + "run=1"
            r = Wire.run(self.exe[Wire], script)
            self.assertTrue(Wire.rests(r), r["OUT"][-2000:])
            r = Wifi.run(self.exe[Wifi], script)
            print("WiFi  around 3072 B, first %s forced %s restart %s" % (first, r["FORCEDAT"], r["RESTART"]))
            self.assertIsNone(r["RESTART"])


ASK = "  return asked && !mqttCanSend();\n"
GATES = "getHeapHealth() != HEAP_CRITICAL && mqttHasRoom(256, false)"
NOTE = "  webRefusedNote();      // ADR-403: the same\n"
# name: (changes, sides, script, what the real code does)
VARIANTS = {
    "MQTT is not asked": ([(ASK, "  return asked;\n")], (Wifi, Wire), PSRAM_ROOM, "rests"),
    "MQTT is asked only for a refused request": ([(ASK, "  return restRequestWithin(WIFI_APP_PROGRESS_MS) || (asked && !mqttCanSend());\n")],
                                                 (Wifi, Wire), STILL_SENDING, "rests"),
    "connected is enough": ([(GATES, "true")], (Wifi, Wire), NO_ROOM, "acts"),
    "almost no memory is not seen": ([("getHeapHealth() != HEAP_CRITICAL && ", "")], (Wifi, Wire), PSRAM_CRITICAL, "acts"),
    "the limit of the library is not seen": ([("std::max<uint32_t>(need + PUBLISH_BLOCK_ROOM, EMC_MIN_FREE_MEMORY)", "need + PUBLISH_BLOCK_ROOM")],
                                             (Wifi, Wire), SMALL_PIECES, "acts"),
    "the total is not looked at": ([("mqttHasRoom(256, false)", "mqttHasRoom(256, true)")], (Wifi, Wire), LITTLE_IN_TOTAL, "acts"),
    "switched off is not seen": ([("settings.mqtt.bEnable && mqttIsConnected()", "mqttIsConnected()")], (Wifi, Wire), SWITCHED_OFF, "acts"),
    "not connected is not seen": ([("settings.mqtt.bEnable && mqttIsConnected()", "settings.mqtt.bEnable")], (Wifi, Wire), NOT_CONNECTED, "acts"),
    "a refused request does not count": ([(NOTE, "")], (Wifi, Wire), SMALL_PIECES, "acts"),
    "a refused request counts for 60 s": ([("millis() - webRefusedMs) < WIFI_APP_PROGRESS_MS", "millis() - webRefusedMs) < WIFI_WITNESS_WINDOW_MS")],
                                          (Wifi, Wire), RARE, "acts"),
    "a refused request counts for ever": ([(" && (uint32_t)(millis() - webRefusedMs) < WIFI_APP_PROGRESS_MS", "")], (Wire,),
                                          "run=30,mqtt=0," + REFUSED + PIECES + "run=300,refuse=0,run=1800", "rests"),
    "a refused request gets the time of the check": ([(NOTE, ""), ("static bool webAskedAndMqttStuck()\n{\n", "static bool webAskedAndMqttStuck()\n{\n  webRefusedNote();\n")],
                                                     (Wifi,), OLD_REFUSAL, "rests"),
}


class Variants(unittest.TestCase):
    def test_each_wrong_variant_is_red_and_the_code_is_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = {side: build(side, tmp, "good_" + side.__name__) for side in (Wifi, Wire)}

            def one(job):
                i, name, side, pairs, script, want = job
                if not getattr(side, want)(side.run(good[side], script)):
                    return "%s, %s: the real code fails this check" % (name, side.name)
                r = side.run(build(side, tmp, "v%d_%s" % (i, side.__name__), *pairs), script)
                if getattr(side, want)(r):
                    return "%s, %s: not noticed" % (name, side.name)
                if want == "acts" and r["RESTART"] and r["RESTART"][1] == side.reason:
                    return "%s, %s: red, but the rule still restarts it: %s" % (name, side.name, r["RESTART"])
                if want == "rests" and not (r["RESTART"] and r["RESTART"][1] == side.reason) and not (side is Wifi and r["FORCEDAT"]):
                    return "%s, %s: red for another reason: %s" % (name, side.name, r["RESTART"])
                print("VARIANT %-45s %-5s wrong: forced %s restart %s" % (name, side.name, r["FORCEDAT"], r["RESTART"]))
                return None

            jobs = [(i, name, side, pairs, script, want) for i, (name, (pairs, sides, script, want)) in enumerate(VARIANTS.items()) for side in sides]
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual([w for w in pool.map(one, jobs) if w], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
