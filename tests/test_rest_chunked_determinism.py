#!/usr/bin/env python3
"""TASK-1910: a chunked REST body gains an extra '}' when a field is read live instead of from the snapshot.

    python tests/test_rest_chunked_determinism.py
    OTGW_CHUNK_REV=<sha> python tests/test_rest_chunked_determinism.py     # another revision (old vs fix)

restSendChunked() (jsonChunked.h) re-runs the emit closure for every TCP window and copies bytes
[index, index+maxLen) through RestChunkWindow; a pass that lands 0 bytes ends the response. That needs
byte-identical output on every pass (the file's DETERMINISM CONTRACT). device/info read three heap
values live in its closure (internal_free, internal_maxblk, psram_free; restAPI.ino). Under a
connection storm the heap moves between passes: when a value gains a digit between the pass that
sent the last bytes and the pass that should find the end, that pass returns the last byte again,
the closing '}'. That is 09's body: a complete object plus one '}' (2 open, 3 close).

Part 1 (mechanism): the real RestChunkWindow class, sliced from jsonChunked.h, driven by a filler loop
like AsyncChunkedResponse (index = bytes produced so far), over an emit whose one number grows by a
digit between passes. Part 2 (gate): no restSendChunked() closure in restAPI.ino reads the heap live.

Added after beta.787 answered device/info with broken JSON (byte 5609, status 200): part 2 only looked for heap calls and
millis(), so ten hd_pace_* counters passed. Part 3 runs the REAL field lines of device/info with the REAL JsonEmit over the
piece borders measured on two units (2745, then 2864 per piece) and lets each value change before a piece. Part 4 (gate) reads
every answer in pieces in src/ and refuses every name that is not the snapshot, a local, a pure function or constant per boot.
What it cannot reach: a value that changes inside a function on the lists below; each entry says why it is there.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
REV = os.environ.get("OTGW_CHUNK_REV")


def read(rel):
    if REV is None:
        return (REPO / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
    return subprocess.run(["git", "-C", str(REPO), "show", f"{REV}:{rel}"], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.replace("\r\n", "\n")


HARNESS = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
struct Print {
  virtual size_t write(uint8_t b) = 0;
  virtual size_t write(const uint8_t* buf, size_t size) = 0;
  size_t print(const char* s) { return write((const uint8_t*)s, strlen(s)); }
  virtual ~Print() {}
};
@@WINDOW@@
static int g_pass = 0;
static int g_growAt = -1;          // pass from which the live value has one digit more
static void emit(Print& p) {       // {"a":{"internal_free":NNNN,"x":1}}
  char num[16];
  snprintf(num, sizeof(num), "%d", g_pass >= g_growAt && g_growAt >= 0 ? 10000 : 9999);
  p.print("{\"a\":{\"internal_free\":"); p.print(num); p.print(",\"x\":1}}");
  g_pass++;
}
int main(int argc, char** argv) {
  const size_t win = (size_t)atoi(argv[1]);
  g_growAt = atoi(argv[2]);
  std::string body;
  uint8_t buf[2048];
  for (int guard = 0; guard < 100; ++guard) {          // AsyncChunkedResponse filler loop
    RestChunkWindow w(buf, win, body.size());
    emit(w);
    if (w.written() == 0) break;
    body.append((const char*)buf, w.written());
  }
  printf("%s\n", body.c_str());
  return 0;
}
"""

LIVE = re.compile(r"\b(heap_caps_get_free_size|heap_caps_get_largest_free_block|ESP\.getFree\w*|ESP\.getMaxAlloc\w*|"
                  r"platformFreeHeap|platformMaxFreeBlock|millis)\s*\(")


def with_list(src, closure):
    """The settings answer hands its list to a plain function (TASK-3023): read that body in the place of the call."""
    m = re.search(r"^ *(emit\w+)\(je, live\.get\(\), nullptr\);\n", closure, re.M)
    if not m:
        return closure
    a = src.index("{\n", src.index("static void %s(" % m[1])) + 2
    return closure[:m.start()] + "const char* only = nullptr;\n" + src[a:src.index("\n}", a) + 1] + closure[m.end():]


def chunked_closures(src):
    out, i = [], 0
    while True:
        a = src.find('restSendChunked("application/json", [', i)
        if a < 0:
            return out
        b = src.find("\n  });", a)
        out.append((src.count("\n", 0, a) + 1, with_list(src, src[a:b])))
        i = b


class RestChunkedDeterminism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hdr = read("src/OTGW-firmware/jsonChunked.h")
        a = hdr.find("class RestChunkWindow : public Print {")
        b = hdr.find("};", a)
        if a < 0 or b < 0:
            raise AssertionError("RestChunkWindow not found in jsonChunked.h")
        window = hdr[a:b + 2].replace("  using Print::write;\n", "")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(HARNESS.replace("@@WINDOW@@", window).replace("#include <string>", "#include <string>\n#include <cstdlib>"),
                       encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.rest = read("src/OTGW-firmware/restAPI.ino")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_body(self, win, grow_at):
        return subprocess.run([str(self.exe), str(win), str(grow_at)], capture_output=True, text=True,
                              check=True).stdout.strip()

    def test_stable_emit_gives_the_exact_body(self):
        self.assertEqual(self.run_body(8, -1), '{"a":{"internal_free":9999,"x":1}}')

    def test_a_digit_gained_before_the_end_pass_repeats_the_closing_brace(self):
        good = '{"a":{"internal_free":9999,"x":1}}'
        passes = -(-len(good) // 8)                     # windows that carry bytes
        body = self.run_body(8, passes)                 # the value grows on the end-detect pass
        self.assertEqual(body, good + "}", "09's symptom: a complete object plus one '}'")

    def test_no_chunked_closure_reads_the_heap_live(self):
        found = []
        for line, body in chunked_closures(self.rest):
            for m in LIVE.finditer(body):
                found.append(f"restAPI.ino closure at line {line}: {m.group(1)}()")
        self.assertEqual(found, [], "volatile values must come from the closure's snapshot")


# ---- part 3: the real device/info lines over the measured piece borders ------------------------------------------------
FIRST, NEXT = 2745, 2864          # measured on two units, beta.787: 5744 send buffer, 119 B headers, 8 B per piece
BLOCK_AT = 2767                   # first of these fields in the measured body
COUNTERS = {f"{g}Pace{k}Count": f"hd_pace_{g}_{k.lower()}" for g in ("sat", "drip", "conn", "ovr", "stats") for k in ("No", "Live")}
FLAGS = {"settingsRebootPending": "settings_reboot_pending", "restartNeedsPowerCut": "restart_needs_power_cut",
         "boardHasOutputPin": "has_output_pin", "wifiNetworkStored": "wifi_stored"}
SOURCES = ["otgw_asyncws_parse_refused", *COUNTERS, *FLAGS, "LittleFSupdateIncomplete"]
FIELDS = ["hd_parse_refused", *COUNTERS.values(), *FLAGS.values(), "fsupdateincomplete"]

PIECES = r"""
#include "Arduino.h"
#include "platform.h"
#include "jsonEmit.h"
#include <cstdlib>
#include <memory>
#include <string>
static int g_n[@@N@@];                 // per source: 0 = before the change, 1 = after
@@STUBS@@
@@STRUCT@@
@@WINDOW@@
static size_t g_pad1 = 0, g_pad2 = 0;
int main(int argc, char** argv) {
  const int source = atoi(argv[1]), changeAt = atoi(argv[2]);   // changeAt: the piece before which the value changes
  g_pad1 = (size_t)atoi(argv[3]); g_pad2 = (size_t)atoi(argv[4]);
  for (int& n : g_n) n = 0;
  if (changeAt == 0) g_n[source] = 1;                            // already changed when the answer starts
@@MAKE@@
  auto emit = [@@CAPTURE@@](JsonEmit& je) {
    je.beginObject();
    je.field(F("a"), std::string(g_pad1, 'a').c_str());
@@LINES@@
    je.field(F("b"), std::string(g_pad2, 'b').c_str());
    je.field(F("perf_settings_render_ms"), (uint32_t)0);
    je.field(F("perf_settings_chunks"), (uint32_t)0);
    je.endObject();
  };
  std::string body; static uint8_t buf[4096];
  for (int piece = 0; piece < 20; ++piece) {
    if (piece == changeAt) g_n[source] = 1;
    RestChunkWindow w(buf, piece == 0 ? @@FIRST@@ : @@NEXT@@, body.size());
    JsonEmit je(w); emit(je);
    if (w.written() == 0) break;
    body.append((const char*)buf, w.written());
  }
  printf("%s\n", body.c_str());
  return 0;
}
"""


class DeviceInfoOverThePieceBorders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rest = read("src/OTGW-firmware/restAPI.ino")
        closure = next(b for _, b in chunked_closures(rest) if 'F("hd_pace_sat_no")' in b)
        lines = [ln for f in FIELDS for ln in re.findall(r'^\s*je\.field\(F\("' + f + r'"\).*$', closure, re.M)]
        if len(lines) != len(FIELDS):
            raise AssertionError(f"{len(lines)} of {len(FIELDS)} device/info lines found")
        m = re.search(r"// \[device-info-live:begin\]\n(.*?)// \[device-info-live:end\]", rest, re.S)
        stubs = ""
        for i, name in enumerate(SOURCES):
            if name in COUNTERS:
                stubs += f"static uint32_t {name}() {{ return g_n[{i}] ? 10u : 9u; }}\n"
            elif name in FLAGS:
                stubs += f"static bool {name}() {{ return g_n[{i}] == 0; }}\n"      # true -> false, one byte more
            elif name.startswith("LittleFS"):
                stubs += f"#define {name} (g_n[{i}] == 0)\n"
            else:
                stubs += f"#define {name} (g_n[{i}] ? 10u : 9u)\n"
        hdr = read("src/OTGW-firmware/jsonChunked.h")
        a = hdr.index("class RestChunkWindow : public Print {")
        cpp = PIECES
        for k, v in {"N": len(SOURCES), "STUBS": stubs, "STRUCT": m[1] if m else "", "LINES": "\n".join(lines),
                     "WINDOW": hdr[a:hdr.index("};", a) + 2], "CAPTURE": "live" if m else "", "FIRST": FIRST, "NEXT": NEXT,
                     "MAKE": "  auto live = std::make_shared<const DeviceInfoLive>();" if m else ""}.items():
            cpp = cpp.replace(f"@@{k}@@", str(v))
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        for f in (Path(__file__).resolve().parent / "stubs").glob("*.h"):
            shutil.copy(f, t / f.name)
        emit = re.sub(r"#include\s*<(Arduino|platform)\.h>", r'#include "\1.h"', read("src/OTGW-firmware/jsonEmit.h"))
        (t / "jsonEmit.h").write_text(emit, encoding="utf-8")
        (t / "pieces.cpp").write_text(cpp, encoding="utf-8")
        cls.exe = compile_cpp(t / "pieces.cpp", t / "pieces.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        # put the fields and the end of the body where they are on the unit
        small = cls.body(0, -1, 0, 0)
        cls.pad1 = BLOCK_AT - small.index('"hd_parse_refused"')
        cls.pad2 = FIRST + NEXT - small.index(',"perf_settings_chunks"') - cls.pad1

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def body(cls, source, change_at, pad1, pad2):
        r = subprocess.run([str(cls.exe), str(source), str(change_at), str(pad1), str(pad2)], capture_output=True, text=True, check=True)
        return r.stdout.rstrip("\r\n")

    def test_the_model_has_the_measured_borders(self):
        good = self.body(0, -1, self.pad1, self.pad2)
        self.assertEqual(good.index('"hd_parse_refused"'), BLOCK_AT)
        self.assertEqual(good[5609:], ',"perf_settings_chunks":0}')
        json.loads(good)

    def test_each_field_shows_its_own_source(self):
        # source i changed before the first piece: exactly field i differs, so no two values are swapped
        good = json.loads(self.body(0, -1, self.pad1, self.pad2))
        for i, name in enumerate(SOURCES):
            got = json.loads(self.body(i, 0, self.pad1, self.pad2))
            self.assertEqual({k: v for k, v in got.items() if good[k] != v},
                             {FIELDS[i]: 10 if type(good[FIELDS[i]]) is int else False}, name)

    def test_a_value_that_changes_between_two_pieces_does_not_touch_the_answer(self):
        good = self.body(0, -1, self.pad1, self.pad2)
        bad = []
        for i, name in enumerate(SOURCES):
            for piece in (1, 2, 3):          # before the second piece, the third piece, and the pass that finds the end
                got = self.body(i, piece, self.pad1, self.pad2)
                if got != good:
                    try:
                        json.loads(got)
                        why = "valid JSON, other bytes"
                    except json.JSONDecodeError as e:
                        why = f"{e.msg} (char {e.pos})"
                    bad.append(f"{name} before piece {piece + 1}: {why}")
        self.assertEqual(bad, [], "the answer changed:\n" + "\n".join(bad))


# ---- part 4: every answer in pieces, every name it reads ---------------------------------------------------------------
PURE = set("""
CCONOFF CSTR F PSTR dBmtoQuality dtostrf fabsf isnan linkDeadChipText linkDeadEntryText linkDeadRecordValid ethLogLinkText
ethLogRegisterText ethLogCableText ethLogTrafficText platformModuleKindFrom platformModuleKindSlug platformModuleNameFrom platformResetRawLabel roundf
satConfirmStateName satFrostRoomSourceName satFrostStateName satPowerSrcName satPrimaryRoomSourceName satReportedLastCycleClass satSunElevationSource satTuneConfidence satTuneHistAt
satTuneReasonName signal_quality_perc_quad snprintf_P strcasecmp_P strcmp_P strlcpy strnlen verifyOutcomeLabel
satBLESendStatusJSON satEmitStatusLive satEmitStatusZones
""".split())   # the result follows from the arguments (the last three also read settings.*)
PER_BOOT = {
    "ESP.getFlashChipSize": "chip", "ESP.getPsramSize": "chip", "psramFound": "chip", "platformHasPsram": "chip",
    "platformModuleName": "eFuse, read once", "platformReadModuleEfuse": "eFuse, read once",
    "platformResetRawCode": "reset cause", "lastReset": "written in setup()", "lastResetRaw": "written in setup()",
    "g_extWdResetAtBoot": "written during boot", "sBootFlash": "cacheBootFlashInfo() in setup()", "flashMode": "table",
    "platformRunningAppSha": "running image", "platformCoreVersion": "build", "platformSdkVersion": "build",
    "otdPicCompatVersion": "build", "partitionLayout": "partition table", "partitionLayoutExpected": "build",
    "hasSpareAppOtaSlot": "partition table", "hasSafeboot": "partition table and the safeboot image",
    "firmwareOtaPath": "from the two above", "statusPixelGpio": "board map",
    "graphHistRing": "slots older than the margin of GRAPH_HIST_MARGIN slots do not change", "graphHistEmitJson": "same",
}
# Found and not repaired yet. A name may only leave this list together with its repair; a new one is a failure.
OPEN = {
    "sendDeviceInfoV2": {"settings"},
    "handleDebugDump": {"settings"},
    "sendDeviceSettings": {"settings"},
    "satSendStatusJSON": {"settings"},
}
WORDS = set("""if else for return const auto bool char int float double long unsigned static true false nullptr sizeof void
static_cast reinterpret_cast while do switch case default break continue struct uint8_t uint16_t uint32_t int8_t int16_t int32_t size_t JsonEmit __FlashStringHelper je NAN f UL""".split())


def strip(code):
    """Comments and the text in quotes out, in one pass: a // in a string is no comment."""
    pat = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'|/\*.*?\*/|//[^\n]*'
    return re.sub(pat, lambda m: '""' if m[0][0] == '"' else "0" if m[0][0] == "'" else " ", code, flags=re.S)


@functools.lru_cache(maxsize=None)
def type_names():
    """Names of the structs, classes, enums and typedefs in src/; a name after "struct" in a comment does not count."""
    out = subprocess.run(["git", "-C", str(REPO), "grep", "-hP", r"^\s*(typedef\s+)?(struct|class|enum|using)\s",
                          *([REV] if REV else []), "--", "src"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    return set(re.findall(r"^\s*(?:typedef\s+)?(?:struct|enum\s+class|enum|class|using)\s+([A-Za-z_]\w*)", out, re.M)) | {"Print", "String"}


def names_read(closure):
    """Every outside name in a closure, chains kept to what matters (settings.* is one name)."""
    head = closure[:closure.index("{")]
    body = closure[closure.index("{"):]
    body = strip(body)
    body = re.sub(r"^\s*#.*$", "", body, flags=re.M)
    own = set()                                                                         # what the answer holds itself
    for item in filter(None, (x.strip() for x in head[head.index("[") + 1:head.rindex("]")].split(","))):
        name, _, value = item.partition("=")
        own.add(name.strip(" &"))
        body += "\n" + strip(value) + ";"                                                # [t = millis()] reads millis
    types = set()
    # a declaration is "type name" or "type* name" / "type& name"; the type must be a built-in, end in _t or be a struct, class or
    # enum of src/, so that a && b and a * b do not count as one
    for typ, op, var in re.findall(r"(?<![\w.])(?<!->)([A-Za-z_]\w*)(\s*[&*]\s*|\s+)([A-Za-z_]\w*)\s*(?=[=;\[,):{])", body):
        if typ in ("return", "else") or not (typ in WORDS or typ.endswith("_t") or typ in type_names()):
            continue
        types.add(typ)
        own.add(var)
    own |= set(re.findall(r",\s*(\w+)\s*=[^=]", body))                                 # float a = 0, b = 0;
    out = set()
    for m in re.finditer(r"(?<![\w.])(?<!->)[A-Za-z_]\w*(?:(?:\.|->|::)[A-Za-z_]\w*)*", body):
        name = m[0]
        root = re.split(r"\.|->|::", name)[0]
        if root in WORDS or root in own or root in types :
            continue
        if re.fullmatch(r"(?:\w+::)*_?[A-Z][A-Z0-9_]*", name) and not re.match(r"\s*[(\[]", body[m.end():]):   # a constant, not a macro call or an array
            continue
        if name in PURE or name in PER_BOOT or root in PER_BOOT:
            continue
        out.add("settings" if root == "settings" else name)
    return out


def all_answers():
    """{function: names} of every restSendChunked() call in src/."""
    out, calls = {}, 0
    files = subprocess.run(["git", "-C", str(REPO), "grep", "-l", "restSendChunked(", *([REV] if REV else []), "--", "src"],
                           capture_output=True, text=True, check=True).stdout.split()
    for f in files:
        rel = f.split(":", 1)[-1]
        src = read(rel)
        calls += len(re.findall(r"(?<!void )\brestSendChunked\(", strip(src)))      # every call, also one behind an if
        if not rel.endswith(".ino"):
            continue
        for line, body in chunked_closures(src):
            fn = re.findall(r"^[\w][\w \*]*?\b(\w+)\([^;]*?\)\s*\{?\s*$", "\n".join(src.split("\n")[:line - 1]), re.M)[-1]
            out[fn] = names_read(body)
    return out, calls


class EveryAnswerInPiecesReadsItsSnapshot(unittest.TestCase):
    def test_device_info_makes_its_block_once_before_it_sends(self):
        src = strip(read("src/OTGW-firmware/restAPI.ino"))
        self.assertIn("struct DeviceInfoLive {", src)
        block = src[src.index("struct DeviceInfoLive {"):].split("};", 1)[0].split("{", 1)[1]
        fields = [ln.strip() for ln in block.split("\n") if ln.strip()]
        for ln in fields:
            self.assertRegex(ln, r"^const (uint32_t|bool)\s+\w+\s*=\s*[^=].*;$")
        self.assertEqual(len(fields), len(FIELDS), "part 3 must know each field of the block")
        head, rest = src[src.index("void sendDeviceInfoV2()\n"):].split("restSendChunked(", 1)
        self.assertEqual(head.count("auto live = std::make_shared<const DeviceInfoLive>();"), 1)
        self.assertNotIn("DeviceInfoLive", rest[:rest.index("\n}")])

    def test_the_reader_finds_a_live_name_in_each_form(self):
        for line, want in (
                ("je.field(F(\"x\"), gLive);", {"gLive"}),
                ("je.field(F(\"x\"), snap->a && gLive);", {"gLive"}),
                ("je.field(F(\"x\"), snap->a * gLive);", {"gLive"}),
                ("je.field(F(\"x\"), snap->a & gLive);", {"gLive"}),
                ("je.field(F(\"x\"), snap->a && gLive); je.field(F(\"y\"), gLive);", {"gLive"}),
                ("je.field(F(\"x\"), LIVE_VALUE());", {"LIVE_VALUE"}),
                ("je.value(LIVE_ARR[0]);", {"LIVE_ARR"}),
                ("je.field(F(\"x\"), snap->a == ns::SHARE_ON);", set()),        # a constant of a namespace (TASK-3835)
                ("je.field(F(\"x\"), ns::gLive);", {"ns::gLive"}),
                ("je.field(F(\"x\"), ns::LIVE_VALUE());", {"ns::LIVE_VALUE"}),
                ("je.value(ns::LIVE_ARR[0]);", {"ns::LIVE_ARR"}),
                ("je.value(OTGWs0pulseCount * OTGWs0powerkw);", {"OTGWs0pulseCount", "OTGWs0powerkw"}),
                ("je.field(F(\"x\"), LittleFSmounted & LittleFSupdateIncomplete);", {"LittleFSmounted", "LittleFSupdateIncomplete"}),
                ("je.field(F(\"x\"), snap->a >gLive);", {"gLive"}),
                ("je.field(F(\"x\"), \"http://a\"); je.field(F(\"y\"), millis());", {"millis"}),
                ("const SatPowerRange pr = getIt(); je.field(F(\"x\"), pr.minKw);", {"getIt"}),
                ("const uint8_t n = snap->n; for (uint8_t i = 0; i < n; i++) je.value(i * SOME_LIMIT);", set()),
                ("const char* p = snap->p; const SatTuneStep& s = snap->s; je.field(F(\"x\"), p); je.value(s.a); // gLive", set())):
            self.assertEqual(names_read("[snap](JsonEmit& je) {\n" + line + "\n}"), want, line)
        self.assertEqual(names_read("[snap, s = &state](JsonEmit& je) {\nje.value(s->a);\n}"), {"state"})
        self.assertEqual(names_read("[snap, t0 = millis()](JsonEmit& je) {\nje.value(t0);\n}"), {"millis"})

    def test_no_answer_reads_a_setting_live_that_the_firmware_changes(self):
        """fBoilerCapacity and fBoilerMinPower follow MsgID 15 of the boiler, the others a thermostat, MQTT or the self-tune."""
        own = re.compile(r"\bsettings\.(sat\.(?:fBoilerCapacity|fBoilerMinPower|fTargetTemp|fHeatingCurveCoeff|fThermalCoeff|bEnabled|bSimulation"
                         r"|iHeatingMode)|otd\.iVentSetpoint)\b")
        self.assertEqual(own.findall("je.field(settings.sat.fBoilerCapacity);"), ["sat.fBoilerCapacity"])
        found = {}
        for rel in ("src/OTGW-firmware/restAPI.ino", "src/OTGW-firmware/SATcontrol.ino", "src/OTGW-firmware/graphHistoryStuff.ino"):
            for line, body in chunked_closures(read(rel)):
                hits = own.findall(strip(body))
                if hits:
                    found[f"{rel}:{line}"] = sorted(set(hits))
        self.assertEqual(found, {})

    def test_all_calls_are_seen(self):
        got, calls = all_answers()
        self.assertEqual(len(got), calls)
        self.assertGreaterEqual(calls, 5)

    def test_no_name_outside_the_lists(self):
        got, _ = all_answers()
        self.assertEqual({k: sorted(v) for k, v in got.items() if v}, {k: sorted(v) for k, v in OPEN.items()},
                         "left: what the answers read live; right: the known open ones")


if __name__ == "__main__":
    unittest.main(verbosity=2)
