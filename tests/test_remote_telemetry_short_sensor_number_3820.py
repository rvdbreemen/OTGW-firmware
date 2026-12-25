#!/usr/bin/env python3
"""TASK-3820: the short number of a wired sensor is removed from the telemetry text too.

With the setting "Legacy topic format" getDallasAddress() writes 8 or 9 characters instead of 16. That is too short for a pattern, because
counters and time stamps are as long, so the filter looks for the numbers of the sensors that were found.

Compiles the REAL getDallasAddress() of sensors_ext.ino, the REAL filter of localRecording.h and the REAL word list and Prepare helpers of
RemoteTelemetryDevice.h, and the REAL functions that record a web request, an MQTT message, a command and a debug line, with stubs for what
they send to. The numbers that the test looks for come from getDallasAddress() itself.

removed    in a debug line, an MQTT topic, an MQTT value, a discovery message and a web request; also counted when the filter only looks,
           in lower case, after a search with a gap, and when a long text is cut in the middle of the number, an address or a name
stays      words, counters and time stamps of the same length, and the text around the number
known gap  a sensor that was not found: its short number looks like any other number
Class Variants breaks the code in one place at a time; each variant must turn its check red.
On code from before the change (RTEL_SRC) the tests of class Removed are red.

Not covered: a real gateway. All numbers are invented.
Run: python tests/test_remote_telemetry_short_sensor_number_3820.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_remote_telemetry_ap_name_3413 as ap  # noqa: E402

FILES = ("localRecording.h", "RemoteTelemetryDevice.h", "sensors_ext.ino")
# with letters; only digits; a last byte below 10 hex, which makes the number one shorter
SENSORS = ("28FF641E8D3C0C55", "2807924402685965", "10A10B4C0208007E", "28FF4A1B9C16030B")
BROKER = "b" * 64           # as long as the setting can be
NOT_FOUND = "28AA5B3C77160399"
STAY = ("179663874", "17966387", "123456789", "2FA12345", "28FF1234", "ABCDEF012", "temperature", "setpoint", "00000000")

ADDRESS = r"""
#include <cstdlib>
#define PROGMEM
#define pgm_read_byte(p) (*(p))
typedef uint8_t DeviceAddress[8];
static size_t strlcat(char *d, const char *s, size_t n) { size_t a = strlen(d), b = strlen(s); if (a + 1 < n) { size_t c = b < n - a - 1 ? b : n - a - 1; memcpy(d + a, s, c); d[a + c] = 0; } return a + b; }
namespace sensor { static struct { struct { bool bLegacyFormat; } sensors; } settings = {{true}};
@ADDRESS@
}
static void hex(const char *t, uint8_t *a) { for (int i = 0; i < 8; i++) { char b[3] = {t[2 * i], t[2 * i + 1], 0}; a[i] = (uint8_t)strtoul(b, nullptr, 16); } }
"""

MAIN = r"""
static const bool remoteTelemetryActive = true;
static const size_t REMOTE_TELEMETRY_EV_TEXT_MAX = 256;
enum { LOSE_LOCK = 0, LOSE_FULL = 1, LOSE_CUT = 2 };
#include <cstdarg>
#include "@TEE@"
namespace rtel {
enum TokResult { TOK_OK, TOK_NO, TOK_FULL };
struct DbgState {};
static const char *SAT_FORMATS[2] = {"", ""};
template <class... A> void dbgHeap(A &&...) {}
template <class D> void dbgLineRaw(D &, DbgState &, int64_t, uint32_t, int, const char *s, size_t n) { printf("%.*s", (int)n, s); }
template <class R, class S> TokResult dbgPrintfTokens(R &, int64_t, uint32_t, uint32_t, int, const char *, S &, bool truncated) { if (truncated) return TOK_NO; printf("as arguments"); return TOK_OK; }
}
static struct {
  struct { size_t n; } dbg; rtel::DbgState dbgSt;
  bool satTick(int64_t, int, const char *) { return true; }
  size_t dbgMark() { return 0; }
  bool dbgCommit(size_t, rtel::DbgState &) { return true; }
} remoteTelemetry;
struct RemoteTelemetryVaSrc { va_list *ap; };
static rtel::TeeLine<256> recTee;
static bool recBolPending; static const char *recBolFn = ""; static int recBolLine; static int64_t recBolUs; static uint32_t recHeap, recBlock;
static bool remoteTelemetryMuted() { return false; }
static bool remoteTelemetryInFlash(const void *) { return true; }
static int64_t remoteTelemetryNowUs() { return 0; }
static void remoteTelemetryTeeFlush() {}
static void remoteTelemetryCloseLocked(int64_t) {}
static void remoteTelemetryTeeChunkLocked(char *s, size_t n) { remoteTelemetryScrub(s, n, true); printf("%.*s", (int)n, s); }
static void remoteTelemetryLoseItem(int) {}
namespace rtel { enum { EV_REST_IN, EV_MQTT_IN, EV_MQTT_PUB, EV_PIC_CMD }; }
struct RemoteTelemetryEv { void u8(uint8_t) {} void textz(const char *) {} void text(const char *s, size_t n) { printf("%.*s", (int)n, s); } void send(int) { printf("\n"); } };
@CUT@
static void debugLine(const char *fmt, ...) {      // as _debugVPrintf() calls it
  char buf[320];
  va_list a, rec;
  va_start(a, fmt);
  va_copy(rec, a);
  const int written = vsnprintf(buf, sizeof buf, fmt, a);
  recBolPending = true;
  remoteTelemetryPrintf(fmt, rec, buf, strlen(buf), written >= (int)sizeof buf);
  va_end(rec);
  va_end(a);
  printf("\n");
}
int main() {
  remoteTelemetryScrubWordsInit();
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\r\n")] = 0;
    char *t = line + 2;
    if (line[0] == '+') { hex(t, DallasrealDevice[DallasrealDeviceCount++].addr); printf("%d\n", DallasrealDeviceCount); }
    if (line[0] == 'G') { hex(t, DallasrealDevice[1].addr); DallasrealDeviceCount = 1; printf("gap\n"); }   // the first one did not answer
    if (line[0] == 'W') { strlcpy(settings.mqtt.sBroker, t, sizeof settings.mqtt.sBroker); remoteTelemetryRefreshSettingWords(); printf("broker\n"); }
    if (line[0] == 'R') remoteTelemetryEvRestIn(1, 1, t, strlen(t));
    if (line[0] == 'I') remoteTelemetryEvMqttIn("OTGW/set/x", t, strlen(t));
    if (line[0] == 'P') remoteTelemetryEvMqttPub("OTGW/value/x", t);
    if (line[0] == 'T') debugLine("%s", t);
    if (line[0] == 'C') remoteTelemetryEvText(rtel::EV_PIC_CMD, t, strlen(t));
    if (line[0] == 'N') { DeviceAddress a; hex(t, a); printf("%s\n", sensor::getDallasAddress(a)); }
    if (line[0] == 'D') { remoteTelemetryScrub(t, strlen(t), true); printf("%s\n", t); }
    if (line[0] == 'L') printf("%u\n", (unsigned)remoteTelemetryScrub(t, strlen(t), false));
    if (line[0] == 'B') { remoteTelemetryPrepareBody(t, strlen(t)); printf("%s\n", t); }
    if (line[0] == 'M') {
      char *v = strchr(t, '|'); *v++ = 0;
      char val[REMOTE_TELEMETRY_MQTT_VAL_CAP]; strlcpy(val, v, sizeof val);
      size_t n = strlen(val);
      remoteTelemetryPrepareMqtt(false, t, val, n);
      printf("%s|%.*s\n", t, (int)n, val);
    }
  }
  return 0;
}
"""

SAME = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "@LOCALREC@"
#define PSTR(s) s
#define snprintf_P snprintf
@CODE@
static int differ = 0;
static void one(DeviceAddress a) {
  char mine[10]; memset(mine, 'x', sizeof mine);
  diagShortRomNumber(a, mine);
  if (strcmp(mine, sensor::getDallasAddress(a)) && ++differ < 5) printf("%s and not %s\n", mine, sensor::getDallasAddress(a));
}
int main() {
  static const uint8_t v[4] = {0x00, 0x0A, 0x10, 0xFC};      // below, at and above the point where a byte has two digits
  DeviceAddress a;
  for (uint32_t k = 0; k < 65536; k++) { for (int i = 0; i < 8; i++) a[i] = v[k >> (2 * i) & 3]; one(a); }
  uint32_t r = 1;
  for (int k = 0; k < 100000; k++) { for (int i = 0; i < 8; i++) { r = r * 1664525u + 1013904223u; a[i] = (uint8_t)(r >> 24); } one(a); }
  printf("%d\n", differ);
}
"""

FORMS = ("D Sensor device no[0] addr[%s] TempC: 21.5", "D %s", "M OTGW/value/x/%s|21.5", "M OTGW/value/x/sensor|%s",
         "M homeassistant/sensor/x/%s/config|{\"uniq_id\":\"x-%s\"}", "B {\"%s\":\"Hall\"}")
# the first one is not there in older code
RECORDED = ("static size_t remoteTelemetryCopy(", "static void remoteTelemetryEvText(", "void remoteTelemetryEvMqttPub(", "void remoteTelemetryEvMqttIn(",
            "void remoteTelemetryEvRestIn(", "void remoteTelemetryPrintf(")
STEP = "i < sizeof(DallasrealDevice) / sizeof(DallasrealDevice[0])"
def cut_in(number, readable):
    """A text of more than 256 bytes in which the cut leaves so many characters of the number, and the part in front of the number."""
    start = 256 - readable
    head = '{"' + "xyz " * 63
    head = head[:start - 3] + '","'
    return head + number + '":"Hall","y":"Hall"}', head


def too_long(number, readable):
    """A debug line of which the print buffer of 319 characters holds so many of the number, and what is recorded of it."""
    text = ("xyz " * 80)[:318 - readable] + "[" + number + "] and more"
    return text, text[:max(text.rfind(" ", 0, 256), text.rfind("[", 0, 256)) + 1]


# checks of their own, each gives (input lines, output lines) for a short number
GAP = lambda n: (["G " + SENSORS[0], "D " + n], ["gap", "*" * len(n)])
EMPTY = lambda n: (["D flags 00000000"], ["flags 00000000"])
LOWER = lambda n: (["D " + n.lower()], ["*" * len(n)])
CUT = lambda n: (["R " + cut_in(n, 6)[0]], [cut_in(n, 6)[1] + "*" * 6])
NAME = lambda n: (["W " + BROKER, "R " + cut_in(BROKER, 1)[0]], ["broker", cut_in(BROKER, 1)[1] + "*"])
LINE = lambda n: (["T " + cut_in(n, 6)[0]], [cut_in(n, 6)[1]])
FULL = lambda n: (["T " + too_long(n, 6)[0]], [too_long(n, 6)[1]])
LONG = lambda n: (["R " + "7" * 300], ["7" * 256])
CLIP = "  if (k > REMOTE_TELEMETRY_EV_TEXT_MAX) k = REMOTE_TELEMETRY_EV_TEXT_MAX;   // after the filter (TASK-3820)\n"
# name: (file, old, new, the form that must show the difference or a check of its own, the sensor)
VARIANTS = {
    "not in a debug line": ("RemoteTelemetryDevice.h", " + remoteTelemetryScrubSensors(buf, len, mask);", ";", 0, 0),
    "not in a topic": ("RemoteTelemetryDevice.h", "  remoteTelemetryScrubSensors(top, strlen(top), true);\n", "", 2, 0),
    "not in a value": ("RemoteTelemetryDevice.h", "  remoteTelemetryScrubSensors(val, valLen, true);\n", "", 3, 0),
    "not in a web request": ("RemoteTelemetryDevice.h", "  remoteTelemetryScrubSensors(body, len, true);\n", "", 5, 0),
    "only the first sensor": ("RemoteTelemetryDevice.h", STEP, "i < 1", 0, 3),
    "not the last sensor": ("RemoteTelemetryDevice.h", STEP, "i + 1 < (size_t)DallasrealDeviceCount", 0, 3),
    "the last digit stays": ("localRecording.h", "  if (rom[7] > 0x0F) out[n++] = kHex[rom[7] & 0x0F];\n", "", 0, 0),
    "only the counted sensors": ("RemoteTelemetryDevice.h", STEP, "i < (size_t)DallasrealDeviceCount", GAP, 0),
    "an empty slot is a sensor": ("RemoteTelemetryDevice.h", "    if (DallasrealDevice[i].addr[0] == 0) continue;\n", "", EMPTY, 0),
    "not in lower case": ("RemoteTelemetryDevice.h", "if (*c >= 'A') *c |= 0x20;", ";", LOWER, 0),
    "the cut comes before the filter": ("RemoteTelemetryDevice.h", "n < sizeof(tmp) - 1 ? n : sizeof(tmp) - 1;", "n < 256 ? n : 256;", CUT, 0),
    # 62 characters behind the first 256; a name of 64 that starts at the last one of those needs 63
    "the filter looks not far enough": ("RemoteTelemetryDevice.h", "REMOTE_TELEMETRY_MQTT_VAL_CAP = 321;", "REMOTE_TELEMETRY_MQTT_VAL_CAP = 319;", NAME, 0),
    "a long debug line is cut in a word": ("RemoteTelemetryDevice.h", "rtel::teeCutPoint(printed, sizeof(recTee.buf));", "sizeof(recTee.buf);", LINE, 0),
    "a debug line that did not fit goes out as it is": ("RemoteTelemetryDevice.h", " && !truncated) {", ") {", FULL, 0),
    "more than 256 characters go out": ("RemoteTelemetryDevice.h", CLIP + "  RemoteTelemetryEv e;\n  e.u8(route);\n", "  RemoteTelemetryEv e;\n  e.u8(route);\n", LONG, 0),
    "a small byte is written as 0": ("localRecording.h", "kHex[rom[n] > 0x0F ? rom[n] >> 4 : rom[n]]", "kHex[rom[n] >> 4]", 0, 1),
}


def sources():
    return {f: (ap.SRC / f).read_text(encoding="utf-8").replace("\r\n", "\n") for f in FILES}


def address_code(src):
    return ADDRESS.replace("@ADDRESS@", ap.extract(src["sensors_ext.ino"], "char* getDallasAddress(DeviceAddress deviceAddress)\n{"))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        cls.exe = cls.build("real", sources())
        cls.short = cls.run_lines(cls.exe, ["N " + s for s in SENSORS + (NOT_FOUND,)])

    @classmethod
    def compile(cls, name, text):
        cpp = cls.dir / name / "t.cpp"
        cpp.parent.mkdir(exist_ok=True)
        cpp.write_text(text, encoding="utf-8")
        exe = compile_cpp(cpp, cpp.with_suffix(".exe" if os.name == "nt" else ""))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        return exe

    @classmethod
    def build(cls, name, src):
        d = cls.dir / name
        d.mkdir()
        (d / "localRecording.h").write_text(src["localRecording.h"], encoding="utf-8")
        dev = src["RemoteTelemetryDevice.h"]
        words = dev[dev.index("static char remoteTelemetrySsid[33]"):dev.index("static void remoteTelemetryTeeChunkLocked(")]
        return cls.compile(name, "#include <cctype>\n" + ap.PRE.replace("@LOCALREC@", (d / "localRecording.h").as_posix()) + words
                           + ap.extract(dev, "static void remoteTelemetryRefreshSettingWords() {")
                           + ap.extract(dev, "static void remoteTelemetryScrubWordsInit() {") + address_code(src)
                           + MAIN.replace("@TEE@", (ap.SRC / "RemoteTelemetryTee.h").as_posix()).replace("@CUT@", "".join(ap.extract(dev, f) for f in RECORDED if f in dev)))

    @staticmethod
    def run_lines(exe, lines):
        out = subprocess.run([str(exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
        assert len(out) == len(lines), out
        return out

    def after(self, lines, exe=None, sensors=SENSORS):
        """What the filter leaves of these lines when the sensors were found."""
        return self.run_lines(exe or self.exe, ["+ " + s for s in sensors] + lines)[len(sensors):]

    @staticmethod
    def forms(number):
        return [f.replace("%s", number) for f in FORMS]

    def masked(self, number):
        return [f[2:].replace("%s", "*" * len(number)) for f in FORMS]


class Removed(Base):
    def test_the_short_number_is_removed_and_the_text_around_it_stays(self):
        self.assertEqual([len(n) for n in self.short[:4]], [9, 9, 9, 8])
        self.assertTrue(self.short[1].isdigit(), self.short)
        for number in self.short[:4]:
            self.assertEqual(self.after(self.forms(number)), self.masked(number), number)

    def test_the_filter_also_counts_it_when_it_only_looks(self):
        got = [int(x) for x in self.after(["L addr[%s]" % n for n in self.short[:4]] + ["L uptime 179663874"])]
        self.assertTrue(all(got[:4]), got)
        self.assertEqual(got[4], 0, got)

    def test_all_sixteen_sensors(self):
        many = ["28%02XC0FFEE160355" % (0x11 * i) for i in range(16)]
        numbers = self.run_lines(self.exe, ["N " + s for s in many])
        self.assertEqual(self.after(["D " + n for n in numbers], sensors=many), ["*" * 9] * 16)


    def test_in_lower_case(self):
        for number in self.short[:4]:
            self.assertEqual(self.after(self.forms(number.lower())), self.masked(number), number)

    def test_a_search_with_a_gap(self):
        """The first sensor did not answer: the list counts one sensor, and it is in the second place."""
        lines, want = GAP(self.short[0])
        self.assertEqual(self.after(lines, sensors=()), want)

    def test_a_text_that_is_cut_in_the_middle_of_a_number(self):
        """Every place of the cut; a web request, MQTT in and out and a command. The other texts had the same gap."""
        for number in (self.short[0], SENSORS[0], "AA:BB:CC:DD:EE:FF", "192.0.2.123", "someone@example.com", BROKER):
            masked = self.after(["W " + BROKER, "D " + number])[1]
            self.assertNotEqual(masked, number)
            for readable in range(1, len(number) + 1):
                body, left = cut_in(number, readable)
                self.assertEqual(body[:256], left + number[:readable])
                self.assertEqual(self.after(["W " + BROKER] + [way + " " + body for way in "RIPC"])[1:], [left + masked[:readable]] * 4,
                                 "%s, %d characters before the cut" % (number, readable))
                # a debug line is cut in front of the word; the second one does not fit in the print buffer either
                for body, left in ((body, left), too_long(number, readable)):
                    self.assertEqual(self.after(["W " + BROKER, "T " + body])[1:], [left], "debug line, %s, %d characters" % (number, readable))


class Stays(Base):
    def test_a_short_debug_line_without_a_number_goes_out_as_its_arguments(self):
        self.assertEqual(self.after(["T uptime 179663874", "T " + self.short[0]]), ["as arguments", "*" * 9])

    def test_an_empty_place_in_the_list_is_no_sensor(self):
        for sensors in ((), SENSORS):
            self.assertEqual(self.after(["D flags 00000000 and 000000000"], sensors=sensors), ["flags 00000000 and 000000000"])

    def test_the_end_of_a_text_that_is_not_cut_and_a_long_row_of_digits(self):
        for body in ('{"value":1234', '{"x":"' + "xyz " * 62 + "ab"):
            self.assertLessEqual(len(body), 256)
            self.assertEqual(self.after([way + " " + body for way in "RIPC"]), [body] * 4)
        self.assertEqual(self.after([way + " " + "7" * 300 for way in "RIPC"]), ["7" * 256] * 4)

    def test_words_counters_and_time_stamps_of_the_same_length(self):
        for text in STAY:
            self.assertEqual(self.after(self.forms(text)), [f[2:] for f in self.forms(text)], text)

    def test_the_long_number_is_removed_as_before(self):
        for sensors in ((), SENSORS):
            for number in SENSORS[:3]:
                self.assertEqual(self.after(self.forms(number), sensors=sensors), self.masked(number), number)

    def test_known_gap_a_sensor_that_was_not_found(self):
        number = self.short[4]
        self.assertEqual(self.after(self.forms(number)), [f[2:] for f in self.forms(number)])


class Same(Base):
    def test_the_filter_makes_the_number_that_the_gateway_writes(self):
        src = sources()
        self.assertIn("static inline void diagShortRomNumber(", src["localRecording.h"])
        exe = self.compile("same", SAME.replace("@LOCALREC@", (self.dir / "real" / "localRecording.h").as_posix()).replace("@CODE@", address_code(src)))
        self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=60).stdout.split("\n")[:-1], ["0"])


class Variants(Base):
    def test_each_wrong_variant_is_red_and_the_code_is_green(self):
        for i, (name, (file, old, new, form, sensor)) in enumerate(VARIANTS.items()):
            with self.subTest(name):
                src = sources()
                self.assertEqual(src[file].count(old), 1, old)
                src[file] = src[file].replace(old, new)
                number, sensors = self.short[sensor], () if form is GAP else SENSORS
                lines, want = form(number) if callable(form) else ([self.forms(number)[form]], [self.masked(number)[form]])
                self.assertEqual(self.after(lines, sensors=sensors), want, "the real code")
                self.assertNotEqual(self.after(lines, self.build("v%d" % i, src), sensors), want, "not seen")


if __name__ == "__main__":
    unittest.main(verbosity=2)
