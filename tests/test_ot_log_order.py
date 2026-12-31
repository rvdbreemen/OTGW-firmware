#!/usr/bin/env python3
"""TASK-3234 (2.x): OT log lines carry their own arrival time and stay in PIC order.

The real processOT() (and, on the fix, its helpers) is cut from src/OTGW-firmware/OTGW-Core.ino and compiled with a
host C++ compiler; only what it touches is stubbed. The stubs record, in call order, every line that reaches the OT
log (sendLogToWebSocket) and every event line (sendEventToWebSocket), and a settable clock feeds getOTLogTimestamp().
Scenario: thermostat frame T1 at 10.000, boiler frame B1 at 10.100, the PIC prints "Error 03" at 10.150, then T2 at
11.100. Expected: T1, B1, Error 03 in this order, each log line stamped with its own arrival time.
OTGW_CORE_INO points at another copy of OTGW-Core.ino (old-vs-fix). Run: python tests/test_ot_log_order.py
"""
import os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
import hostcc  # TASK-3645: tests/ is on sys.path (this file's own folder)

REPO = Path(__file__).resolve().parent.parent
CORE = Path(os.environ.get("OTGW_CORE_INO", REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino"))


def region(text):
    text = text.replace("\r\n", "\n")
    p = text.index("void processOT(const char *buf, int len, bool suppressOutput, bool localAnswer, bool replayed){")
    a = text.find("static bool bOTframeDelayed")
    a = p if a < 0 else min(a, p)
    end = text.index("\n}\n", p) + 3
    # TASK-3578: the non-frame line handling moved out of processOT() into processOTnonFrameLine().
    q = text.find("static void processOTnonFrameLine(const char *buf, int len, bool replayed){", end)
    if q >= 0:
        end = text.index("\n}\n", q) + 3
    return text[a:end]


PRE = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdarg>
#include <string>
#include <vector>
#include <ctime>
#include <cmath>
#ifndef _MSC_VER   // TASK-3578: g++/clang++ as well as MSVC
#include <strings.h>
#define _stricmp strcasecmp
#endif
typedef uint8_t byte;
#define PROGMEM
#define F(s) (s)
#define PSTR(s) (s)
#define strstr_P strstr
#define strcasecmp_P _stricmp
#define snprintf_P snprintf
#define siscanf sscanf
#define OTTRACE 0
#define OT_MSGID_MAX 133
#define MQTT_HA_INDEX_NONE 255
#define OTGW_BANNER "OpenTherm Gateway"
#ifdef _MSC_VER
static size_t strlcpy(char*d,const char*s,size_t n){size_t l=strlen(s);if(n){size_t c=l>=n?n-1:l;memcpy(d,s,c);d[c]=0;}return l;}
static size_t strlcpy(char*d,const std::string&s,size_t n){return strlcpy(d,s.c_str(),n);}
#endif
enum { OTGW_UNKNOWN, OTGW_BOILER, OTGW_THERMOSTAT, OTGW_REQUEST_BOILER, OTGW_ANSWER_THERMOSTAT, OTGW_PARITY_ERROR };
enum { OT_READ_DATA = 0, OT_WRITE_DATA = 1, OT_INVALID_DATA = 2, OT_RESERVED = 3, OT_READ_ACK = 4, OT_WRITE_ACK = 5, OT_DATA_INVALID = 6, OT_UNKNOWN_DATA_ID = 7 };
enum OTmsgcmd_t { OT_READ, OT_WRITE, OT_RW, OT_UNDEF };
enum OTtype_t { ot_f88, ot_s16, ot_s8s8, ot_u16, ot_u8u8, ot_flag8, ot_flag8flag8, ot_special, ot_flag8u8, ot_u8, ot_undef };
struct OTlookup_t { int id; OTmsgcmd_t msgcmd; OTtype_t type; const char* label; const char* friendlyname; const char* unit; bool pubOnChange; };
struct OpenthermData_t {
  char buf[10]; byte len; uint32_t value; byte masterslave; byte type; byte id; byte valueHB; byte valueLB; byte rsptype;
  byte skipthis; byte bGatewaySubstituted; byte bAnswerOverride; byte bLocalAnswer; byte bReplayed; byte overrideMark; time_t time; char logts[16]; float f88() const { return 0; } uint16_t u16() const { return 0; }
};
struct OTdataStruct { uint32_t error01 = 0, error02 = 0, error03 = 0, error04 = 0; };
static OTdataStruct OTcurrentSystemState;
OpenthermData_t OTdata, delayedOTdata, tmpOTdata;
OTlookup_t OTlookupitem;
const OTlookup_t OTmap[134] = {};
#define PROGMEM_readAnything(src, dst) ((dst) = *(src))
// --- log sink, in call order -------------------------------------------------------------------------------------
static char ot_log_buffer[320]; static size_t ot_log_pos = 0;
static std::vector<std::string> g_stream;
static unsigned g_clock_ms = 0;
static const char* getOTLogTimestamp() { static char b[16]; snprintf(b, sizeof b, "%02u:%02u:%02u.%03u000", 0u, (g_clock_ms/60000)%60, (g_clock_ms/1000)%60, g_clock_ms%1000); return b; }
static void ClrLog() { ot_log_buffer[0] = 0; ot_log_pos = 0; }
static void AddLog(const char* s) { size_t l = strlen(s); if (ot_log_pos + l < sizeof ot_log_buffer) { memcpy(ot_log_buffer + ot_log_pos, s, l + 1); ot_log_pos += l; } }
static void AddLogf(const char* f, ...) { va_list a; va_start(a, f); char t[200]; vsnprintf(t, sizeof t, f, a); va_end(a); AddLog(t); }
static void AddLogln() { AddLog("\r\n"); }
static void sendLogToWebSocket(const char* s) { std::string x(s); while (!x.empty() && (x.back()=='\n'||x.back()=='\r')) x.pop_back(); g_stream.push_back("LOG   " + x); }
static void sendEventToWebSocket(char, const char* s) { g_stream.push_back(std::string("EVENT ") + s); }
static const char* skipOTLogTimestamp(const char* s) { return s; }
static void OTGWDebugT(const char*) {} static void OTGWDebugFlush() {}
#define OTGWDebugTf(...) ((void)0)
#define OTGWDebugln(...) ((void)0)
#define OTGWDebugTln(...) ((void)0)
#define OTGWDebugT(...) ((void)0)
#define DebugTln(...) ((void)0)
#define Debugln(...) ((void)0)
#define OTDebugln(...) ((void)0)
#define DebugTf(...) ((void)0)
// --- the rest of what processOT touches: nothing that decides order or stamps ------------------------------------
static bool isvalidotmsg(const char* buf, int len) { bool r = (len == 9); r &= (buf[2] != ':'); char c = buf[0]; r &= (c=='T'||c=='B'||c=='A'||c=='R'||c=='E'); return r; }
static bool decodeAndPublishOTValue(...) { return true; }
static void sendMQTTData(...) {} static void setMsgLastUpdated(...) {}
static bool shouldPublishMQTTForID(...) { return false; } static bool is_value_valid(...) { return true; }
static void evaluateOTBusLiveness(...) {} static bool handleOTGWErrorCode(...) { return false; } static void reportOTGWEvent(...) {}
static void enterPSMode(...) {} static void leavePSMode(...) {} static void processPSSummary(...) {}
static void controlPicAnswer9(...) {} static void controlPicSetpoint(...) {} static void controlPicThermostatGone() {}
static bool isOTDirectEnabled() { return false; }
static const char picTok_TDis[] = "Thermostat disconnected";
#ifndef strcmp_P
#define strcmp_P strcmp
#endif
static void handlePRresponse(...) {} static void checkOTGWcmdqueue(...) {} static void removeFromCmdQueue(...) {}
static bool isOTGWStartupQuietPeriodActive() { return false; }
static uint32_t getFreeHeap() { return 30000; }

static unsigned millis() { return g_clock_ms; }
struct { struct { char sFwversion[24], sDeviceid[24], sType[24]; bool bAvailable = false; } pic;
         struct { bool bPSmode = false; time_t tBoilerLastSeen = 0, tThermostatLastSeen = 0, tRealBoilerLastSeen = 0; uint32_t iBoilerLastSeenMs = 0, iToutsideBoilerMs = 0;
                  float feedTboiler = 0, feedTret = 0; int pm25 = 0; } otBus;
         struct { uint8_t iShVerdict = 0; uint16_t iId15Boiler = 0; } sat; struct { bool bClassicPro = false; int eMode = 0; } hw; struct { char sGpio[8] = "", sTempSensor[4] = ""; } picSettings; } state;
// TASK-3981: the mark of a value of the gateway, tested in test_ot_override_mark_3981.py
struct OtMarkExchange {}; static byte otOverrideMarkNote(...) { return 0; } static bool otOutsideCanBeSensor(...) { return false; }
static bool otdRemoteOverrideActive() { return false; } static bool otLineShowsOverride() { return false; }
enum class SatShVerdict : uint8_t { Unknown = 0 };
static SatShVerdict satShVerdictForFrame(...) { return SatShVerdict::Unknown; }
static void satNotifyBoilerFrameSeen() {} static void satPm25NoteFrame(...) {}
enum class OTBusLivenessTrigger { FirstFrame, Frame };
static void checkCommandResponse(...) {} static bool handlePICStatusToken(const char*) { return false; }
struct OTStateLock {}; static unsigned long lastOTmsgMs;
enum class SatFeedEvent { None }; static SatFeedEvent satFeedEventForFrame(...) { return SatFeedEvent::None; } static void satFeedNote(...) {}
enum { OT_Tboiler = 25, OT_Tret = 28, OT_MaxTSet = 57, OT_MaxCapacityMinModLevel = 15, OT_TrSet = 16, OT_TSet = 1, OT_Statusflags = 0, OT_Tr = 24, OT_SUPPORT_LIST_THERMOSTAT = 1, OT_SUPPORT_LIST_BOILER = 2 };
static uint8_t otSupportListsDirty = 0; static bool boilerUnknown28ThisBoot = false;
static void stampThermostatRoomTemp() {} static void satOnThermostatSetpoint(float) {} static void satOnBoilerCsFrame() {}
#ifndef SAT_CS_WRITE   // a test that brings the real one defines it
static void satOnBoilerCsWrite(bool, bool, float) {}
#endif
 static void satFrostOnThermostatFrame(...) {} static void recordValueSource(...) {} static int otValueSourceOfFrame(...) { return 0; }
static void recordBoilerAnswer(...) {} static void pmChainOnBoilerResponse(int) {} static bool otFrameIsFreshOutsideTemp(const OpenthermData_t&) { return false; }
static const char* mqttPublishSourceTag(int) { return ""; } static bool is_value_valid_for_master_topic(...) { return true; }
#define CoreMQTTDebugTf(...) ((void)0)
#define OTDebugTf(...) ((void)0)
#define OTDebugT(...) ((void)0)
#define OTDebugFlush() ((void)0)
struct { struct { bool bEnable = false, bOTmessage = false; } mqtt; } settings;
struct { std::string firmwareVersion() { return "6.8"; } std::string processorToString() { return "pic"; } std::string firmwareToString() { return "fw"; } } OTGWSerial;
struct { char cmd[24]; int cmdlen = 0; } cmdqueue[4];
static int cmdQueueSize = 0;
static time_t epochBoilerlastseen, epochThermostatlastseen;
static uint8_t boilerLastMasterWasWrite[32], boilerUnsupportedWrite[32], boilerUnsupportedRead[32], boilerAckedRead[32], boilerAckedWrite[32],
               thermostatSentWrite[32], thermostatSentRead[32];
static bool boilerFileDirty, thermostatFileDirty, boilerUnsupportedDirty;
static uint32_t mqttSendSuccessCount = 0;
static struct { bool pending = false; } mqttPendingSlot;
static void confirmMQTTPublishSlot() {}
struct OTPublishGate { OTPublishGate(bool) {} };
static char cMsg[64];
static bool getMQTTConfigDone(...) { return true; } enum class OpenThermMessageType { X }; typedef OpenThermMessageType OTLibMessageType; static const char* messageTypeToString(OTLibMessageType) { return "T"; }
static uint32_t currentTrackedSeconds() { return 0; } static uint8_t readSensorIndex(int) { return 255; } static uint8_t readBinSensorIndex(int) { return 255; }
static uint32_t micros() { return g_clock_ms * 1000u; } static struct { uint32_t getFreeHeap() { return 30000; } } ESP; static void setMQTTConfigPending(bool) {}
'''

MAIN = r'''
static void feed(const char* s, unsigned at) { g_clock_ms = at; processOT(s, (int)strlen(s), false, false, false); }
int main() {
  feed("T10010000", 10000);   // thermostat frame 1
  feed("B40010000", 10100);   // boiler frame 1
  feed("Error 03", 10150);    // PIC line that is no OT frame
  feed("T10010000", 11100);   // thermostat frame 2 (retry, 1 s later)
  feed("B40010000", 11200);
  feed("Error 03", 11250);
  g_clock_ms = 12000; SERVICE();   // TASK-3578: a line parked behind the last B is handled once its pair window closed
  for (auto& l : g_stream) printf("%s\n", l.c_str());
  return 0;
}
'''


def _vcvars():   # TASK-3645: one place, tests/hostcc.py
    return hostcc.vcvars()


def compile_cpp(cpp, exe):
    # TASK-3645: the compiler choice lives in tests/hostcc.py (OTGW_HOST_CXX pins it)
    return hostcc.compile_cpp(cpp, exe, cl_flags=("/w",), tail=6000)


def run():
    body = region(CORE.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        svc = ("#define SERVICE() serviceDeferredOTlines()\n" if "void serviceDeferredOTlines()" in body
               else "#define SERVICE() ((void)0)\n")
        cpp.write_text(PRE + body + svc + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()


class OTLogOrder(unittest.TestCase):
    def test_order_and_stamps(self):
        lines = run()
        kinds = [l.split()[0] for l in lines]
        # frame T1, B1 are held back until the next line arrives; Error 03 must not overtake them
        i_err = [i for i, l in enumerate(lines) if "Error 03" in l and l.startswith("EVENT")]
        self.assertEqual(len(i_err), 2, lines)
        first = [l for l in lines[:i_err[0]] if l.startswith("LOG")]
        self.assertEqual(len(first), 2, "both frames before the first Error 03 must be logged before it:\n" + "\n".join(lines))
        # each frame carries the time of its own arrival (T1 at 00:10.000, B1 at 00:10.100), not the next frame's
        self.assertIn("00:00:10.000", first[0], lines)
        self.assertIn("00:00:10.100", first[1], lines)


if __name__ == "__main__":
    if "--print" in sys.argv:
        print("\n".join(run()))
    else:
        unittest.main()
