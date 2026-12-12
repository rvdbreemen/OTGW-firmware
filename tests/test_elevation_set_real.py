#!/usr/bin/env python3
"""TASK-3430 AC2 and AC3: the sun elevation never reaches the remote telemetry record as a number; the record holds "set". HOST evidence.

What runs, said plainly. RemoteTelemetryDevice.h cannot be compiled on the host as a whole (FreeRTOS, WiFi, TLS). This test cuts the REAL text of
the pieces that decide the question out of the firmware files and compiles them with small stubs (tests/elevation_set_real.cpp):
  RemoteTelemetryDevice.h   remoteTelemetryEvMqttPub(), remoteTelemetryEvMqttIn(), remoteTelemetryPrepareMqtt(), the constants and the
                            RemoteTelemetryEvN event encoder
  localRecording.h          included whole: diagPrepareMqtt() and everything it calls
  RemoteTelemetryCodec.h    included whole: rtel::Buf and rtel::Recorder, the real record writer
NOT run here: the recorder's lock and the task it runs in, the uploader, the word list of the scrub (stubbed empty; the address, e-mail and host
patterns still run), the DEBUG macros. The path from the MQTT callback to remoteTelemetryEvMqttIn() and from sendMQTTData() to
remoteTelemetryEvMqttPub() is source-checked in tests/test_remote_telemetry_location_leak.py, not run. The step that closes the rest is the bench.

AC2: for each case the topic and value the real functions put into the event are read back from the payload they built.
AC3: a synthetic day (a smooth elevation curve, a publish at every 0.1 degree change or 8 minutes, a Home Assistant command with 5 decimals
every minute, other topics in between) goes through the real functions and the real recorder; the closed records are decoded with
tools/remote-telemetry/otrec.py, the reference decoder. Every event is present, every elevation event carries "set", the 5-decimal command
values appear nowhere in the record bytes, and a control value of another topic does.

Red/green: OTGW_FW_DIR points at a copy of src/OTGW-firmware from before the fix; the elevation cases fail there (the number is in the record).
Run: python tests/test_elevation_set_real.py
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
sys.path.insert(0, str(HERE.parent / "tools" / "remote-telemetry"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402
import otrec  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware"))
CPP = HERE / "elevation_set_real.cpp"

TOPIC_PUB = "sat/solar_gain_sun_elevation"
TOPIC_CMD = "otgw-a1b2/set/otgw-a1b2/sat/sun_elevation"
EV_PUB, EV_IN = 14, 16


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def pieces(device):
    """The real text of the pieces, in the order the harness needs them."""
    parts = []
    m = re.search(r"static const size_t REMOTE_TELEMETRY_MQTT_VAL_CAP = \d+;\n", device)
    if m:
        parts.append(m.group(0))
    parts.append(cut(device, "static bool remoteTelemetryPrepareMqtt("))
    i = device.index("static const size_t REMOTE_TELEMETRY_EV_TEXT_MAX = 256;")
    end = "typedef RemoteTelemetryEvN<REMOTE_TELEMETRY_EV_SMALL> RemoteTelemetryEvS;\n"
    parts.append(device[i:device.index(end, i) + len(end)])
    parts.append(cut(device, "void remoteTelemetryEvMqttPub(const char *topic, const char *value) {"))
    parts.append(cut(device, "void remoteTelemetryEvMqttIn(const char *topic, const char *value, size_t n) {"))
    return "\n".join(parts)


def hx(s):
    b = s.encode() if isinstance(s, str) else s
    return b.hex() if b else "-"


class Run:
    """One harness build with its stdin script; parse() gives the EV, DP and REC lines."""

    def __init__(self, device_text, header_dir=None):
        self.out = Path(tempfile.mkdtemp(prefix="elevation_set_"))
        (self.out / "real_pieces.inc").write_text(pieces(device_text), encoding="utf-8")
        inc = [self.out] + ([header_dir] if header_dir else []) + [FW]
        header = read((Path(header_dir) if header_dir else FW) / "localRecording.h")
        self.cap_api = "diagRedactElevationValue" in header
        defines = [] if self.cap_api else ["NO_CAP_API"]
        self.exe = self.out / ("elev.exe" if sys.platform.startswith("win") else "elev")
        ok, log = host_cxx_build([CPP], self.exe, includes=inc, defines=defines, workdir=self.out)
        if not ok:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + log[-1800:])

    def go(self, lines):
        p = subprocess.run([str(self.exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or p.stderr:
            raise AssertionError("harness failed rc=%s %s" % (p.returncode, p.stderr[-300:]))
        return p.stdout.splitlines()


def leb(b, i):
    n = sh = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << sh
        sh += 7
        if not c & 0x80:
            return n, i


def texts(payload):
    """(topic, value) of an EV_MQTT_PUB or EV_MQTT_IN payload: two texts, each a LEB128 length and the bytes."""
    n, i = leb(payload, 0)
    top = payload[i:i + n].decode()
    i += n
    m, i = leb(payload, i)
    return top, payload[i:i + m].decode()


def one(run, kind, topic, value, t=1000):
    """Feeds one P or I command; returns (event type, topic, value, cut, lock, full)."""
    lines = run.go(["%s %d %s %s" % (kind, t, hx(topic), hx(value))])
    ev = [l.split(" ") for l in lines if l.startswith("EV ")][0]
    typ = int(ev[1])
    if typ == 0:
        return typ, None, None, int(ev[3]), int(ev[4]), int(ev[5])
    top, val = texts(bytes.fromhex(ev[2]))
    return typ, top, val, int(ev[3]), int(ev[4]), int(ev[5])


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_ = Run(read(FW / "RemoteTelemetryDevice.h"))

    def want(self, kind, topic, value, expect, typ):
        t, top, val, cut_, lock, full = one(self.run_, kind, topic, value)
        self.assertEqual(t, typ, "no event for %r" % topic)
        self.assertEqual(top, topic)
        self.assertEqual(val, expect, "%s %s: the record holds %r, expected %r" % (kind, topic, val, expect))
        return cut_, lock, full


class ElevationBecomesSet(Base):
    def test_publish_topic_in_every_form_of_value(self):
        for v in ("12.3", "-5.2", "45.0", "0.0", "-0.4", "90.0"):
            self.assertEqual(self.want("P", TOPIC_PUB, v, "set", EV_PUB)[0], 0, "a value of %d characters is not a cut" % len(v))

    def test_command_with_the_precision_home_assistant_sends(self):
        for v in ("12.34567", "-0.00001", "7", "5", "89.99999", "-12.5"):
            self.assertEqual(self.want("I", TOPIC_CMD, v, "set", EV_IN)[0], 0)

    def test_command_topic_variants_the_dispatcher_accepts(self):
        # the dispatcher reads the segment after sat/ with strcasecmp, skips empty levels and ignores what follows (MQTTstuff.ino 788-822)
        for top in ("otgw-a1b2/set/otgw-a1b2/SAT/SUN_ELEVATION", "otgw-a1b2/set/otgw-a1b2/sat/Sun_Elevation",
                    "otgw-a1b2/set/otgw-a1b2/sat/sun_elevation/x", "otgw-a1b2/set/otgw-a1b2/sat/sun_elevation/",
                    "otgw-a1b2/set/otgw-a1b2/sat//sun_elevation", "sat/sun_elevation"):
            self.want("I", top, "12.34567", "set", EV_IN)

    def test_publish_topic_variants(self):
        for top in ("sat/SOLAR_GAIN_SUN_ELEVATION", "otgw-a1b2/value/otgw-a1b2/sat/solar_gain_sun_elevation", "sat/solar_gain_sun_elevation/"):
            self.want("P", top, "12.3", "set", EV_PUB)

    def test_an_empty_value_stays_empty(self):
        self.want("I", TOPIC_CMD, "", "", EV_IN)

    def test_the_elevation_text_is_gone_from_the_payload(self):
        lines = self.run_.go(["I 1000 %s %s" % (hx(TOPIC_CMD), hx("17.40213"))])
        ev = [l for l in lines if l.startswith("EV ")][0].split(" ")
        self.assertNotIn(b"17.40213", bytes.fromhex(ev[2]))
        self.assertNotIn(b"17.4", bytes.fromhex(ev[2]))


class OtherTopicsKeepTheirValue(Base):
    def test_topics_that_are_not_an_elevation(self):
        cases = [("P", "sat/solar_gain", "1"), ("P", "sat/room_temp", "20.37"), ("I", "otgw-a1b2/set/otgw-a1b2/sat/solar_min_elevation", "10"),
                 ("P", "sat/xsun_elevation", "12.3"), ("P", "sat/sun_elevationx", "12.3"), ("P", "sat/solar_gain_sun_elevation_x", "12.3"),
                 ("P", "sat/solar_sun_elevation", "12.3"), ("I", "otgw-a1b2/set/otgw-a1b2/sat/target_temp", "21.43219")]
        for kind, top, v in cases:
            self.want(kind, top, v, v, EV_PUB if kind == "P" else EV_IN)

    def test_the_location_rule_is_unchanged(self):
        self.want("P", "sat/weather_lat", "10.12345", "10.10000", EV_PUB)
        self.want("I", "otgw-a1b2/set/otgw-a1b2/sat/weather_lon", "20.5678", "20.6000", EV_IN)


class CutCounterStillCounts(Base):
    def test_a_long_value_on_another_topic_counts_one_cut(self):
        cut_, lock, full = self.want("P", "sat/room_temp", "7" * 300, "7" * 256, EV_PUB)
        self.assertEqual((cut_, lock, full), (1, 0, 0))

    def test_a_long_value_on_an_elevation_topic_counts_one_cut_and_is_set(self):
        # the cut is judged before the redaction: 300 characters were cut to 256, then replaced by the 3 of "set"
        cut_, lock, full = self.want("I", TOPIC_CMD, "7" * 300, "set", EV_IN)
        self.assertEqual((cut_, lock, full), (1, 0, 0))

    def test_a_short_elevation_is_not_a_cut(self):
        # without the order fix this reads 1: k is 3 after "set", n is 4 for "12.3"
        self.assertEqual(self.want("P", TOPIC_PUB, "12.3", "set", EV_PUB), (0, 0, 0))
        self.assertEqual(self.want("I", TOPIC_CMD, "-12.34567", "set", EV_IN), (0, 0, 0))


class CapacityEdge(Base):
    def dp(self, cap, topic, value):
        if not self.run_.cap_api:
            self.skipTest("a tree without the capacity argument: the code before the fix")
        r = [l for l in self.run_.go(["D %d %s %s" % (cap, hx(topic), hx(value))]) if l.startswith("DP ")][0].split(" ")
        return int(r[1]), (bytes.fromhex(r[2]).decode() if r[2] != "-" else "")

    def test_room_for_the_word(self):
        self.assertEqual(self.dp(16, TOPIC_PUB, "5"), (3, "set"))
        self.assertEqual(self.dp(4, TOPIC_PUB, "5"), (3, "set"))

    def test_a_buffer_too_small_for_the_word_is_masked(self):
        self.assertEqual(self.dp(3, TOPIC_PUB, "12.3"), (4, "****"))
        self.assertEqual(self.dp(2, TOPIC_PUB, "5"), (1, "*"))

    def test_an_empty_value_needs_no_room(self):
        self.assertEqual(self.dp(1, TOPIC_PUB, ""), (0, ""))


def sun(minute):
    """A smooth synthetic day: lowest at 01:00, highest at 13:00 (made up; it is not the real sun formula)."""
    return 3.0 + 31.0 * math.sin(2 * math.pi * (minute - 420) / 1440.0)


class SyntheticDayStream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_ = Run(read(FW / "RemoteTelemetryDevice.h"))
        t0 = 1765500000000
        lines, cls.sent = [], []
        last, last_ms = None, None
        for sec in range(0, 86400, 30):               # a control pass every 30 s, as the firmware does
            e = sun(sec / 60.0)
            t = t0 + sec * 1000
            if last is None or abs(e - last) >= 0.1 or t - last_ms >= 8 * 60000:
                v = "%.1f" % e
                lines.append("P %d %s %s" % (t, hx(TOPIC_PUB), hx(v)))
                cls.sent.append((EV_PUB, TOPIC_PUB, v, "set"))
                last, last_ms = float(v), t
            if sec % 60 == 0:                          # Home Assistant: one value a minute with 5 decimals
                v = "%.5f" % (e + 0.00137 * ((sec // 60) % 7))
                lines.append("I %d %s %s" % (t + 500, hx(TOPIC_CMD), hx(v)))
                cls.sent.append((EV_IN, TOPIC_CMD, v, "set"))
            if sec % 300 == 0:
                lines.append("P %d %s %s" % (t + 700, hx("sat/room_temp"), hx("20.37")))
                cls.sent.append((EV_PUB, "sat/room_temp", "20.37", "20.37"))
            if sec % 600 == 0:
                lines.append("I %d %s %s" % (t + 800, hx("otgw-a1b2/set/otgw-a1b2/sat/solar_min_elevation"), hx("10")))
                cls.sent.append((EV_IN, "otgw-a1b2/set/otgw-a1b2/sat/solar_min_elevation", "10", "10"))
            if sec % 3600 == 0:
                lines.append("P %d %s %s" % (t + 900, hx("sat/weather_lat"), hx("10.12345")))
                cls.sent.append((EV_PUB, "sat/weather_lat", "10.12345", "10.10000"))
        # one control value of another topic with 5 decimals: the byte scan must see it
        lines.append("I %d %s %s" % (t0 + 86400000, hx("otgw-a1b2/set/otgw-a1b2/sat/target_temp"), hx("21.43219")))
        cls.sent.append((EV_IN, "otgw-a1b2/set/otgw-a1b2/sat/target_temp", "21.43219", "21.43219"))
        lines.append("E")
        out = cls.run_.go(lines)
        cls.recs = [(int(l.split(" ")[1]), bytes.fromhex(l.split(" ")[2])) for l in out if l.startswith("REC ")]
        cls.evlines = [l.split(" ") for l in out if l.startswith("EV ")]
        cls.decoded = []
        for t0r, payload in cls.recs:
            sec = otrec.unpack_mix(t0r, payload)
            cls.decoded += otrec.evt_decode(t0r, sec.get(otrec.SEC_EVT, b""))

    def same(self, got, want, what):
        """assertEqual for the long lists, without unittest's difflib: its diff of 2000 differing tuples runs for minutes."""
        if got == want:
            return
        bad = [i for i, (g, w) in enumerate(zip(got, want)) if g != w]
        i = bad[0] if bad else min(len(got), len(want))
        self.fail("%s: %d of %d differ (lengths %d and %d); first at %d: got %r, want %r" % (
            what, len(bad), len(want), len(got), len(want), i,
            got[i] if i < len(got) else None, want[i] if i < len(want) else None))

    def test_every_event_is_decoded_in_order(self):
        self.assertGreater(len(self.recs), 3, "the day must span several records")
        self.assertEqual(len(self.decoded), len(self.sent))
        self.same([(ty, f["topic"]) for _, ty, f in self.decoded], [(ty, top) for ty, top, _, _ in self.sent], "event order")

    def test_every_elevation_event_carries_set(self):
        got = [(ty, f["topic"], f["value"]) for _, ty, f in self.decoded if "elevation" in f["topic"] and "min" not in f["topic"]]
        want = [(ty, top, "set") for ty, top, _, w in self.sent if w == "set"]
        self.assertGreater(len(want), 1500)
        self.same(got, want, "elevation events")
        self.assertEqual({v for _, _, v in got}, {"set"})

    def test_no_numeric_elevation_remains_anywhere_in_the_record_bytes(self):
        blob = b"".join(p for _, p in self.recs)
        leaked = [v for ty, top, v, w in self.sent if w == "set" and ty == EV_IN and v.encode() in blob]
        self.assertEqual(leaked, [], "%d command values are in the record bytes" % len(leaked))

    def test_the_byte_scan_sees_text(self):
        blob = b"".join(p for _, p in self.recs)
        self.assertIn(b"21.43219", blob)
        self.assertIn(b"solar_min_elevation", blob)

    def test_other_topics_keep_their_value(self):
        got = [(ty, f["topic"], f["value"]) for _, ty, f in self.decoded if f["topic"] in ("sat/room_temp", "sat/weather_lat")
               or f["topic"].endswith("solar_min_elevation") or f["topic"].endswith("target_temp")]
        want = [(ty, top, w) for ty, top, _, w in self.sent if w != "set"]
        self.same(got, want, "other topics")

    def test_no_event_was_lost_or_counted_as_cut(self):
        self.assertTrue(all(l[3] == "0" and l[4] == "0" and l[5] == "0" for l in self.evlines))


class Mutants(unittest.TestCase):
    """The real text with one piece broken must go red."""

    def case(self, device_text=None, header_text=None, kind="P", topic=TOPIC_PUB, value="12.3"):
        hdir = None
        if header_text is not None:
            hdir = Path(tempfile.mkdtemp(prefix="elevation_hdr_"))
            (hdir / "localRecording.h").write_text(header_text, encoding="utf-8")
        run = Run(device_text if device_text is not None else read(FW / "RemoteTelemetryDevice.h"), hdir)
        return one(run, kind, topic, value)

    def test_without_the_elevation_step_the_number_is_in_the_record(self):
        h = read(FW / "localRecording.h")
        line = "  diagRedactElevationValue(top, val, valLen, valCap);\n"
        self.assertTrue(line in h, "anchor line missing in localRecording.h (the tree before the fix has none)")
        typ, top, val, cut_, _, _ = self.case(header_text=h.replace(line, "", 1))
        self.assertEqual(val, "12.3")

    def test_a_cut_judged_after_the_redaction_counts_a_false_cut(self):
        d = read(FW / "RemoteTelemetryDevice.h")
        i = d.index("void remoteTelemetryEvMqttPub(")
        bad = d[:i] + d[i:].replace("if (cut) remoteTelemetryLoseItem(LOSE_CUT);", "if (n > k) remoteTelemetryLoseItem(LOSE_CUT);", 1)
        self.assertTrue(bad != d, "mutation did not change RemoteTelemetryDevice.h (anchor missing)")
        typ, top, val, cut_, _, _ = self.case(device_text=bad)
        self.assertEqual((val, cut_), ("set", 1), "the mutant must count a cut for a value of 4 characters")

    def test_a_substring_rule_would_hit_the_threshold_topic(self):
        h = read(FW / "localRecording.h")
        line = "      if (diagSegmentIsElevation(seg, (size_t)(p - seg))) return true;"
        self.assertTrue(line in h, "anchor line missing in localRecording.h (the tree before the fix has none)")
        sub = ("      { static const char kE[] = \"elevation\"; const size_t L = (size_t)(p - seg);\n"
               "        for (size_t j = 0; j + 9 <= L; j++) { bool m = true;\n"
               "          for (size_t q = 0; q < 9; q++) if (diagLower(seg[j + q]) != kE[q]) { m = false; break; }\n"
               "          if (m) return true; } }")
        bad = h.replace(line, sub, 1)
        typ, top, val, _, _, _ = self.case(header_text=bad, kind="I", topic="otgw-a1b2/set/otgw-a1b2/sat/solar_min_elevation", value="10")
        self.assertEqual(val, "set", "the mutant must hit the user threshold topic; the real rule keeps it (OtherTopicsKeepTheirValue)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
