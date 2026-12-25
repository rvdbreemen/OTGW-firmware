#!/usr/bin/env python3
"""TASK-3790: eth_traffic_log in device/info. When was the last real traffic on the network cable, and what was the longest time in
which the router answered our check while MQTT, the web server and port 25238 had none? Count only: nothing acts on it.

The program of test_eth_dead_recovery_3628.py: the REAL Ethernet.ino, networkStuff.ino and EthChipReset.h run against a model of the
chip, the driver, lwIP and WiFi. The three time stamps come from the model; in the firmware they are state.mqtt.iLastConnectedMs,
restLastRequestMs() and otgwStreamLastRxMs(), the same three that the stored record of a dead cable uses.

Class Decisions runs the code with and without the new call: every restart, chip reset and change of network must stay the same.
Class WrongRegisters: eth_chip_bad after a reset for a link without an address. It is only written down as well.
Class HeldBack: reset_low_heap in eth_link_log, the resets of that kind that had to wait for memory. Only written down too.
Class Variants breaks the code in one place at a time; each variant must turn its check red.

Not covered: a real W5500. Our bench has no gateway with a cable.
Run: python tests/test_eth_traffic_log_3790.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eth_dead_recovery_3628 as er  # noqa: E402

KEYS = ["mqtt", "web", "port25238", "answered", "quiet", "ended"]
HOUR = 3600
ALIVE = "boot=0,run=300,"
UNUSED = "broker=0,"          # the broker is away and nobody asks for anything
CALL = "  ethLogTraffic(log,"
# The cable is out for a moment, WiFi takes over and the cable comes back: less than 150 s between two answers of the router.
SHORT_BREAK = [ALIVE + UNUSED + "run=%d,cable=0,run=15,cable=1,run=600" % s for s in range(600, 660, 10)]


def traffic(r):
    lines = [ln.split("|", 1)[1] for ln in r["OUT"].splitlines() if ln.startswith("LOGTRAFFIC|")]
    assert len(lines) == 1, "no eth_traffic_log\n" + r["OUT"][-1200:]
    d = dict(x.split("=") for x in lines[0].split())
    assert list(d) == KEYS, lines[0]
    return {k: int(v) if v.isdigit() else v for k, v in d.items()}


def near(value, want, margin=6):
    """Seconds; a look comes every 5 s."""
    return isinstance(value, int) and want - margin <= value <= want + margin


def held(r):
    """(checks, uptime of the last one)"""
    lines = [ln.split("|", 1)[1] for ln in r["OUT"].splitlines() if ln.startswith("LOGLINK|")]
    assert len(lines) == 1, "no eth_link_log\n" + r["OUT"][-1200:]
    d = dict(x.split("=") for x in lines[0].split())
    assert "reset_low_heap" in d, lines[0]
    return tuple(int(x) for x in d["reset_low_heap"].split("@"))


def at(r, step):
    """Uptime at which a step of the script ran."""
    return [s for s, e in r["EV"] if e == step][-1]


class Base(er.Base):
    def log(self, script, **kw):
        return traffic(self.go(script, **kw))


class Ages(Base):
    def test_a_unit_that_works(self):
        d = self.log(ALIVE + "poll=5,bytes=10,run=600")
        self.assertTrue(near(d["mqtt"], 0) and near(d["web"], 0) and near(d["port25238"], 5, 10), d)
        self.assertLessEqual(d["answered"], 66)

    def test_never_is_not_zero(self):
        d = self.log("traffic=0,boot=0,run=600")
        self.assertEqual([d[k] for k in KEYS], ["never", "never", "never", "never", 0, "never"])

    def test_mqtt_that_is_switched_off(self):
        self.assertEqual(self.log("mqtt=0," + ALIVE + "run=60")["mqtt"], "off")

    def test_the_times_grow_while_the_router_answers(self):
        d = self.log(ALIVE + "poll=5,bytes=5,run=60,poll=0,bytes=0,broker=0,run=1800")
        for k in KEYS[:3]:
            self.assertTrue(near(d[k], 1800), (k, d))
        self.assertLessEqual(d["answered"], 66)

    def test_each_kind_sets_only_its_own_time(self):
        for on, off, key in (("broker=1", "broker=0", "mqtt"), ("poll=5", "poll=0", "web"), ("bytes=5", "bytes=0", "port25238")):
            with self.subTest(key):
                d = self.log(ALIVE + "poll=5,bytes=5,run=60,poll=0,bytes=0,broker=0,run=900,%s,run=30,%s,run=300" % (on, off))
                self.assertTrue(near(d.pop(key), 300), (key, d))
                rest = [d[k] for k in KEYS[:3] if k != key]
                self.assertTrue(all(near(v, 1230) for v in rest), (key, d))


class Quiet(Base):
    def test_the_stretch_grows_and_ends_now(self):
        d = self.log(ALIVE + UNUSED + "run=%d" % HOUR)
        self.assertTrue(near(d["quiet"], HOUR, 75), d)     # up to the last answer, one a minute
        self.assertLessEqual(d["ended"], 66)

    def test_it_is_still_there_after_the_trouble(self):
        d = self.log(ALIVE + UNUSED + "run=%d,broker=1,poll=5,run=1200" % HOUR)
        self.assertTrue(near(d["quiet"], HOUR, 75), d)
        self.assertTrue(near(d["ended"], 1200, 75), d)
        self.assertTrue(near(d["mqtt"], 0), d)

    def test_a_shorter_one_does_not_replace_it(self):
        d = self.log(ALIVE + UNUSED + "run=%d,broker=1,run=60,broker=0,run=900" % HOUR)
        self.assertTrue(near(d["quiet"], HOUR, 75), d)
        self.assertTrue(near(d["ended"], 960, 75), d)

    def test_each_kind_of_traffic_ends_it(self):
        for on, off in (("broker=1", "broker=0"), ("poll=5", "poll=0"), ("bytes=5", "bytes=0")):
            with self.subTest(on):
                d = self.log(ALIVE + UNUSED + "run=1200,%s,run=10,%s,run=1200" % (on, off))
                self.assertTrue(near(d["quiet"], 1200, 75), d)

    def test_a_unit_that_works_has_no_long_one(self):
        self.assertEqual(self.log(ALIVE + "run=%d" % HOUR)["quiet"], 0)     # MQTT is connected all the time

    def test_a_silent_cable_is_not_quiet(self):
        """The router does not answer either: that is a dead cable, and the check deals with it."""
        d = self.log(ALIVE + UNUSED + "gwpings=0,run=400")
        self.assertLessEqual(d["quiet"], 75, d)

    def test_one_missed_answer_does_not_end_it(self):
        d = self.log(ALIVE + UNUSED + "run=900,gwpings=0,run=60,gwpings=1,run=900")
        self.assertTrue(near(d["quiet"], 1860, 75), d)


class OnWifi(Base):
    def test_traffic_over_wifi_does_not_count(self):
        d = self.log(ALIVE + "poll=5,bytes=5,run=60,cable=0,run=900", stored=1, up=1)
        for k in KEYS[:3]:
            self.assertTrue(near(d[k], 900, 12), (k, d))

    def test_no_stretch_goes_on_over_wifi(self):
        for script in SHORT_BREAK:
            r = self.go(script, stored=1, up=1)
            self.assertEqual((r["STATE"]["wired"], len(r["SWITCH"])), (1, 1), r["OUT"][-1500:])     # it was on WiFi, and is back
            self.assertLess(traffic(r)["quiet"], 750, traffic(r))


# the cable is plugged in, the link comes up and no address follows; the reset comes after 60 s of that
NO_ADDRESS = "link=0,boot=0,run=60,stays=1,fault=%d,cable=1,run=40," % 5      # 5: CHIP_TX_STUCK, nothing goes out
PHYCFGR, SN_RXBUF = "reg=%d," % (0x2E << 8), "reg=%d," % (1 << 16 | 0x1E << 8 | 2)      # not set up; 2 KB where the driver sets 16
NOTE = "  r.badRegisters = ethChipTake(linkUp).bad;"


class WrongRegisters(Base):
    """A reset for a link without an address (trigger 4) shows how the chip was set up just before it."""

    def chip(self, script, exe=None):
        r = er.run(exe or self.exe, NO_ADDRESS + script + "run=60")
        self.assertEqual((r["CHIP"]["resets"], r["CHIP"]["last"]), (1, 4), r["OUT"][-1500:])
        return r["CHIP"]["bad"]

    def test_the_registers_that_were_wrong_are_shown(self):
        self.assertEqual([self.chip(x) for x in ("", PHYCFGR, SN_RXBUF, PHYCFGR + SN_RXBUF)], [0, 2, 16, 18])

    def test_without_the_line_nothing_is_shown(self):
        line = next((ln for ln in er.NET.splitlines(True) if ln.startswith(NOTE)), "")
        self.assertEqual(er.NET.count(line) if line else 0, 1, "the line that writes the registers down")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.chip(PHYCFGR, er.build(er.ETH, er.NET.replace(line, ""), tmp, "w")), 0)


# The cable was in use and comes back without an address while memory is low: the restart of ADR-400 comes 3 minutes later.
CAME_BACK = ALIVE + "stays=1,fault=5,cable=0,run=40,heap=1,cable=1,run=%d,poll=0"
WRITES = "ethLogResetHeld(r.log, platformUptimeSeconds()); "


class HeldBack(Base):
    """reset_low_heap: a reset for a link without an address was due, and only the low memory held it back."""

    def test_every_check_counts_while_it_waits(self):
        r = self.go(NO_ADDRESS + "heap=1,run=120,poll=0")
        n, last = held(r)
        self.assertEqual(r["CHIP"]["resets"], 0, r["OUT"][-1500:])
        self.assertTrue(17 <= n <= 21, (n, last))                      # 160 s with a link, the first 60 s are the normal wait
        self.assertTrue(near(last, at(r, "poll=0")), (n, last, at(r, "poll=0")))

    def test_it_is_still_there_after_the_reset(self):
        r = self.go(NO_ADDRESS + "heap=1,run=120,heap=0,run=60")
        n, last = held(r)
        self.assertEqual((r["CHIP"]["resets"], r["CHIP"]["last"]), (1, 4), r["OUT"][-1500:])
        self.assertTrue(17 <= n <= 21 and near(last, at(r, "heap=0")), (n, last))

    def test_never_when_memory_is_not_the_reason(self):
        for name, script, kw, resets in (
                ("enough memory", NO_ADDRESS + "run=60", {}, 1),
                ("the driver stands still", NO_ADDRESS + "heap=1,driver=0,run=120", {}, 0),
                ("the network thread is stuck", NO_ADDRESS + "heap=1,lwipstuck=1,run=120", {}, 0),
                ("no cable", ALIVE + "heap=1,cable=0,run=300", dict(stored=1, up=1), 0),
                ("less than 60 s", NO_ADDRESS + "heap=1,run=10", {}, 0)):
            with self.subTest(name):
                r = self.go(script, **kw)
                self.assertEqual((held(r), r["CHIP"]["resets"]), ((0, 0), resets), r["OUT"][-1500:])

    def test_not_when_the_restart_comes_first(self):
        """From 2 minutes on no reset starts any more, whatever the memory: the restart follows at 3 minutes."""
        for stored in (0, 1):
            r = self.go(CAME_BACK % 170, stored=stored)
            n, last = held(r)
            self.assertIsNone(r["RESTART"], r["OUT"][-1500:])
            self.assertTrue(10 <= n <= 13, (n, last))
            self.assertTrue(110 <= last - at(r, "cable=1") <= 126, (n, last, at(r, "cable=1")))

    def test_writing_it_down_changes_nothing_else(self):
        self.assertEqual(er.NET.count(WRITES), 1, "the call is not there")
        strip = lambda x: [ln for ln in x.splitlines() if not ln.startswith("LOGLINK|")]   # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            without = er.build(er.ETH, er.NET.replace(WRITES, ""), tmp, "w")
            for script, kw in ((NO_ADDRESS + "heap=1,run=120,heap=0,run=900", {}), (CAME_BACK % 600, dict(stored=1)), (CAME_BACK % 600, {})):
                a, b = er.run(self.exe, script, **kw)["OUT"], er.run(without, script, **kw)["OUT"]
                self.assertEqual(strip(a), strip(b), script)

    def test_each_wrong_variant_is_seen(self):
        header = (er.dl.FW_DIR / "EthChipReset.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        due = "  w.lowHeap = chipMayBeRead && !lwipSlow && !heapHealthy;"
        late = next((ln for ln in er.NET.splitlines(True) if "too late, the restart comes first" in ln), "?")
        note = next((ln for ln in er.NET.splitlines(True) if WRITES in ln), "?")
        with tempfile.TemporaryDirectory() as tmp:
            for i, (name, where, old, new, script, right) in enumerate((
                    ("the driver is not asked", "H", due, "  w.lowHeap = !lwipSlow && !heapHealthy;",
                     NO_ADDRESS + "heap=1,driver=0,run=120", lambda r: held(r) == (0, 0)),
                    ("the network thread is not asked", "H", due, "  w.lowHeap = chipMayBeRead && !heapHealthy;",
                     NO_ADDRESS + "heap=1,lwipstuck=1,run=120", lambda r: held(r) == (0, 0)),
                    ("it goes on without a cable", "H", "{\n  w.lowHeap = false;\n", "{\n",
                     NO_ADDRESS + "heap=1,run=60,cable=0,run=120", lambda r: held(r)[0] > 0 and held(r)[1] <= at(r, "cable=0") + 10),
                    ("the time of the first one", "H", "  l.resetHeldS = nowS;", "  if (!l.resetHeldS) l.resetHeldS = nowS;",
                     NO_ADDRESS + "heap=1,run=120,poll=0", lambda r: near(held(r)[1], at(r, "poll=0"))),
                    ("the restart does not come first", "N", late + note, note + late,
                     CAME_BACK % 170, lambda r: held(r)[1] <= at(r, "cable=1") + 126))):
                with self.subTest(name):
                    text = header if where == "H" else er.NET
                    self.assertEqual(text.count(old), 1, old)
                    exe = build_variant(text.replace(old, new), where, tmp, "h%d" % i)
                    self.assertTrue(right(er.run(self.exe, script)), "the real code")
                    self.assertFalse(right(er.run(exe, script)), "not seen")


UNIT = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "@HDR@"
static int bad = 0;
static void check(const char *what, bool ok) { if (!ok) { bad++; printf("WRONG %s\n", what); } }
int main() {
  char t[ETH_LOG_TEXT_SIZE];
  EthLog l = {};
  uint32_t ms[ETH_LOG_TRAFFIC_KINDS] = {0xFFFFF000u, 0xFFFFF000u, 0xFFFFF000u};
  uint32_t s = 4294963u;                       // millis() wraps after this many seconds, the uptime does not
  l.answeredS = s; ethLogTraffic(l, s, ms, true);
  for (int i = 1; i <= 100; i++) {             // MQTT goes on over the wrap, the other two stop before it
    s += 5; ms[0] += 5000; l.answeredS = s; ethLogTraffic(l, s, ms, true);
  }
  l.readS = s; l.mqttOn = true; ethLogTrafficText(t, sizeof(t), l);
  check("the wrap of millis()", !strcmp(t, "mqtt=0 web=500 port25238=500 answered=0 quiet=0 ended=never"));
  printf("%s\n", t);
  for (int i = 1; i <= 100; i++) { s += 5; l.answeredS = s; ethLogTraffic(l, s, ms, true); }
  l.readS = s; ethLogTrafficText(t, sizeof(t), l);
  check("quiet after the wrap", !strcmp(t, "mqtt=500 web=1000 port25238=1000 answered=0 quiet=495 ended=0"));
  printf("%s\n", t);
  EthLog big = {};
  big.readS = 0xFFFFFFFFu; big.mqttOn = true; big.answeredS = big.quietEndS = 1; big.quietS = 0xFFFFFFFFu;
  for (auto &v : big.trafficS) v = 1;
  ethLogTrafficText(t, sizeof(t), big);
  check("the text fits", strlen(t) + 1 < sizeof(t) && strstr(t, "ended=4294967294"));
  for (long i = 1; i <= 70000; i++) ethLogResetHeld(big, 0xFFFFFFFFu);
  big.lowHeapS = big.lowestHeap = big.toWifiS = big.answeredS = 0xFFFFFFFFu;
  ethLogLinkText(t, sizeof(t), big);
  check("the number of checks stops at its end and the text fits", strlen(t) + 1 < sizeof(t) && strstr(t, "reset_low_heap=65535@4294967295"));
  return bad;
}
'''


class Header(unittest.TestCase):
    def test_the_wrap_of_millis_and_the_longest_text(self):
        import subprocess
        for name in ("ethLogTraffic(", "ethLogResetHeld("):
            self.assertIn(name, (er.dl.FW_DIR / "EthChipReset.h").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "u.cpp"
            cpp.write_text(UNIT.replace("@HDR@", (er.dl.FW_DIR / "EthChipReset.h").as_posix()), encoding="utf-8")
            exe = er.dl.compile_cpp(cpp, Path(tmp) / "u.exe")
            if exe is None:
                self.fail("the unit program does not compile")
            r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual((r.returncode, "WRONG" in r.stdout), (0, False), r.stdout + r.stderr)


# Scripts in which the check of the cable does something. (script, arguments)
ACTIONS = [
    (ALIVE + "traffic=0,run=1800", dict(stored=1, up=1)),                       # dead cable, stored WiFi in reach
    (ALIVE + "traffic=0,run=1800", dict(stored=1, up=0)),
    (ALIVE + "traffic=0,run=1800", dict()),                                     # no stored WiFi: a restart
    (ALIVE + "traffic=0,run=3600", dict(soft=1, count=3)),                      # at the limit
    (ALIVE + "poll=5,maxblock=2048,run=900", dict()),                           # ADR-399
    (ALIVE + "broker=0,run=7200", dict(stored=1, up=1)),                        # the state that this field is about: nothing happens
    (ALIVE + "cable=0,run=300,cable=1,run=600", dict(stored=1, up=1)),
    (ALIVE + "lease=0,run=1200", dict()),
] + [(ALIVE + "fault=%d,run=1800" % f, dict(stored=s, up=s)) for f in (1, 2, 3, 4, 5) for s in (0, 1)]


class Decisions(Base):
    def test_the_same_with_and_without_the_counting(self):
        self.assertEqual(er.ETH.count(CALL), 1, "the call is not there")
        line = next(ln for ln in er.ETH.splitlines(True) if ln.startswith(CALL))
        with tempfile.TemporaryDirectory() as tmp:
            without = er.build(er.ETH.replace(line, ""), er.NET, tmp, "w")
            acted = 0
            for script, kw in ACTIONS:
                a, b = er.run(self.exe, script, **kw)["OUT"], er.run(without, script, **kw)["OUT"]
                strip = lambda t: [ln for ln in t.splitlines() if not ln.startswith("LOGTRAFFIC|")]   # noqa: E731
                self.assertEqual(strip(a), strip(b), script)
                acted += any(ln.startswith(("RESTART|", "PIN|write", "SWITCH|")) for ln in a.splitlines())
        self.assertGreaterEqual(acted, 8, "hardly anything happens in these scripts, so this proves nothing")

    def test_nothing_else_reads_the_new_values(self):
        """Only the two functions of the header and the copy for device/info use them."""
        import re
        for path in sorted(er.dl.FW_DIR.glob("*.ino")) + sorted(er.dl.FW_DIR.glob("*.h")) + sorted(er.dl.FW_DIR.glob("*.cpp")):
            text = path.read_text(encoding="utf-8", errors="replace")
            if path.name == "EthChipReset.h":
                a, b = text.index("struct EthLog {"), text.index("struct EthLog {")
                b = text.index("};", a)
                text = text[:a] + text[b:]
                for name in ("ethLogTraffic(", "ethLogTrafficText("):
                    self.assertIn("static inline void " + name, text)
                    i = text.index("static inline void " + name)
                    text = text[:i] + text[text.index("\n}\n", i):]
            self.assertEqual(re.findall(r"\b(?:trafficMs|trafficS|quietFromS|quietS|quietEndS)\b", text), [], path.name)


class Document(unittest.TestCase):
    def test_the_api_document_and_device_info_name_the_field(self):
        doc = " ".join((er.dl.FW_DIR.parent.parent / "docs" / "api" / "openapi.yaml").read_text(encoding="utf-8").split())
        self.assertIn("`eth_traffic_log`", doc)
        for key in KEYS:
            self.assertIn("`%s`" % key, doc.split("`eth_traffic_log`", 1)[1][:1800], key)
        self.assertIn("`reset_low_heap`", doc.split("`eth_link_log`:", 1)[1][:500])
        self.assertIn('je.field(F("eth_traffic_log"), (const char *)text);', (er.dl.FW_DIR / "restAPI.ino").read_text(encoding="utf-8"))


# name: (file, old, new, script, arguments, check that the real code passes)
OUT_LONG = ALIVE + UNUSED + "run=%d" % HOUR
VARIANTS = {
    "one stamp for all": ("H", "l.trafficS[i] = nowS;", "for (auto &v : l.trafficS) v = nowS;",
                          ALIVE + "run=60,broker=0,poll=5,run=600", {}, lambda d: near(d["mqtt"], 600)),
    "traffic over WiFi counts": ("H", "    if (!wired) continue;\n", "", ALIVE + "poll=5,run=60,cable=0,run=900", dict(stored=1, up=1),
                                 lambda d: near(d["web"], 900, 12)),
    "WiFi traffic is seen on the way back": ("H", "    l.trafficMs[i] = stampsMs[i];\n    if (!wired) continue;\n",
                                             "    if (!wired) continue;\n    l.trafficMs[i] = stampsMs[i];\n",
                                             ALIVE + UNUSED + "cable=0,run=300,poll=5,run=60,poll=0,run=60,cable=1,run=600", dict(stored=1, up=1),
                                             lambda d: d["web"] == "never"),
    "traffic does not end the stretch": ("H", "if (traffic || !answers)", "if (!answers)", ALIVE + "poll=5,run=1200", {}, lambda d: d["quiet"] == 0),
    "a silent router goes on": ("H", "if (traffic || !answers)", "if (traffic)",
                                ALIVE + UNUSED + "run=60,gwpings=0,run=300,gwpings=1,run=60", {}, lambda d: d["quiet"] < 200),
    "one missed answer ends it": ("H", "#define ETH_LOG_ANSWER_GAP_S   150", "#define ETH_LOG_ANSWER_GAP_S   90",
                                  ALIVE + UNUSED + "run=900,gwpings=0,run=60,gwpings=1,run=900", {}, lambda d: near(d["quiet"], 1860, 75)),
    "before the first answer": ("H", "l.answeredS != 0 && ", "", "broker=0,boot=0,run=90", {}, lambda d: d["quiet"] == 0),
    "an answer from before the stretch": ("H", "l.answeredS <= l.quietFromS || ", "", "boot=0,run=310,broker=0,run=30", {}, lambda d: d["quiet"] == 0),
    "the stretch goes on over WiFi": ("H", "answers = wired && ", "answers = ", SHORT_BREAK, dict(stored=1, up=1), lambda d: d["quiet"] < 750),
    "the last one and not the longest": ("H", "l.answeredS <= l.quietFromS || l.answeredS - l.quietFromS <= l.quietS", "l.answeredS <= l.quietFromS",
                                         OUT_LONG + ",broker=1,run=60,broker=0,run=900", {}, lambda d: near(d["quiet"], HOUR, 75)),
    "never is zero": ("H", "  if (atS == 0) snprintf(out, sizeof(out), \"never\");\n  else ", "  ", "traffic=0,boot=0,run=600", {},
                      lambda d: d["web"] == "never"),
    "MQTT off is not said": ("H", "l.mqttOn ? mqtt : \"off\"", "mqtt", "mqtt=0," + ALIVE + "run=60", {}, lambda d: d["mqtt"] == "off"),
    "web and MQTT are exchanged": ("E", "{ state.mqtt.iLastConnectedMs, restLastRequestMs(),", "{ restLastRequestMs(), state.mqtt.iLastConnectedMs,",
                                   ALIVE + "run=60", {}, lambda d: d["web"] == "never"),
    "only looked at when the chip may be read": ("E", "  ethLogTraffic(log, nowS, traffic,", "  if (!ethResetBusy() && ethChipMayRead()) ethLogTraffic(log, nowS, traffic,",
                                                 ALIVE + UNUSED + "run=60,driver=0,poll=5,run=300", {}, lambda d: near(d["web"], 0)),
}


class Variants(unittest.TestCase):
    def test_each_wrong_variant_is_red_and_the_code_is_green(self):
        header = (er.dl.FW_DIR / "EthChipReset.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        with tempfile.TemporaryDirectory() as tmp:
            good = er.build(er.ETH, er.NET, tmp, "good")
            for i, (name, (where, old, new, script, kw, judge)) in enumerate(VARIANTS.items()):
                with self.subTest(name):
                    text = header if where == "H" else er.ETH
                    self.assertEqual(text.count(old), 1, old)
                    exe = build_variant(text.replace(old, new), where, tmp, i)
                    scripts = script if isinstance(script, list) else [script]
                    right, wrong = ([traffic(er.run(x, one, **kw)) for one in scripts] for x in (good, exe))
                    self.assertTrue(all(map(judge, right)), "the real code: %s" % right)
                    self.assertFalse(all(map(judge, wrong)), "not seen: %s" % wrong)


def build_variant(text, where, tmp, i):
    if where in "EN":
        return er.build(*((text, er.NET) if where == "E" else (er.ETH, text)), tmp, "v%s" % i)
    path = er.dl.FW_DIR / "EthChipReset.h"
    own = Path(tmp) / ("EthChipReset_%s.h" % i)
    own.write_text(text, encoding="utf-8")
    program = er.program(er.ETH, er.NET)
    assert path.as_posix() in program, "the program does not include the header by its path"
    cpp = Path(tmp) / ("v%s.cpp" % i)
    cpp.write_text(program.replace(path.as_posix(), own.as_posix()), encoding="utf-8")
    exe = er.dl.compile_cpp(cpp, Path(tmp) / ("v%s.exe" % i))
    assert exe is not None, "the variant does not compile"
    return exe


if __name__ == "__main__":
    unittest.main(verbosity=2)
