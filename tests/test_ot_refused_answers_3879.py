#!/usr/bin/env python3
"""TASK-3879: a refused or empty OpenTherm answer is not published as a value, and PS=1 and discovery use the right names.

The test cuts the REAL code out of OTGW-Core.h and OTGW-Core.ino: the frame handler printAndPublishOTframe(), both validity
rules, every print_* decoder, the publish gates, the PS=1 summary parser and the value source record. Only the outside is
stubbed: the MQTT send, the log and SAT. A frame goes in as the text line the PIC prints. Out comes what the firmware would
publish, the stored value, the time stamp and the source of the value.

Refused answers (audit point B1): Read-Data then Unknown-DataID for MsgID 0, 70 and 101.
Empty Write-Ack (B3): MsgID 98 and 71. PS=1 (B7): topics of MsgID 15 and the recorded source. Discovery (B10): the row of
solar_storage_system_type, together with the index table the firmware looks the rows up with.

Not covered: the PIC, a real broker and Home Assistant.
Old-vs-fix: OTGW_SRC_DIR points at another copy of src/OTGW-firmware.
Run: python tests/test_ot_refused_answers_3879.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("OTGW_SRC_DIR", ROOT / "src" / "OTGW-firmware"))


def text(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def between(src, begin, end, include_end=False):
    a = src.index(begin)
    b = src.index(end, a + len(begin))
    return src[a:b + (len(end) if include_end else 0)]


def func(src, head):
    """The definition whose text starts with head, up to the brace that closes it at the start of a line."""
    m = re.search(r"^" + re.escape(head) + r"[^;{]*\{", src, re.M)
    if not m:
        raise AssertionError("definition not found: " + head)
    return src[m.start():src.index("\n}\n", m.start()) + 3]


PRE = r"""
#include <cctype>
#include <climits>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
typedef uint8_t byte;
typedef const char* PGM_P;
struct __FlashStringHelper;
#define PROGMEM
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define PSTR(s) (s)
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define pgm_read_ptr(p) (*(const void* const*)(p))
#define strcpy_P strcpy
#define snprintf_P snprintf
#define HAS_REMOTE_TELEMETRY 0
#define MQTT_TOPIC_MAX_LEN 200
#define portENTER_CRITICAL(x) ((void)0)
#define portEXIT_CRITICAL(x) ((void)0)
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define OTDebugTf(...) ((void)0)
#define OTDebugT(x) ((void)0)
#define OTDebugFlush() ((void)0)
#define CoreMQTTDebugTf(...) ((void)0)
#define coreMQTTDebugOn() false
enum { CoreMQTT };
#define CBOOLEAN(b) ((b) ? "true" : "false")
template <class T, class U> static void PROGMEM_readAnything(const U* s, T& d) { d = *s; }
template <class T> static T minT(T a, T b) { return a < b ? a : b; }
static size_t t_strlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static size_t t_strlcat(char* d, const char* s, size_t n) { size_t l = strlen(d); return l >= n ? n + strlen(s) : l + t_strlcpy(d + l, s, n - l); }
#define strlcpy t_strlcpy
#define strlcat t_strlcat
#define strlcat_P t_strlcat
#define strlcpy_P t_strlcpy
static char* t_utoa(unsigned long v, char* b, int) { sprintf(b, "%lu", v); return b; }
static char* t_itoa(long v, char* b, int) { sprintf(b, "%ld", v); return b; }
#define utoa t_utoa
#define itoa t_itoa
static char* dtostrf(double v, signed char w, unsigned char p, char* b) { sprintf(b, "%*.*f", w, p, v); return b; }
static uint32_t g_ms = 1000;
static uint32_t millis() { return g_ms; }
"""

STUBS = r"""
enum { SAT_SRC_GAS_BOILER = 1, SAT_SRC_HEAT_PUMP = 2 };
void recordValueSource(uint8_t id, uint8_t src);
OpenthermData_t OTdata, delayedOTdata, tmpOTdata;
static char ot_log_buffer[1024];
static void ClrLog() { ot_log_buffer[0] = 0; }
static void AddLog(const char* s) { strlcat(ot_log_buffer, s, sizeof(ot_log_buffer)); }
static void AddLogf(const char* f, ...) { char t[400]; va_list a; va_start(a, f); vsnprintf(t, sizeof(t), f, a); va_end(a); AddLog(t); }
#define AddLogf_P AddLogf
static void AddLogln() {}
static void sendLogToWebSocket(const char*) {}
static const char* skipOTLogTimestamp(const char* s) { return s; }
static struct { struct { bool bEnable = true, bOnChangePublishing = false, bUseLegacyOtTopics = false, bSeparateSources = false; uint16_t iInterval = 0; } mqtt; } settings;
static struct {
  struct { bool bMQTTGate = false; } debug;
  struct { bool bConnected = true; } mqtt;
  struct { bool bThermostatState = true; uint32_t iTrThermostatMs = 0, iToutsideBoilerMs = 0; int feedTboiler = 0, feedTret = 0;
           time_t tBoilerLastSeen = 0, tThermostatLastSeen = 0; } otBus;
  struct { uint16_t iId15Boiler = 0; uint8_t iShVerdict = 0, iDetectedHeatingSource = 0; } sat;
} state;
enum class OTBusLivenessTrigger : uint8_t { Frame, FirstFrame, Tick };
static void evaluateOTBusLiveness(OTBusLivenessTrigger) {}
static uint32_t mqttSendSuccessCount = 0;
// every publish the gate lets through is one output line
static bool sendMQTTData(const char* t, const char* v, bool = false) { if (!mqttPublishAllowed) return false; mqttSendSuccessCount++; printf("PUB %s=%s\n", t, v); return true; }
static bool sendMQTTData(const __FlashStringHelper* t, const char* v, bool = false) { return sendMQTTData((const char*)t, v); }
static bool sendMQTTData(const __FlashStringHelper* t, const __FlashStringHelper* v, bool = false) { return sendMQTTData((const char*)t, (const char*)v); }
static bool publishMQTTOnOff(const char* t, bool on) { return sendMQTTData(t, on ? "ON" : "OFF"); }
static bool publishMQTTOnOff(const __FlashStringHelper* t, bool on) { return sendMQTTData((const char*)t, on ? "ON" : "OFF"); }
static void publishToSourceTopic(const char*, const char*, byte) {}
static const __FlashStringHelper* toFlashStringHelper(PGM_P p) { return (const __FlashStringHelper*)p; }
static void copyProgmemString(char* d, size_t n, PGM_P s) { strlcpy(d, s, n); }
static void appendProgmemSuffix(char* d, size_t n, PGM_P s) { strlcat(d, s, n); }
static void beginStatusBurst() {} static void endStatusBurst() {} static void incrementStatusBurstPublishCount() {}
static bool isMsgIdReservedInActiveProfile(uint8_t) { return false; }
static const char* activeOTSpecProfileName_P() { return "x"; }
static bool getMQTTConfigDone(uint8_t) { return true; } static void setMQTTConfigPending(uint8_t) {}
static void feedWatchDog() {}
static void enterPSMode(const char*, const char*, bool) {}
static void updateDHWWaterMeter(float, uint32_t) {}
static void satNoteSlaveConfig(uint8_t) {} static void satDetectManufacturer(uint8_t) {} static void satSetHeatingSourceHint(bool) {}
static void satFrostOnThermostatFrame(uint8_t, uint8_t, uint16_t) {} static void satOnThermostatSetpoint(float) {} static void satOnBoilerCsFrame() {} static void satOnBoilerCsWrite(bool, bool, float) {}
static void controlPicAnswer9(uint16_t) {} static void controlPicSetpoint(uint16_t) {} static bool isOTDirectEnabled() { return false; }
static void pmChainOnBoilerResponse(uint8_t) {}
static bool otOverrideOnThermostatSetpoint(float) { return false; }
enum class SatFeedEvent { None }; static SatFeedEvent satFeedEventForFrame(bool, bool, bool, bool, bool) { return SatFeedEvent::None; } static void satFeedNote(int&, SatFeedEvent, uint32_t) {}
enum class SatShVerdict : uint8_t { Unknown = 0 }; static SatShVerdict satShVerdictForFrame(bool, bool, bool, bool, bool) { return SatShVerdict::Unknown; }
enum { OT_SUPPORT_LIST_THERMOSTAT = 1, OT_SUPPORT_LIST_BOILER = 2 };
static uint8_t otSupportListsDirty = 0; static bool boilerUnknown28ThisBoot = false;
static uint8_t boilerLastMasterWasWrite[32], boilerUnsupportedWrite[32], boilerUnsupportedRead[32], boilerAckedRead[32], boilerAckedWrite[32], thermostatSentWrite[32], thermostatSentRead[32];
static bool boilerFileDirty, thermostatFileDirty, boilerUnsupportedDirty;
void recordOTOverride(uint8_t, uint8_t, float) {} static void endOTOverride(uint8_t) {}
const char* messageTypeToString(OTLibMessageType) { return ""; }
static char otTopic[200];
"""

MAIN = r"""
// One bus frame as the PIC prints it: a source letter and 8 hex digits, for example "B70460000".
static void frame(const char* s) {
  memset(&OTdata, 0, sizeof(OTdata));
  strlcpy(OTdata.buf, s, sizeof(OTdata.buf));
  OTdata.value = strtoul(s + 1, nullptr, 16);
  OTdata.type = (OTdata.value >> 28) & 7; OTdata.masterslave = (OTdata.type >> 2) & 1;
  OTdata.id = (OTdata.value >> 16) & 0xFF; OTdata.valueHB = (OTdata.value >> 8) & 0xFF; OTdata.valueLB = OTdata.value & 0xFF;
  OTdata.rsptype = s[0] == 'B' ? OTGW_BOILER : s[0] == 'T' ? OTGW_THERMOSTAT : s[0] == 'R' ? OTGW_REQUEST_BOILER : OTGW_ANSWER_THERMOSTAT;
  printAndPublishOTframe();
}
static void show() {
  auto& d = OTcurrentSystemState;
  printf("STATE 0=%04X 70=%04X 101=%04X 71=%u 77=%u 78=%u 87=%u 98=%04X 15=%04X\n", d.Statusflags, d.StatusVH, d.SolarStorageStatus,
         (unsigned)d.ControlSetpointVH, (unsigned)d.RelativeVentilation, (unsigned)d.RelativeHumidityExhaustAir,
         (unsigned)d.NominalVentilationValue, d.RFstrengthbatterylevel, d.MaxCapacityMinModLevel);
  printf("TIME 0=%u\n", (unsigned)getMsgLastUpdated(0));
}
// Arguments, in order: a frame, +N (the clock goes N s on), PS:<line>, SRC:<id>, SHOW.
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    printf("> %s\n", a);
    if (a[0] == '+') g_ms += 1000UL * strtoul(a + 1, nullptr, 10);
    else if (!strncmp(a, "PS:", 3)) processPSSummary(a + 3, (int)strlen(a + 3));
    else if (!strncmp(a, "SRC:", 4)) printf("SRC %s=%s\n", a + 4, valueSourceName((uint8_t)atoi(a + 4)));
    else if (!strcmp(a, "SHOW")) show();
    else frame(a);
  }
  return 0;
}
"""


def source():
    h, core, fwh = text("OTGW-Core.h"), text("OTGW-Core.ino"), text("OTGW-firmware.h")
    src_enum = re.search(r"enum : uint8_t \{ OT_VALSRC_NONE[^}]*\};", fwh).group(0)
    mark = text("OToverrideMark.h").replace("#pragma once", "") if (SRC / "OToverrideMark.h").exists() else ""   # TASK-3981
    header = (mark + "\n" + between(h, "typedef struct {\n\tuint16_t \tStatusflags", "#define OT_MSGID_MAX 133", True) + "\n"
              + "extern bool mqttPublishAllowed;\n"
              + between(h, "struct OTPublishGate {", "\n};", True) + "\n"
              + between(h, "enum OTGW_response_type {", "// External declarations for global variables")
              + between(h, "enum OTOverrideKind", "extern OTOverrideEntry_t"))
    tracking = between(core, "static constexpr uint8_t MQTT_TRACKED_RESPONSE_ID_COUNT", "struct OT_cmd_t cmdqueue[")
    accessors = between(core, "float OpenthermData_t::f88() {", "const char *messageTypeToString(")
    label = func(core, "const char *messageIDToString(OTLibMessageID message_id)")
    binary = between(core, "const char *byte_to_binary(int x)", "}  //byte_to_binary", True) + "\n"
    rules = between(core, "}  //byte_to_binary", "// =====================[ MQTT throttle helpers ]").split("\n", 1)[1]
    gates = between(core, "static char mqttPublishSourceTag(byte masterslave)", "void requestMQTTRepublishAll()")
    gates = re.sub(r"DebugTf\((?:[^;]|;(?!\n))*;\n", ";\n", gates)
    gate_id = between(core, "// shouldPublishMQTTForID - returns true", "void print_date(uint16_t& value)")
    # the override store (ADR-118) is left out: recordOTOverride() is a stub
    gate_id = gate_id.replace(between(gate_id, "//===================[ ADR-118 Gateway-Override Store ]", "//===================[ OT Message Field Formatters ]"), "")
    dates = func(core, "void print_date(uint16_t& value)") + func(core, "void print_daytime(uint16_t& value)")
    summary = between(core, "static const uint8_t PSSUMMARY_MSGIDS_OLD[25]", "};", True) + "\n" + \
        between(core, "static const uint8_t PSSUMMARY_MSGIDS_NEW[34]", "};", True) + "\n" + \
        between(core, "static bool parseStrictSignedLong(", "// TASK-1314: a return water temperature")
    decode = between(core, "static bool decodeAndPublishStatusAndConfigValue(OTLibMessageID msgId)",
                     "static void decodeAndPublishOTValue()") + func(core, "static void decodeAndPublishOTValue()")
    record = between(core, "// begin boiler-answer record", "// end boiler-answer record")
    handler = func(core, "static void printAndPublishOTframe()")
    return "\n".join((PRE, src_enum, header, tracking, STUBS, accessors, label, binary, rules, gates, gate_id, dates,
                      summary, decode, record, handler, MAIN))


class Decoder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(), encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe", gcc_flags=("-w",), cl_flags=("/w", "/utf-8", "/bigobj"), tail=6000)
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_steps(self, *steps):
        r = subprocess.run([str(self.exe), *steps], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        out, step = [], None
        for line in r.stdout.splitlines():
            if line.startswith("> "):
                step = []
                out.append(step)
            else:
                step.append(line)
        self.assertEqual(len(out), len(steps), r.stdout)
        return out

    @staticmethod
    def pub(lines):
        return dict(l[4:].split("=", 1) for l in lines if l.startswith("PUB "))

    # ---- #1 a refusal is no status ----
    def refused(self, request, good, answers):
        for answer in answers:
            with self.subTest(answer=answer):
                o = self.run_steps(request, good, "SHOW", "+7", request, "SHOW", "+5", answer, "SHOW")
                self.assertTrue(self.pub(o[1]), "the normal answer must publish, otherwise this test proves nothing")
                self.assertEqual(self.pub(o[7]), {}, "a refusal was published as a status")
                self.assertEqual(o[8], o[5], "a refusal changed a stored value or moved the time of the request")

    def test_refused_ventilation_status(self):
        self.refused("T00460100", "B4046015F", ("B70460000", "B60460000"))

    def test_refused_solar_status(self):
        self.refused("T00650200", "B40650235", ("B70650000", "B60650000"))

    def test_refused_boiler_status(self):
        self.refused("T00000300", "B4000030A", ("B70000000", "B60000000"))

    def test_refusal_without_an_earlier_answer(self):
        for request, answer in (("T00460100", "B70460000"), ("T00650200", "B70650000"), ("T00000300", "B70000000")):
            with self.subTest(answer=answer):
                self.assertEqual(self.pub(self.run_steps(request, answer)[1]), {})

    # ---- #2 a normal exchange stays as it was ----
    def test_normal_status_exchange(self):
        o = self.run_steps("T00460F00", "B40460F5F", "T00650200", "B40650235", "T00000300", "B4000030A", "SHOW")
        on, off = "ON", "OFF"
        self.assertEqual(self.pub(o[0]), {"status_vh_master": "VPMF----", "ventilation_enabled": on, "ventilation_bypass_position": on,
                                          "ventilation_bypass_mode": on, "ventilation_free_mode": on})
        self.assertEqual(self.pub(o[1]), {"status_vh_slave": "FVPAF-D-", "ventilation_fault": on, "ventilation_active": on,
                                          "ventilation_bypass_status": on, "ventilation_bypass_automatic": on, "ventilation_free_status": on,
                                          "ventilation_diagnostic": on})
        self.assertEqual(self.pub(o[2]), {"solar_storage_master_mode": "2"})
        self.assertEqual(self.pub(o[3]), {"solar_storage_fault": on, "solar_storage_mode_status": "2", "solar_storage_slave_status": "3"})
        master, slave = self.pub(o[4]), self.pub(o[5])
        self.assertEqual((master["status_master"], master["ch_enable"], master["dhw_enable"], master["cooling_enable"]), ("CD---W--", on, on, off))
        self.assertEqual((slave["status_slave"], slave["central_heating"], slave["flame"], slave["fault_indication"]), ("-C-F----", on, on, off))
        self.assertTrue(o[6][0].startswith("STATE 0=030A 70=0F5F 101=0235 "), o[6][0])

    # ---- #3 an empty Write-Ack is no value ----
    def test_write_ack_keeps_the_radio_sensor_status(self):
        o = self.run_steps("T10620107", "SHOW", "BD0620000", "SHOW")
        self.assertEqual(self.pub(o[0])["RFSensorStatusInformation_battery_indication"], "battery_ok")
        self.assertEqual(self.pub(o[0])["RFSensorStatusInformation_sensor_index"], "1")
        self.assertEqual(self.pub(o[2]), {}, "the empty Write-Ack was published")
        self.assertEqual(o[3], o[1])

    def test_write_ack_keeps_the_ventilation_setpoint(self):
        o = self.run_steps("T10470032", "SHOW", "B50470000", "SHOW")
        self.assertIn(" 71=50 ", o[1][0])
        self.assertIn(" 71=50 ", o[3][0], "the empty Write-Ack replaced the stored setpoint")

    def test_read_ack_of_the_ventilation_values(self):
        o = self.run_steps("B404D0028", "B404E0037", "B40573C00", "SHOW")
        self.assertEqual(self.pub(o[0])["RelativeVentilation"], "40")
        self.assertEqual(self.pub(o[1])["RelativeHumidityExhaustAir"], "55")
        self.assertEqual(self.pub(o[2])["NominalVentilationValue"], "60")
        self.assertIn(" 77=40 78=55 87=60 ", o[3][0])

    # ---- #4 and #5 PS=1 ----
    # a line of PIC firmware 5 and later: 34 fields, one per entry of PSSUMMARY_MSGIDS_NEW
    PS = {0: "00000011/00001010", 1: "45.00", 6: "00000011/00000001", 15: "24/20", 33: "80", 48: "60/40", 49: "75/25", 70: "00000001/00000010",
          71: "30", 77: "35", 116: "1234"}

    def ps_line(self):
        ids = [int(x) for x in re.findall(r"\*/\s*(\d+)", between(text("OTGW-Core.ino"), "PSSUMMARY_MSGIDS_NEW[34]", "};"))]
        self.assertEqual(len(ids), 34)
        kinds = dict(re.findall(r"\{\s*(\d+),\s*\w+\s*,\s*(ot_\w+)", text("OTGW-Core.h")))
        default = {"ot_f88": "20.00", "ot_u16": "7", "ot_s16": "8", "ot_u8": "9", "ot_u8u8": "1/2", "ot_s8s8": "3/4", "ot_flag8flag8": "00000000/00000000"}
        return "PS:" + ",".join(self.PS.get(i, default[kinds[str(i)]]) for i in ids), {i: kinds[str(i)] for i in ids}

    def test_summary_topics(self):
        line, _ = self.ps_line()
        p = self.pub(self.run_steps(line)[0])
        self.assertEqual((p.get("MaxCapacityMinModLevel_hb_u8"), p.get("MaxCapacityMinModLevel_lb_u8")), ("24", "20"))
        self.assertNotIn("MaxCapacityMinModLevel_value_hb", p)
        self.assertEqual((p["TdhwSetUBTdhwSetLB_value_hb"], p["TdhwSetUBTdhwSetLB_value_lb"]), ("60", "40"))
        self.assertEqual((p["MaxTSetUBMaxTSetLB_value_hb"], p["MaxTSetUBMaxTSetLB_value_lb"]), ("75", "25"))

    def test_summary_and_live_use_the_same_topics_for_15(self):
        line, _ = self.ps_line()
        o = self.run_steps(line, "B400F1814")
        self.assertEqual({k: v for k, v in self.pub(o[0]).items() if k.startswith("MaxCapacity")}, self.pub(o[1]))

    def test_summary_records_the_source_of_every_type(self):
        line, kinds = self.ps_line()
        h = text("OTGW-Core.h")
        no_echo = {int(i) for i in re.findall(r"\{\s*(\d+),\s*(?:OT_WRITE|OT_RW)\b.*\bfalse\s*\}", h)}   # ADR-097: no value from a summary
        out = self.run_steps(line, *[f"SRC:{i}" for i in kinds])
        got = {i: out[n + 1][0].split("=")[1] for n, i in enumerate(kinds)}
        self.assertEqual(got, {i: ("none" if i in no_echo else "summary") for i in kinds})
        self.assertTrue({"ot_f88", "ot_u16", "ot_u8u8", "ot_s8s8", "ot_flag8flag8"} <= {kinds[i] for i in kinds if i not in no_echo})


class DiscoveryRows(unittest.TestCase):
    """#6: a discovery row belongs to the ID whose decoder publishes the topic, and the index table finds it."""

    def rows(self):
        cpp = text("MQTTHaDiscovery.cpp")
        labels = dict(re.findall(r'^const char (ha_lbl_\w+)\[\]\s+PROGMEM\s*= "([^"]*)";', cpp, re.M))
        out = {}
        for table, index in (("mqttHaSensors", "mqttHaSensorIndex"), ("mqttHaBinSensors", "mqttHaBinSensorIndex")):
            body = between(cpp, f"PROGMEM {table}[] = {{", "\n};")
            rows = [(int(i), labels.get(l, l)) for i, l in re.findall(r"^\s*\{\s*(\d+),\s*[^,]+,\s*(ha_lbl_\w+)", body, re.M)]
            idx = [int(v, 0) for v in re.findall(r"^\s*(0x[0-9A-Fa-f]+|\d+),?\s*//", between(cpp, f"{index}[256] = {{", "\n};"), re.M)]
            self.assertEqual(len(idx), 256, index)
            out[table] = (rows, idx)
        return out

    def published(self, head):
        body = "".join(func(text("OTGW-Core.ino"), h) for h in head)
        return set(re.findall(r'"([a-z][a-z_]*)"', body)) - {"ON", "OFF"}

    def test_rows_match_the_publishing_decoder(self):
        pub = {70: self.published(("static void publishMasterStatusVHState(", "static void publishSlaveStatusVHState(")),
               101: self.published(("void print_solar_storage_status(",)),
               103: self.published(("void print_solarstorage_slavememberid(",))}
        rows = [r for t in self.rows().values() for r in t[0]]
        for msgid, topics in pub.items():
            self.assertTrue(topics)
            announced = {l for i, l in rows if i == msgid}
            self.assertTrue(announced)
            self.assertEqual(announced - topics, set(), f"MsgID {msgid} announces a topic it does not publish")
            others = {(i, l) for i, l in rows if l in topics and i != msgid}
            self.assertEqual(others, set(), f"a topic of MsgID {msgid} is announced under another ID")

    def test_index_finds_the_first_row(self):
        for table, (rows, idx) in self.rows().items():
            for msgid in (70, 101, 103, 113):
                with self.subTest(table=table, msgid=msgid):
                    first = next((n for n, r in enumerate(rows) if r[0] == msgid), 0xFFFF)
                    self.assertEqual(idx[msgid], first)
        rows, idx = self.rows()["mqttHaBinSensors"]
        self.assertIn((103, "solar_storage_system_type"), rows)
        self.assertEqual(rows[idx[103]], (103, "solar_storage_system_type"))


if __name__ == "__main__":
    unittest.main()
