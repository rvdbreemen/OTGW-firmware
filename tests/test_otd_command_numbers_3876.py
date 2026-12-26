#!/usr/bin/env python3
"""TASK-3876: OT-Direct refuses a command with a wrong number and changes nothing, as the PIC does.

UI=, KI=, CR=, CM=, AA=, DA= and TP= read their numbers with atoi(): "abc" became 0, "5x" became 5, and 261 became 5 in one
byte. So a typing error changed another Data-ID, and TP=11:5=abc wrote 0 into boiler parameter 5. UI=0 stopped the status
request to the boiler. The REST call for the overrides had the same fault with msgid, and sent the hex value of action=sr as
text that the command reads as decimal: 0100 became 100.

PIC ground truth (otgw-6.8/gateway.asm): GetDecimalArg :5044-5069 (no digit first SE, above 255 OR), the range after it (BV),
then the end of the text (SE); MandatoryID :3409-3416 (a mark on 0, 1, 3, 14, 17 or 25 never holds); SlaveParameter
:4496-4559 (TP=).

HOST evidence, on the REAL code, cut out of the sources and compiled: the entry of the command with its check on a missing value,
the command branches, the parser, the send schedule, the
tables, the restore at boot, otdSrReply() and the POST part of the overrides route with argCompat(). A queued command runs in
the same branches, as the next loop pass does. STUBBED: the request, the queues and the answer line.
NOT run here: the web server, the OT wire, and a real boiler or thermostat.

Red on the old code: OTGW_OTD_INO and OTGW_RESTAPI_INO point at older copies.
Run: python tests/test_otd_command_numbers_3876.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_settings_decimal_comma_3733 import base, cut, text  # noqa: E402

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
OTD = Path(os.environ.get("OTGW_OTD_INO", FW / "OTDirect.ino"))
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))
COMPAT = Path(os.environ.get("OTGW_WEBCOMPAT_H", FW / "webServerCompat.h"))
TYPES = Path(os.environ.get("OTGW_OTD_TYPES", FW / "OTDirecttypes.h"))
OLD = "OTGW_OTD_INO" in os.environ or "OTGW_RESTAPI_INO" in os.environ

PRE = r"""
#include <cctype>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#define PSTR(s) (s)
#define F(s) (s)
#define strcmp_P strcmp
#define snprintf_P snprintf
#define siscanf sscanf
#define OTDDebugTf(...) do {} while (0)
#define OTDDebugTln(...) do {} while (0)
static size_t testStrlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy testStrlcpy
struct Str { std::string s; const char* c_str() const { return s.c_str(); } };
struct AsyncWebParameter { Str v; const Str& value() const { return v; } };
struct Request {
  std::map<std::string, AsyncWebParameter> post, query;
  const AsyncWebParameter* getParam(const char* n, bool isPost) const { const auto& m = isPost ? post : query; auto i = m.find(n); return i == m.end() ? nullptr : &i->second; }
  bool hasParam(const char* n, bool isPost) const { return getParam(n, isPost) != nullptr; }
};
static Request* currentRequest = nullptr;
@@ACCESSORS@@
@@SETTINGS@@
static struct { OTDirectSettingsSection otd; } settings;
static int g_dirty = 0;
static void settingsMarkDirty() { g_dirty++; }
static std::string g_ans, g_tx, g_queued;
static int g_http = 0;
static void otDirectBridgeProcessStatus(const char* s) { g_ans += s; }
static void synthesizeResponse(const char* c, const char* v) { g_ans += std::string(c, 2) + ": " + v; }
static bool enqueueWriteCommand(uint8_t, uint16_t, const char*) { return true; }
enum class OpenThermMessageType { READ_DATA = 0, WRITE_DATA = 1 };
enum class OpenThermMessageID : uint8_t { Status = 0 };
struct OpenTherm { static unsigned long buildRequest(OpenThermMessageType t, OpenThermMessageID id, unsigned d) { return ((unsigned long)t << 28) | ((unsigned long)(uint8_t)id << 16) | d; } };
static bool otdWriteRefused = false;
static uint16_t otdDhwSetF88 = 0;   // set by otdRestorePersistedCommands() since TASK-3886
struct OtdCmdPrefixScope { void set(char, char) {} };
static bool otCmdEnqueue(unsigned long f) { char b[16]; snprintf(b, sizeof b, "%s%08lX", g_tx.empty() ? "" : " ", f); g_tx += b; return true; }
static uint8_t otMasterStatusFlags = 1, otDHWOverride = 0xFF, otIgnoreTransitions = 1, otOverrideHB = 1;
static uint16_t floatToF88(float c) { return (uint16_t)(c * 256.0f); }
enum class CmdQueueResult { Queued, Dropped };
static CmdQueueResult addCommandToQueue(const char* c, size_t n, bool) { g_queued.assign(c, n); return CmdQueueResult::Queued; }
static void sendApiError(int s, const char*) { g_http = s; }
static void sendCorsOriginHeader() {}
static void sendOTDirectOverridesJSON() { g_http = 200; }
"""

MAIN = r"""
@@ENTRY@@
  if (false) {}
@@BRANCHES@@
  else { g_ans += "NG"; return false; }
  return true;
}
static void run(const std::string& s) { handleOTDirectCommand(s.c_str(), (int)s.size(), false); }
static void post() {
@@ROUTE@@
}
static void state() {
  printf("ans=%s|http=%d|queued=%s|tx=%s|list=%s|dirty=%d|marks=", g_ans.c_str(), g_http, g_queued.c_str(), g_tx.c_str(), settings.otd.sUnknownIds, g_dirty);
  for (uint8_t i = 0; i < otUnknownIdCount; i++) printf(i ? " %u" : "%u", otUnknownIds[i]);
  printf("|off=");
  bool first = true;
  for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (otSchedule[i].disabled) { printf(first ? "%u" : " %u", otSchedule[i].msgId); first = false; }
  printf("|strikes=");
  first = true;
  for (unsigned i = 0; i < 128; i++) if (getUnknownCount((uint8_t)i)) { printf(first ? "%u" : " %u", i); first = false; }
  printf("|ovr=");
  first = true;
  for (auto& o : otResponseOverrides) if (o.active) { printf(first ? "%u:%04X" : " %u:%04X", o.msgId, o.value); first = false; }
  printf("|mod=");
  first = true;
  for (auto& o : otResponseModifiers) if (o.active) { printf(first ? "%u:%04X" : " %u:%04X", o.msgId, o.value); first = false; }
  printf("\n");
}
// x <command>: run it. p <query>: POST the overrides route, then run what it queued. b <list>: a boot with this stored list.
// o <id>: the boiler refused this Data-ID three times. r <id>: the thermostat reads it, the boiler answers 00AA.
int main() {
  char line[256];
  while (fgets(line, sizeof line, stdin)) {
    std::string a(line + 2); while (!a.empty() && (a.back() == '\n' || a.back() == '\r')) a.pop_back();
    g_ans.clear(); g_tx.clear(); g_queued.clear(); g_http = 0; g_dirty = 0;
    if (line[0] == 'x') run(a);
    else if (line[0] == 'p') {
      Request r; currentRequest = &r;
      while (!a.empty()) {
        size_t n = a.find('&'); std::string one = a.substr(0, n); a = n == std::string::npos ? "" : a.substr(n + 1);
        size_t e = one.find('='); r.query[one.substr(0, e)].v.s = one.substr(e + 1);
      }
      post();
      if (!g_queued.empty()) run(g_queued);
    } else if (line[0] == 'b') {
      otUnknownIdCount = 0;
      for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) otSchedule[i].disabled = false;
      strlcpy(settings.otd.sUnknownIds, a.c_str(), sizeof(settings.otd.sUnknownIds));
      otdRestorePersistedCommands();
    } else if (line[0] == 'o') {
      const uint8_t id = (uint8_t)atoi(a.c_str());
      for (int i = 0; i < 3; i++) incUnknownCount(id);
      for (uint8_t i = 0; i < OT_SCHEDULE_SIZE; i++) if (otSchedule[i].msgId == id) otSchedule[i].disabled = true;
    } else if (line[0] == 'r') {
      const unsigned long id = strtoul(a.c_str(), nullptr, 10);
      char b[16]; snprintf(b, sizeof b, "%04lX", otdSrReply(id << 16, (4UL << 28) | (id << 16) | 0x00AAUL) & 0xFFFF);
      g_ans = b;
    }
    state();
  }
  return 0;
}
"""

COMMANDS = ("AA", "DA", "SR", "CR", "UI", "KI", "RM", "CM", "TP")


def between(src, start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


def braced(src, head):
    m = re.search(head, src, re.M)
    if not m:
        raise AssertionError("not found: " + head)
    depth = 0
    for j in range(src.index("{", m.start()), len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[m.start():j + 1]
    raise AssertionError("unbalanced: " + head)


def marked(src, name):
    return between(src, "// --- %s begin\n" % name, "// --- %s end" % name)


def program(otd, rest):
    compat = text(COMPAT)
    accessors = cut(compat, "inline const char* argCompat(const char* name)") + cut(compat, "inline bool hasArgCompat(const char* name)")
    a = rest.index('if (!hasArgCompat("action") || !hasArgCompat("msgid"))')
    route = rest[a:rest.index("    } else {\n      sendApiMethodNotAllowed(", a)]
    parts = [
        PRE.replace("@@ACCESSORS@@", accessors).replace("@@SETTINGS@@", braced(text(TYPES), r"^struct OTDirectSettingsSection \{") + ";"),
        "\n".join(re.findall(r"^static constexpr uint32_t OT_\w+_INTERVAL_MS .*$", otd, re.M)),
        between(otd, "struct OTScheduleEntry {", "#undef R_ENTRY"),
        "static constexpr uint8_t OT_SCHEDULE_SIZE = sizeof(otSchedule) / sizeof(otSchedule[0]);",
        cut(otd, "static inline void setOTParityBit("),
        between(otd, "// SR/CR response override table", "// Apply an active override to a thermostat frame"),
        braced(otd, r"^static inline bool otdPicMandatoryId\("),
        marked(otd, "otdPicDecimal"),
        marked(otd, "otdPersist"),
        marked(otd, "otdRestorePersistedCommands"),
        cut(otd, "static void setResponseModifier("),
        cut(otd, "static void clearResponseModifier("),
        cut(otd, "static inline bool otdPicBareValueCmd("),
        MAIN.replace("@@ENTRY@@", between(otd, "bool handleOTDirectCommand(const char* buf, int len, bool satOwn) {", "  // TASK-1150 / ADR-179"))
            .replace("@@BRANCHES@@", "\n".join(braced(otd, r"^  else if \(cmd0 == '%s' && cmd1 == '%s'\) \{" % tuple(c)) for c in COMMANDS))
            .replace("@@ROUTE@@", route),
    ]
    return "\n".join(parts)


class Gateway:
    def __init__(self, otd=None, rest=None):
        self.dir = tempfile.TemporaryDirectory()
        cpp = Path(self.dir.name) / "numbers.cpp"
        cpp.write_text(program(otd or text(OTD), rest or text(RESTAPI)), encoding="utf-8")
        self.exe = base.compile_cpp(cpp, Path(self.dir.name) / "numbers.exe")
        if self.exe is None:
            self.dir.cleanup()

    def go(self, *lines):
        """One process from a fresh start; one dict per line."""
        p = subprocess.run([str(self.exe)], input="".join(l + "\n" for l in lines), capture_output=True, text=True, timeout=60)
        rows = [dict(f.split("=", 1) for f in l.split("|")) for l in p.stdout.splitlines()]
        assert len(rows) == len(lines), p.stderr
        return rows


KEPT = ("list", "marks", "off", "strikes", "ovr", "mod")
NONE = dict.fromkeys(KEPT, "")
MANDATORY = (1, 3, 14, 17, 25)
# what is no number, a number that does not fit, and text after it; 261 is 5 in one byte
WRONG = (("abc", "SE"), ("", "SE"), ("-1", "SE"), ("+5", "SE"), (" 5", "SE"), ("5x", "SE"), ("5 ", "SE"), ("5,6", "SE"), ("256", "OR"), ("261", "OR"),
         ("99999999999", "OR"), ("128", "BV"), ("200x", "BV"))


def kept(row):
    return {k: row[k] for k in KEPT}


class Numbers(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.gw = Gateway()
        if cls.gw.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")
        cls.addClassCleanup(cls.gw.dir.cleanup)

    def refused(self, cmd, before, wrong):
        """Every wrong argument gives its code, sends nothing, and leaves all that the scene before it had set."""
        for arg, code in wrong:
            with self.subTest(cmd + "=" + arg):
                rows = self.gw.go(*before, "x %s=%s" % (cmd, arg))
                self.assertEqual((rows[-1]["ans"], rows[-1]["tx"], rows[-1]["dirty"], kept(rows[-1])),
                                 (code, "", "0", kept(rows[-2]) if before else NONE))

    # --- 1: UI= ---------------------------------------------------------------------------------------------------------
    def test_1_ui_refuses_a_wrong_number_and_keeps_every_schedule_entry(self):
        self.refused("UI", (), WRONG + (("0", "BV"), ("000", "BV"), ("0x", "BV")))

    # --- 2: the Data-IDs that a boiler must know ----------------------------------------------------------------------------
    def test_2_ui_with_a_mandatory_id_answers_and_changes_nothing(self):
        for n in MANDATORY:
            with self.subTest(n):
                r = self.gw.go("x UI=%d" % n)[0]
                self.assertEqual((r["ans"], r["dirty"], kept(r)), ("UI: %d" % n, "0", NONE))

    def test_2_ui_with_another_id_works_as_before(self):
        for arg, n in (("5", 5), ("27", 27), ("127", 127), ("005", 5)):
            with self.subTest(arg):
                r = self.gw.go("x UI=" + arg)[0]
                self.assertEqual((r["ans"], r["dirty"], kept(r)), ("UI: %d" % n, "1", dict(NONE, marks=str(n), list=str(n), off=str(n))))
        r = self.gw.go("x UI=2")[0]                              # not in the send schedule: only the mark
        self.assertEqual((r["ans"], kept(r)), ("UI: 2", dict(NONE, marks="2", list="2")))

    def test_2_a_full_table_refuses_only_an_id_that_needs_a_place(self):
        rows = self.gw.go(*("x UI=%d" % n for n in range(40, 56)), "x UI=60", "x UI=40", "x UI=1")
        self.assertEqual([r["ans"] for r in rows[-3:]], ["NS", "UI: 40", "UI: 1"])
        self.assertEqual(len(rows[-1]["marks"].split()), 16)

    # --- 3: the list in the settings ------------------------------------------------------------------------------------------
    def test_3_a_stored_list_gives_back_no_mandatory_id(self):
        for stored, marks in (("0,1,27", "27"), ("0 1 27", "27"), ("27 0", "27"), ("0 1 3 14 17 25", ""), ("5 70 127", "5 70 127")):
            with self.subTest(stored):
                r = self.gw.go("b " + stored)[0]
                self.assertEqual((r["marks"], sorted(r["off"].split())), (marks, sorted(marks.split())))

    # --- 4: KI=, CR=, CM=, AA=, DA=. Each scene holds a state on 0 and on 5 that a wrong 0 or 5 would change ----------------------
    SCENES = (("KI", ("x UI=5", "o 0")), ("CR", ("x SR=0:1,2", "x SR=5:3,4")), ("CM", ("x RM=0:1234", "x RM=5:5678")),
              ("AA", ("o 0", "o 5")), ("DA", ("x UI=70",)))

    def test_4_wrong_numbers_change_nothing(self):
        for cmd, scene in self.SCENES:
            self.refused(cmd, scene, WRONG + ((("0", "BV"),) if cmd in ("AA", "DA") else ()))

    def test_4_good_numbers_answer_and_work_as_before(self):
        for cmd, scene, arg, ans, after in (
                ("KI", ("x UI=5", "o 0"), "0", "KI: 0", dict(NONE, marks="5", list="5", off="5")),
                ("KI", ("x UI=5", "o 0"), "5", "KI: 5", dict(NONE, off="0", strikes="0")),
                ("KI", (), "127", "KI: 127", NONE),
                ("CR", ("x SR=0:1,2", "x SR=5:3,4"), "0", "CR: 0", dict(NONE, ovr="5:0304")),
                ("CR", ("x SR=0:1,2", "x SR=5:3,4"), "5", "CR: 5", dict(NONE, ovr="0:0102")),
                ("CR", (), "0", "NF", NONE),
                ("CM", ("x RM=0:1234", "x RM=5:5678"), "0", "CM: 0", dict(NONE, mod="5:5678")),
                ("CM", ("x RM=0:1234", "x RM=5:5678"), "005", "CM: 5", dict(NONE, mod="0:1234")),
                ("AA", ("o 0", "o 5"), "5", "AA: 5", dict(NONE, off="0", strikes="0")),
                ("AA", (), "2", "NF", NONE),
                ("DA", (), "5", "DA: 5", dict(NONE, off="5")),
                ("DA", (), "127", "DA: 127", dict(NONE, off="127")),
                ("DA", (), "2", "NF", NONE)):
            with self.subTest(cmd + "=" + arg):
                r = self.gw.go(*scene, "x %s=%s" % (cmd, arg))[-1]
                self.assertEqual((r["ans"], kept(r)), (ans, after))

    # --- 5: the REST call ---------------------------------------------------------------------------------------------------------
    def test_5_a_wrong_msgid_is_refused_and_nothing_is_queued(self):
        for action in ("ui", "ki", "cr", "cm", "sr", "rm"):
            for msgid in ("abc", "5x", "-0", "-1", "+5", " 5", "5 ", "", "0005", "128", "256", "261", "5.0", "0x5"):
                with self.subTest(action + " " + repr(msgid)):
                    r = self.gw.go("p action=%s&msgid=%s&value=1A" % (action, msgid))[0]
                    self.assertEqual((r["http"], r["queued"], r["ans"], kept(r)), ("400", "", "", NONE))

    def test_5_sr_gives_the_thermostat_the_hex_value(self):
        for value, data in (("0100", "0100"), ("0014", "0014"), ("14", "0014"), ("3C00", "3C00"), ("9", "0009"), ("ffff", "FFFF"), ("0", "0000")):
            with self.subTest(value):
                post, answer = self.gw.go("p action=sr&msgid=18&value=" + value, "r 18")
                self.assertEqual((post["http"], post["ovr"], answer["ans"]), ("200", "18:" + data, data))
        self.assertEqual(self.gw.go("r 18")[0]["ans"], "00AA")      # without the override: what the boiler said
        r = self.gw.go("p action=sr&msgid=127&value=FFFF")[0]       # the longest command
        self.assertEqual((r["queued"], r["ovr"]), ("SR=127:255,255", "127:FFFF"))

    def test_5_rm_keeps_hex_and_the_other_actions_work_as_before(self):
        for value in ("0100", "14", "3C00"):
            r = self.gw.go("p action=rm&msgid=18&value=" + value)[0]
            self.assertEqual((r["http"], r["queued"], r["mod"]), ("200", "RM=18:" + value, "18:%04X" % int(value, 16)))
        for scene, action, msgid, queued, after in (
                ((), "ui", "5", "UI=5", dict(NONE, marks="5", list="5", off="5")),
                (("x UI=5",), "ki", "005", "KI=5", NONE),
                (("x SR=0:1,2",), "cr", "0", "CR=0", NONE),
                (("x RM=127:1",), "cm", "127", "CM=127", NONE)):
            with self.subTest(action):
                r = self.gw.go(*scene, "p action=%s&msgid=%s" % (action, msgid))[-1]
                self.assertEqual((r["http"], r["queued"], kept(r)), ("200", queued, after))

    # --- 6: TP= -----------------------------------------------------------------------------------------------------------------------
    def test_6_tp_refuses_a_wrong_number_and_sends_nothing(self):
        self.refused("TP", (), (
            ("11:5=abc", "SE"), ("11:5=", "SE"), ("11:5=3x", "SE"), ("11:5=-1", "SE"), ("11:5= 3", "SE"), ("11:5=3=4", "SE"), ("11:5=256", "OR"),
            ("11:abc=3", "SE"), ("11:=3", "SE"), ("11:5x=3", "SE"), ("11:5 =3", "SE"), ("11:256=3", "OR"),
            ("11:abc", "SE"), ("11:", "SE"), ("11:5x", "SE"), ("11:5:6", "SE"), ("11:256", "OR"), ("11", "SE"), ("11x:5", "SE"), ("11=5", "SE"),
            ("abc:5", "SE"), (":5", "SE"), ("", "SE"), ("-11:5", "SE"), ("12:5", "BV"), ("12", "BV"), ("0:5=3", "BV"), ("300:1", "OR"), ("267:5=3", "OR"),
            ("13:5=3", "SE"), ("91:5=3", "SE"), ("108:5=3", "SE"), ("13:5=300", "SE")))

    def test_6_a_good_tp_is_sent_and_answered_as_before(self):
        for arg, frame in (("11:12=80", "100B0C50"), ("11:5", "000B0500"), ("11:0=0", "100B0000"), ("11:0", "000B0000"), ("13:5", "000D0500"),
                           ("89:255=255", "1059FFFF"), ("91:255", "005BFF00"), ("106:1=2", "106A0102"), ("108:0", "006C0000")):
            with self.subTest(arg):
                r = self.gw.go("x TP=" + arg)[0]
                self.assertEqual((r["ans"], r["tx"], kept(r)), ("TP: " + arg, frame, NONE))
        r = self.gw.go("x TP=011:005=020")[0]
        self.assertEqual((r["ans"], r["tx"]), ("TP: 11:5=20", "100B0514"))


    # --- a command without a value ------------------------------------------------------------------------------------------
    def test_a_missing_value_is_answered_with_se(self):
        for cmd in ("UI", "KI", "CR", "CM", "AA", "DA", "TP"):
            with self.subTest(cmd):
                r = self.gw.go("x %s=" % cmd)[0]
                self.assertEqual((r["ans"], r["tx"], r["dirty"], kept(r)), ("SE", "", "0", NONE))


@unittest.skipIf(OLD, "the wrong variants are made from the present code")
class WrongVariants(unittest.TestCase):
    """The checks above see each of these mistakes, for its own reason."""

    def variant(self, otd=(), rest=()):
        def apply(src, pairs):
            for a, b in pairs:
                self.assertEqual(src.count(a), 1, a)
                src = src.replace(a, b)
            return src
        gw = Gateway(apply(text(OTD), otd), apply(text(RESTAPI), rest))
        if gw.exe is None:
            self.skipTest("no host C++ compiler, or the variant does not compile")
        self.addCleanup(gw.dir.cleanup)
        return gw

    def test_the_end_of_the_text_before_the_range(self):
        gw = self.variant(otd=[('  if (n < lowest || n > 127) return "BV";\n  if (*end) return "SE";\n', '  if (*end) return "SE";\n  if (n < lowest || n > 127) return "BV";\n')])
        self.assertEqual(gw.go("x UI=200x")[0]["ans"], "SE")

    def test_no_check_of_the_end_of_the_text(self):
        gw = self.variant(otd=[('  if (n < lowest || n > 127) return "BV";\n  if (*end) return "SE";\n', '  if (n < lowest || n > 127) return "BV";\n')])
        self.assertEqual(gw.go("x UI=5x")[0]["marks"], "5")

    def test_ui_marks_a_mandatory_id(self):
        gw = self.variant(otd=[("    if (!otdPicMandatoryId(msgId)) {", "    if (true) {")])
        self.assertEqual(gw.go("x UI=1")[0]["marks"], "1")

    def test_the_restore_takes_every_id(self):
        gw = self.variant(otd=[(" || otdPicMandatoryId((uint8_t)id) || isUnknownId((uint8_t)id)) continue;", " || isUnknownId((uint8_t)id)) continue;")])
        self.assertEqual(gw.go("b 0,1,27")[0]["marks"], "0 1 27")

    def test_rest_sends_the_hex_text_of_sr(self):
        gw = self.variant(rest=[('PSTR("SR=%u:%u,%u"), msgid, data >> 8, data & 0xFF', 'PSTR("SR=%u:%s"), msgid, valRaw')])
        self.assertEqual(gw.go("p action=sr&msgid=18&value=0100", "r 18")[1]["ans"], "0064")

    def test_rest_takes_a_long_msgid(self):
        gw = self.variant(rest=[("strlen(msgidRaw) > 3 || ", "")])
        self.assertEqual(gw.go("p action=ui&msgid=0005")[0]["http"], "200")

    def test_the_entry_does_not_let_a_bare_tp_in(self):
        gw = self.variant(otd=[("    case 'T': return c1 == 'T' || c1 == 'C' || c1 == 'P';", "    case 'T': return c1 == 'T' || c1 == 'C';")])
        self.assertEqual(gw.go("x TP=")[0]["ans"], "")

    def test_tp_does_not_look_after_the_value(self):
        gw = self.variant(otd=[('      if (!err && *p) err = "SE";   // text after the value\n', "")])
        self.assertEqual(gw.go("x TP=11:5=3x")[0]["tx"], "100B0503")


if __name__ == "__main__":
    unittest.main()
