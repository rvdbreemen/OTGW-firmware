#!/usr/bin/env python3
"""TASK-3981: the OT log marks a value that the gateway put in with '*' and prints it, and the list of overrides holds it (ADR-438).

Robert asked for this on 2026-12-30: an override showed only its name in the log ("Toutside"), the value was missing. The '*'
belongs on the line that holds the value of the gateway, and that is not always the "Answer Thermostat" line: when the gateway
changed only the data of a question (CS=, MM=, CH=), the thermostat gets its own old data back.

The test runs the REAL code on the host: processOT() with the pairing and the one-frame delay, printAndPublishOTframe(), both
validity rules, every decoder, the publish gates, the override list (ADR-118) and OToverrideMark.h. Frames go in as the text
lines the gateway prints. Out come the log lines, the MQTT messages, the stored values and the override list. Only the outside
is stubbed: the MQTT send, the web socket and SAT. The exchanges come from recordings of testers; the comment names the count.

  python tests/test_ot_override_mark_3981.py                       the tests
  python tests/test_ot_override_mark_3981.py OLD_SRC NEW_SRC FILE...  replay the frames of recordings through both sources: only the
                                                                      '*' lines of the log and the list may differ, no value on MQTT
Not covered: the PIC, a real broker, the web page.
Old-vs-fix: OTGW_SRC_DIR points at another copy of src/OTGW-firmware.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc                                 # noqa: E402
import test_ot_log_order as order             # noqa: E402  (region(): processOT() and what belongs to it)
import test_ot_refused_answers_3879 as ref    # noqa: E402  (the decoders and their stubs)

STATE = r"""static struct {
  struct { bool bMQTTGate = false; } debug;
  struct { bool bConnected = true; } mqtt;
  struct { char sGpio[8] = "", sTempSensor[4] = ""; } picSettings;
  struct { bool bPSmode = false, bThermostatState = true; uint32_t iTrThermostatMs = 0, iToutsideBoilerMs = 0, iBoilerLastSeenMs = 0; int feedTboiler = 0, feedTret = 0, pm25 = 0;
           time_t tBoilerLastSeen = 0, tThermostatLastSeen = 0, tRealBoilerLastSeen = 0; } otBus;
  struct { uint16_t iId15Boiler = 0; uint8_t iShVerdict = 0, iDetectedHeatingSource = 0; } sat;
} state;
static bool g_otd = false, g_remote = false;
static bool isOTDirectEnabled() { return g_otd; }
static bool otdRemoteOverrideActive() { return g_otd && g_remote; }
static uint32_t lastOTmsgMs = 0;
struct OTStateLock {};
static bool isvalidotmsg(const char* b, int len) { return len == 9 && strchr("TBARE", b[0]) != nullptr; }
static const char* getOTLogTimestamp() { return "12:00:00.000000"; }
static void satNotifyBoilerFrameSeen() {}
template <class... A> static void satPm25NoteFrame(A&&...) {}
static void leavePSMode(const char*, const char*) {}
#define OTDebugln(...) ((void)0)
#define siscanf sscanf
"""

MAIN = r"""
static void showList() {
  printf("LIST");
  for (int i = 0; i < OVERRIDE_STORE_MAX; i++)
    if (otOverrideStore[i].lastSeen != 0 && (millis() - otOverrideStore[i].lastSeen) < OVERRIDE_ACTIVE_TIMEOUT)
      printf(" %u:%s:%.2f", (unsigned)otOverrideStore[i].id, otOverrideStore[i].kind == OT_OVERRIDE_ANSWER ? "answer" : "substituted", otOverrideStore[i].value);
  printf("\n");
}
static void showState() {   // every stored OpenTherm value, as bytes
  uint32_t h = 2166136261u; const uint8_t* p = (const uint8_t*)&OTcurrentSystemState;
  for (size_t i = 0; i < sizeof(OTcurrentSystemState); i++) h = (h ^ p[i]) * 16777619u;
  printf("STATE %08x\n", h);
}
static void step(const char* a) {
  bool local = false, replayed = false;
  if (a[0] == '+') { g_ms += strtoul(a + 1, nullptr, 10); return; }
  if (!strncmp(a, "G:", 2)) { strlcpy(state.picSettings.sGpio, a + 2, sizeof(state.picSettings.sGpio)); return; }
  if (!strncmp(a, "D:", 2)) { strlcpy(state.picSettings.sTempSensor, a + 2, sizeof(state.picSettings.sTempSensor)); return; }
  if (!strcmp(a, "OTD")) { g_otd = true; return; }
  if (!strcmp(a, "TT")) { g_remote = true; return; }
  if (!strcmp(a, "LIST")) { showList(); return; }
  if (!strcmp(a, "PUBLISH")) { mqttPublishAllowed = true; publishActiveOverrides(); return; }
  if (!strcmp(a, "STATE")) { showState(); return; }
  if (!strcmp(a, "END")) { flushDelayedOTframe(); return; }
  if (!strncmp(a, "local:", 6)) { local = true; a += 6; }
  if (!strncmp(a, "replay:", 7)) { replayed = true; a += 7; }
  g_ms += 60;
  processOT(a, (int)strlen(a), false, local, replayed);
}
int main(int argc, char** argv) {
  if (argc == 2 && !strcmp(argv[1], "-")) {   // a recording: one step per line, the list and the stored values every 50 frames
    char line[64]; unsigned n = 0;
    while (fgets(line, sizeof(line), stdin)) {
      line[strcspn(line, "\r\n")] = 0; step(line);
      if (++n % 50 == 0) { showList(); showState(); }
    }
    step("END"); showList(); showState();
    return 0;
  }
  for (int i = 1; i < argc; i++) step(argv[i]);
  return 0;
}
"""


def swap(text, old, new):
    if text.count(old) != 1:
        raise AssertionError("expected once: " + old[:70])
    return text.replace(old, new)


def source(src):
    ref.SRC = Path(src)
    h, core = ref.text("OTGW-Core.h"), ref.text("OTGW-Core.ino")
    s = ref.source()
    mark = Path(src) / "OToverrideMark.h"       # not there in a source from before TASK-3981
    if mark.exists() and "struct OtMarkExchange" not in s:
        s = swap(s, "enum { SAT_SRC_GAS_BOILER", ref.text("OToverrideMark.h").replace("#pragma once", "") + "\nenum { SAT_SRC_GAS_BOILER")
    s = s.replace(ref.between(s, "static struct {\n  struct { bool bMQTTGate", "} state;", True), STATE)
    s = swap(s, "static bool isOTDirectEnabled() { return false; }", "")
    s = swap(s, "static void sendLogToWebSocket(const char*) {}", 'static void sendLogToWebSocket(const char* s) { printf("LOG %s\\n", s); }')
    s = swap(s, "static void publishToSourceTopic(const char*, const char*, byte) {}",
             'static void publishToSourceTopic(const char* t, const char* v, byte r) { printf("SOURCE %s=%s %u %u %u\\n", t, v, r, OTdata.bGatewaySubstituted, OTdata.bAnswerOverride); }')
    s = swap(s, 'const char* messageTypeToString(OTLibMessageType) { return ""; }',
             'const char* messageTypeToString(OTLibMessageType t) { static const char* n[] = {"Read-Data", "Write-Data", "Inv-Data", "Reserved", "Read-Ack", "Write-Ack", "Data-Inv", "Unk-DataId"}; return n[(int)t & 7]; }')
    s = swap(s, "bool bOnChangePublishing = false,", "bool bOnChangePublishing = false, bOTmessage = false,") if "bool bOnChangePublishing = false," in s \
        else swap(s, "bEnable = true, bOnChangePublishing = false,", "bEnable = true, bOnChangePublishing = false, bOTmessage = false,")
    store = re.search(r"^struct OTOverrideEntry_t \{.*?^\};", h, re.M | re.S) or re.search(r"^typedef struct \{[^}]*\} OTOverrideEntry_t;", h, re.M | re.S)
    limits = "\n".join(re.findall(r"^#define OVERRIDE_\w+ .*$|^(?:static )?const(?:expr)? \w+ +OVERRIDE_\w+ *=.*$", h + "\n" + core, re.M))
    record = ref.func(core, "void recordOTOverride(uint8_t id, uint8_t kind, float value)")
    if "static void endOTOverride(uint8_t id)" in core:
        record += ref.func(core, "static void endOTOverride(uint8_t id)")
    s = swap(s, "void recordOTOverride(uint8_t, uint8_t, float) {} static void endOTOverride(uint8_t) {}",
             ("" if "struct OTOverrideEntry_t" in s or "} OTOverrideEntry_t;" in s else store.group(0)) + "\n" + limits
             + "\nstatic OTOverrideEntry_t otOverrideStore[OVERRIDE_STORE_MAX] = {};\n" + record)
    other = ref.func(core, "static void processOTnonFrameLine(const char *buf, int len, bool replayed)")      # command answers, errors, banner
    frames = swap(order.region(core), other, "static void processOTnonFrameLine(const char*, int, bool) {}\n")
    s = s.replace(ref.func(core, "static void printAndPublishOTframe()"), frames)
    return s[:s.index(ref.MAIN)] + ref.func(core, "void publishActiveOverrides()") + MAIN


def build(src, folder, name="t"):
    cpp = Path(folder) / (name + ".cpp")
    cpp.write_text(source(src), encoding="utf-8")
    return hostcc.compile_cpp(cpp, Path(folder) / (name + ".exe"), gcc_flags=("-w",), cl_flags=("/w", "/utf-8", "/bigobj"), tail=6000)


LOG = re.compile(r"^LOG \S+ (.{18}) ([TBRAE][0-9A-F]{8}) +(\d+) \S+ +(.) (.*)$")
OUTSIDE, SENSOR = ("G:00", "D:O"), ("G:07", "D:O")      # no sensor on the PIC, and an outside sensor on GPIO B


def frame(source, kind, msgid, data):       # a frame made by hand, with the parity bit as on the wire
    word = (kind << 28) | (msgid << 16) | data
    return "%s%08X" % (source, word | ((bin(word).count("1") & 1) << 31))


class OverrideMark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(ref.SRC, cls.tmp.name)
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_steps(self, *steps):
        r = subprocess.run([str(self.exe), *steps], capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return r.stdout.splitlines()

    def marks(self, *steps):
        """{frame: (mark, text)} of the log lines; the last frame is flushed out of the one-frame delay."""
        out = {}
        for line in self.run_steps(*steps, "END"):
            if line.startswith("LOG "):
                m = LOG.match(line)
                self.assertTrue(m, "log line has another form: %r" % line)
                out[m.group(2)] = (m.group(4), m.group(5).strip())
        return out

    # ---- the case of the request: a boiler with an outside sensor, OT= active ----
    def test_answer_in_place_of_the_boiler_shows_the_value(self):
        m = self.marks(*OUTSIDE, "T801B0000", "B401B0580", "AC01B0AB3")
        self.assertEqual(m["AC01B0AB3"], ("*", "Toutside = 10.70 °C"))
        self.assertEqual(m["B401B0580"], ("-", "Toutside = 5.50 °C <ignored>"))

    # ---- the gateway changed the data of the question: R holds its value, A the old one of the thermostat ----
    def test_changed_setpoint(self):                # MsgID 1: A = T in 242,770 of 242,770 exchanges
        m = self.marks("T10012100", "R10012400", "BD0012400", "AD0012100")
        self.assertEqual(m["R10012400"], ("*", "TSet = 36.00 °C"))
        self.assertEqual(m["AD0012100"], (">", "TSet"))

    def test_changed_modulation(self):              # MsgID 14: 13,143 exchanges
        m = self.marks("T900E6400", "R100E0000", "BD00E0000", "A500E6400")
        self.assertEqual(m["R100E0000"], ("*", "MaxRelModLevelSetting = 0.00 %"))
        self.assertEqual(m["A500E6400"], (">", "MaxRelModLevelSetting"))

    def test_the_other_setpoint_commands(self):         # no recording holds these: frames made by hand; id 71 is a u8 in the low byte
        for name, msgid, label, asked, value, text in (
                ("CL=", 7, "CoolingControl", 0x0000, 0x2D00, "45.00"), ("C2=", 8, "TsetCH2", 0x1E00, 0x2D00, "45.00"),
                ("SW=", 56, "TdhwSet", 0x3C00, 0x3200, "50.00"), ("BS=", 16, "TrSet", 0x1400, 0x1280, "18.50"),
                ("RT=", 24, "Tr", 0x1480, 0x1300, "19.00"), ("VS=", 71, "ControlSetpointVH", 0x001E, 0x002D, "45 %")):
            with self.subTest(name):
                t, r = frame("T", 1, msgid, asked), frame("R", 1, msgid, value)
                m = self.marks(t, r, frame("B", 5, msgid, value), frame("A", 5, msgid, asked))
                self.assertEqual(m[r][0], "*")
                self.assertRegex(m[r][1], r"^%s = +%s( |$)" % (label, re.escape(text)))
                self.assertEqual([f for f, (mark, _) in m.items() if mark == "*"], [r], "only the line with the value of the gateway")

    def test_other_answers_that_replace_the_boiler(self):       # made by hand: the PIC answers itself, and the boiler answered too
        for name, msgid, kind, boiler, gateway in (
                ("SR=25", 25, 4, 0x2800, 0x3200), ("SR=25, unknown to the boiler", 25, 7, 0, 0x3200),
                ("SC=", 20, 4, 0x2A1E, 0x4C0F), ("SC=, unknown to the boiler", 20, 7, 0, 0x4C0F),
                ("99", 99, 4, 0x0000, 0x0012), ("100, unknown to the boiler", 100, 7, 0, 0x0101)):
            with self.subTest(name):
                ask, a, plain = frame("T", 0, msgid, 0), frame("A", 4, msgid, gateway), frame("B", 4, msgid, gateway)
                want = self.marks(ask, plain)[plain]        # the same data as a normal answer: the log shows its value
                self.assertGreater(len(want[1].split()), 1, "the plain answer shows no value: %r" % (want,))
                self.assertEqual(self.marks(ask, frame("B", kind, msgid, boiler), a)[a], ("*", want[1]))

    def test_changed_status_flags(self):            # MsgID 0 with CH=: a read as well, and A still returns the thermostat's flags
        m = self.marks("T80000200", "R00000300", "B40000302", "AC0000202")
        self.assertEqual(m["R00000300"][0], "*")
        self.assertEqual(m["AC0000202"][0], ">")

    # ---- the gateway made a write of a read: R and A both hold its value ----
    def test_read_turned_into_a_write(self):        # MsgID 27: 27 of 27 exchanges; MsgID 57: 11 of 11
        m = self.marks(*OUTSIDE, "T001B0000", "R901B0603", "BF01B0603", "AC01B0603")
        self.assertEqual((m["R901B0603"], m["AC01B0603"]), (("*", "Toutside = 6.01 °C"),) * 2)
        m = self.marks("T00390000", "R90392D00", "B50392D00", "AC0392D00")
        self.assertEqual((m["R90392D00"], m["AC0392D00"]), (("*", "MaxTSet = 45.00 °C"),) * 2)

    # ---- no answer of the boiler on this MsgID: the PIC used the turn for another question ----
    def test_outside_temperature_without_a_boiler_sensor(self):     # 10,727 times
        m = self.marks(*OUTSIDE, "T001B0000", "R00740000", "B40744336", "AC01B0AB3")
        self.assertEqual(m["AC01B0AB3"], ("*", "Toutside = 10.70 °C"))
        self.assertEqual(m["R00740000"][0], " ", "a question of the gateway itself is no override")

    def test_room_setpoint_override(self):                          # TT= and TC=: 40,843 times
        m = self.marks("T00090000", "R001B0000", "BC01B05F3", "AC0091580")
        self.assertEqual(m["AC0091580"], ("*", "TrOverride = 21.50 °C"))

    def test_zero_on_msgid_9_is_no_override(self):                  # 203,149 times
        self.assertEqual(self.marks("T00090000", "AC0090000")["AC0090000"][0], ">")
        self.assertEqual(self.marks("T00090000", "B00090000", "AC0090000")["AC0090000"][0], ">")

    def test_own_maximum_of_the_pic_is_no_override(self):           # 10,574 times without a B, 188 times after Unknown-DataID
        self.assertEqual(self.marks("T00390000", "R00740000", "B40744336", "AC0395A00")["AC0395A00"][0], ">")
        self.assertNotEqual(self.marks("T00390000", "BF0390000", "AC0393000")["AC0393000"][0], "*")

    # ---- the PIC measures the outside temperature itself ----
    def test_own_outside_sensor_is_a_measurement(self):
        for settings, mark in ((SENSOR, ">"), (("G:07",), ">"), (("D:O",), ">"), ((), ">"),      # a sensor, or not known yet
                               (("G:0PR: W=", "D:O"), ">"), (("G:1", "D:O"), ">"),                 # a mixed-up answer (recordings)
                               (("G:70", "D:O"), "*"), (("G:07", "D:R"), "*"), (("G:00",), "*")):
            with self.subTest(settings=settings):
                self.assertEqual(self.marks(*settings, "T001B0000", "R00740000", "B40744336", "AC01B0AB3")["AC01B0AB3"][0], mark)
                m = self.marks(*settings, "T001B0000", "R901B0603", "BF01B0603", "AC01B0603")
                self.assertEqual((m["R901B0603"][0], m["AC01B0603"][0]), (mark, mark))

    def test_return_temperature_is_a_measurement(self):
        self.assertNotEqual(self.marks("T801C0000", "B701C0000", "A401C1860")["A401C1860"][0], "*")
        self.assertEqual(self.marks("T801C0000", "AC01C2300")["AC01C2300"][0], ">")

    # ---- lines that hold no command ----
    def test_lines_the_pic_always_writes(self):
        for name, frames in {"version": ("T007D0000", "B407D0400", "AC07D0300"), "remote parameters": ("T00060000", "BC0060101", "A40060301"),
                             "member id": ("T1002010D", "BE0020000", "AD002010D"), "write that the boiler does not know": ("T10101400", "B70101400", "AD0101400")}.items():
            with self.subTest(name):
                self.assertNotEqual(self.marks(*frames)[frames[-1]][0], "*")

    def test_a_question_that_was_sent_on_unchanged(self):           # MsgID 25: 260 times
        m = self.marks("T80190000", "R80190000", "B40192800", "A40192800")
        self.assertEqual((m["R80190000"][0], m["A40192800"][0]), (" ", ">"))

    def test_normal_traffic_has_no_mark(self):
        m = self.marks("T80190000", "B40192800", "T10011E00", "B50011E00", "T00000300", "B4000030A", "T00090000", "B40091400")
        self.assertNotIn("*", [mark for mark, _ in m.values()])

    def test_the_exchange_before_does_not_count(self):
        m = self.marks("T10012100", "R10012400", "BD0012400", "AD0012100", "T80190000", "B40192800", "T10012100", "BD0012100")
        self.assertEqual((m["B40192800"], m["BD0012100"][0]), ((">", "Tboiler = 40.00 °C"), ">"))

    def test_a_lost_question_gives_no_guess(self):      # from a recording: the T of MsgID 0 is missing, A holds its flags
        m = self.marks("T00120000", "B40120100", "R00000300", "B40000302", "AC0000202")
        self.assertEqual((m["R00000300"][0], m["AC0000202"][0]), (">", ">"))

    # ---- the OTGW32 makes every A itself ----
    def test_otgw32_answer_from_the_cache(self):
        for frames in (("T001B0000", "local:AC01B0AB3"), ("T00090000", "local:AC0091580"), ("T00390000", "local:AC0393000")):
            self.assertEqual(self.marks("OTD", *frames)[frames[1][6:]][0], ">", frames)

    def test_otgw32_room_setpoint_override(self):
        self.assertEqual(self.marks("OTD", "TT", "T00090000", "local:AC0091580")["AC0091580"], ("*", "TrOverride = 21.50 °C"))
        self.assertEqual(self.marks("OTD", "TT", "T00090000", "BF0090000", "local:AC0091580")["AC0091580"][0], "*")

    def test_otgw32_changed_question(self):
        m = self.marks("OTD", "T001B0000", "R901B0603", "BF01B0603", "local:AC01B0603")
        self.assertEqual((m["R901B0603"][0], m["AC01B0603"][0]), ("*", "*"), "OT-Direct has no sensor of a PIC, so nothing is unknown")

    def test_replayed_line(self):
        self.assertEqual(self.marks(*OUTSIDE, "replay:T001B0000", "replay:AC01B0AB3")["AC01B0AB3"][0], ">")

    # ---- the mark is for the log: MQTT and the stored value do not take over the value ----
    def test_the_value_of_the_boiler_stays_the_main_value(self):
        out = self.run_steps(*OUTSIDE, "T801B0000", "B401B0580", "AC01B0AB3", "END")
        self.assertEqual([x for x in out if x.startswith("PUB Toutside=")], ["PUB Toutside=5.50"])


    # ---- the list of overrides (REST, <label>/override on MQTT, the page) holds the value of the gateway: ADR-438 ----
    def listed(self, *steps):
        """The list after every frame, as {"id:kind:value"}."""
        out = []
        for i in range(1, len(steps) + 1):
            lines = self.run_steps(*steps[:i], "END", "LIST")
            out.append(set(next(x for x in lines if x.startswith("LIST"))[5:].split()))
        return out

    def test_list_replaced_write(self):
        for name, frames, want in (
                ("SW=", ("T10383C00", "R10383200", "B50383200", "A50383C00"), "56:substituted:50.00"),
                ("SH=", ("T10393C00", "R10393200", "B50393200", "A50393C00"), "57:substituted:50.00"),
                ("SH=, unknown to the boiler", ("T90392400", "R10391F00", "BF0390000", "AD0391F00"), "57:substituted:31.00"),
                ("CS=", ("T10012100", "R10012400", "BD0012400", "AD0012100"), "1:substituted:36.00"),
                ("MM=", ("T900E6400", "R100E0000", "BD00E0000", "A500E6400"), "14:substituted:0.00")):
            with self.subTest(name):
                steps = self.listed(*frames)
                self.assertEqual(steps[0], set())
                self.assertEqual(steps[1:], [{want}] * 3, "the value of the thermostat must not show up at any moment")

    def test_list_replaced_read(self):
        for frames, value in ((("T001B0000", "R901B0603", "BF01B0603", "AC01B0603"), "27:%s:6.01"),
                              (("T00390000", "R90392D00", "B50392D00", "AC0392D00"), "57:%s:45.00")):
            with self.subTest(frames[0]):
                steps = self.listed(*OUTSIDE, *frames)[len(OUTSIDE):]
                self.assertEqual(steps, [set(), {value % "substituted"}, {value % "substituted"}, {value % "answer"}],
                                 "never the 0 of the question")

    def test_list_answer_without_the_boiler(self):
        self.assertEqual(self.listed(*OUTSIDE, "T001B0000", "R00740000", "B40744336", "AC01B0AB3")[-1], {"27:answer:10.70"})
        self.assertEqual(self.listed("T00090000", "R001B0000", "BC01B05F3", "AC0091580")[-1], {"9:answer:21.50"})
        self.assertEqual(self.listed(*OUTSIDE, "T801B0000", "B401B0580", "AC01B0AB3")[-1], {"27:answer:10.70"})

    def test_list_without_a_thermostat(self):
        self.assertEqual(self.listed("R10012400", "BD0012400")[-1], {"1:substituted:36.00"}, "CS= with no thermostat")
        self.assertEqual(self.listed("OTD", "R10181400", "B50181400")[-1], set(), "a request of the OTGW32 itself is no override")

    def test_list_stays_empty(self):
        for name, frames in {"own maximum, no B": ("T00390000", "R00740000", "B40744336", "AC0395A00"),
                             "own maximum after Unknown-DataID, 57": ("T00390000", "BF0390000", "AC0395A00"),
                             "own maximum after Unknown-DataID, 56": ("T00380000", "BF0380000", "AC0383700"),
                             "own maximum on a write": ("T10383000", "B70380000", "A50383700"),
                             "outside sensor on the PIC": (*SENSOR, "T001B0000", "R901B0603", "BF01B0603", "AC01B0603"),
                             "outside sensor on the PIC, no B": (*SENSOR, "T001B0000", "R00740000", "B40744336", "AC01B0AB3"),
                             "return sensor on the PIC": ("T801C0000", "B701C0000", "A401C1860"),
                             "no override on 9": ("T00090000", "B00090000", "AC0090000"),
                             "cache of the OTGW32": ("OTD", "T00090000", "local:AC0091580"),
                             "normal traffic": ("T80190000", "B40192800", "T10011E00", "B50011E00")}.items():
            with self.subTest(name):
                self.assertEqual(self.listed(*frames)[-1], set())

    def test_own_maximum_on_56_has_no_mark(self):
        self.assertNotEqual(self.marks("T00380000", "BF0380000", "AC0383700")["AC0383700"][0], "*")

    def test_list_row_ends_with_the_override(self):                 # TT=20, and then the thermostat goes on with its own program
        on, off = ("T00090000", "AC0091400"), ("T00090000", "AC0090000")
        out = self.run_steps("+100000", *on, "END", "LIST", "PUBLISH", *off, "END", "LIST", "PUBLISH", "PUBLISH", *on, "END", "LIST")
        self.assertEqual([x for x in out if x.startswith("LIST")], ["LIST 9:answer:20.00", "LIST", "LIST 9:answer:20.00"])
        self.assertEqual([x for x in out if "/override" in x], ["PUB TrOverride/override=20.00", "PUB TrOverride/override="],
                         "the retained topic is cleared once")


def replay(old, new, recordings):
    ok = True
    with tempfile.TemporaryDirectory() as d:
        exes = [build(src, d, name) for name, src in (("old", old), ("new", new))]
        for recording in recordings:
            frames = re.findall(rb"\b([TBRA][0-9A-F]{8})\b", Path(recording).read_bytes())
            steps = ("G:00\nD:O\n" + "\n".join(f.decode() for f in frames) + "\n").encode()
            out = []
            for exe in exes:
                r = subprocess.run([str(exe), "-"], input=steps, capture_output=True, timeout=600)
                if r.returncode:
                    raise SystemExit("%s: exit %d" % (exe, r.returncode))
                out.append(r.stdout.decode("utf-8", "replace").splitlines())
            rest = [[x for x in o if not x.startswith(("LOG ", "LIST"))] for o in out]
            lists = [[x for x in o if x.startswith("LIST")] for o in out]
            logs = [[x for x in o if x.startswith("LOG ")] for o in out]
            changed = [(a, b) for a, b in zip(*logs) if a != b]
            good = rest[0] == rest[1] and len(logs[0]) == len(logs[1]) and all(LOG.match(b).group(4) == "*" for _, b in changed)
            ok = ok and good
            print("%s: %d frames | values: %d lines, %s | log: %d lines, %d changed%s" %
                  (Path(recording).name, len(frames), len(rest[0]), "identical" if rest[0] == rest[1] else "DIFFERENT",
                   len(logs[0]), len(changed), "" if good else " | NOT AS INTENDED"))
            for a, b in {(LOG.match(b).group(1), LOG.match(b).group(3)): (a, b) for a, b in changed}.values():
                print("  - %s\n  + %s" % (a[20:].strip(), b[20:].strip()))
            ids = [{e.split(":")[0] for x in o for e in x[5:].split()} for o in lists]
            for i in sorted(ids[0] | ids[1], key=int):
                show = [sorted({e[len(i) + 1:] for x in o for e in x[5:].split() if e.startswith(i + ":")}) for o in lists]
                print("  list %s: %s" % (i, "the same %s" % show[0][:4] if show[0] == show[1] else "%s -> %s" % (show[0][:4], show[1][:4])))
    return ok


if __name__ == "__main__":
    if len(sys.argv) > 3 and Path(sys.argv[3]).is_file():
        sys.exit(0 if replay(sys.argv[1], sys.argv[2], sys.argv[3:]) else 1)
    unittest.main()
