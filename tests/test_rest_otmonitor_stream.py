#!/usr/bin/env python3
"""TASK-3788: the otmonitor answer goes out entry by entry instead of from a buffer that holds all of it.

The page asks for GET /api/v2/otgw/otmonitor every 2 s. The old handler built the whole answer in memory (a buffer of 2048 B that grows
when the answer is longer) next to the 2872 B send buffer the web library takes for every answer.

The test compiles REAL code: sendOTmonitorV2() with everything it calls in jsonChunked.h, webServerCompat.h and jsonEmit.h, and the
library's sending code (AsyncAbstractResponse::write_send_buffs() and its callers, AsyncChunkedResponse, AsyncResponseStream) with the
core's cbuf.cpp. Fake are the heap (every allocation is counted), the header text, the TCP client and the values.

  * memory:  the most bytes in use during one answer, above the send buffer. Red on the old code;
  * same:    the answer has the keys, order and types of EXPECTED below, with no, one and 16 Dallas sensors. EXPECTED was taken from the
             old handler; run against the old sources (OTGW_SRC_DIR) the same cases are green there;
  * pieces:  every TCP window from 2872 to 5760 B gives the same bytes, and so does every piece size from the longest entry up; a smaller
             piece breaks the connection and never sends the closing piece;
  * moving:  values that get longer and shorter, entries and Dallas sensors that come and go between two pieces: always valid JSON;
  * lock:    taken once per piece with the bounded wait, never held between two pieces;
  * dip:     the send buffer cannot be allocated from round k on: no closing piece, and the acknowledge timeout ends the connection.
             When memory comes back in time the answer is complete;
  * start:   no memory for the answer object: counted, closed, and no exception leaves the handler. The library itself adds headers after
             the handler without catching anything; that is the same for every answer and is only counted here (library=).

What it cannot reach: lwIP, the real heap, and how a browser or Telegraf reads the pieces (bench).

OTGW_SRC_DIR=<dir> tests other firmware sources (the red run), OTGW_ESPASYNCWS_DIR=<dir> names the library source directory.
A skip is no evidence.

Run: python tests/test_rest_otmonitor_stream.py
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402
import test_rest_cut_answer_3710 as cut  # noqa: E402

SRC, REPO, read, function, region = cut.SRC, cut.REPO, cut.read, cut.function, cut.region

MOVING = 120     # cases with values that change between two pieces
STATUS = ["flamestatus", "chmodus", "chenable", "ch2modus", "ch2enable", "dhwmode", "dhwenable", "diagnosticindicator", "faultindicator",
          "coolingmodus", "coolingactive", "otcactive"]
ASF = ["servicerequest", "lockoutreset", "lowwaterpressure", "gasflamefault", "airtemp", "waterovertemperature"]
VALUES = [("outsidetemperature", "°C"), ("roomtemperature", "°C"), ("roomsetpoint", "°C"), ("remoteroomsetpoint", "°C"),
          ("controlsetpoint", "°C"), ("relmodlvl", "%"), ("maxrelmodlvl", "%"), ("boilertemperature", "°C"),
          ("returnwatertemperature", "°C"), ("dhwtemperature", "°C"), ("dhwsetpoint", "°C"), ("maxchwatersetpoint", "°C"),
          ("chwaterpressure", "bar")]


def expected(all_ids, s0, sensors):
    """(key, unit, kind of value) in the order of the old handler; sensors None = sensors off."""
    out = [(k, "", "onoff") for k in STATUS]
    if all_ids:
        out += [(k, "", "onoff") for k in ASF] + [("oemfaultcode", "", "number")]
        out += [(k, u, "number") for k, u in VALUES] + [("oemdiagnosticcode", "", "number")]
    if s0:
        out += [("s0powerkw", "kW", "number"), ("s0intervalcount", "", "number"), ("s0totalcount", "", "number")]
    out.append(("sensorsimulation", "", "bool"))
    if sensors is not None:
        out.append(("numberofsensors", "", "number"))
        out += [(f"28FF{i:02X}0011223344", "°C", "dallas") for i in range(sensors)]
    return out


def kind(v):
    if isinstance(v, bool):
        return "bool"
    return "onoff" if v in ("On", "Off") else "number" if isinstance(v, (int, float)) else repr(v)


LIB_CLASSES = r"""
#include <algorithm>
#include <array>
#include <ctime>
#include <functional>
#ifdef _MSC_VER
#define __attribute__(x)
#endif
#define async_ws_log_e(...) ((void)0)
#define RESPONSE_STREAM_BUFFER_SIZE 1460
#define CONFIG_LWIP_TCP_MSS 1436
#define CONFIG_LWIP_TCP_WND_DEFAULT 5760
#define ASYNC_RESPONCE_BUFF_SIZE CONFIG_LWIP_TCP_MSS * 2
#define ASYNCWEBSERVER_USE_CHUNK_INFLIGHT 1
#define RESPONSE_TRY_AGAIN 0xFFFFFFFF
#define TEMPLATE_PLACEHOLDER '%'
#define TEMPLATE_PARAM_NAME_LENGTH 32
static const char* const T_text_plain = "text/plain"; static const char* const T_Connection = "Connection"; static const char* const T_close = "close";
enum WebResponseState { RESPONSE_SETUP, RESPONSE_HEADERS, RESPONSE_CONTENT, RESPONSE_WAIT_ACK, RESPONSE_END, RESPONSE_FAILED };
typedef std::function<size_t(uint8_t*, size_t, size_t)> AwsResponseFiller;
typedef std::function<String(const String&)> AwsTemplateProcessor;

// The TCP client: what lwIP and AsyncTCP do as far as the sending code sees it.
struct Client {
  bool open = true, aborted = false; size_t win = 5760, queued = 0; std::string wire; uint32_t txAt = 0, ackAt = 0;
  void* pcb() { return open ? this : nullptr; }
  size_t space() const { return open && win > queued ? win - queued : 0; }
  size_t add(const char* p, size_t n) { n = std::min(n, space()); const bool q = g_armed; g_armed = false; wire.append(p, n); g_armed = q; queued += n; return n; }
  bool send() { if (!open) return false; txAt = g_ms; return true; }
  void close() { open = false; }
  void abort() { if (open) { open = false; aborted = true; } }
};
class AsyncWebServerRequest;
struct Header { String name, value; };
class AsyncWebServerResponse {
protected:
  int _code = 0; std::list<Header> _headers; String _contentType; size_t _contentLength = 0; bool _sendContentLength = true, _chunked = false;
  size_t _headLength = 0, _sentLength = 0, _ackedLength = 0, _writtenLength = 0; WebResponseState _state = RESPONSE_SETUP;
public:
  virtual ~AsyncWebServerResponse() {}
  void setCode(int c) { _code = c; }
  int code() const { return _code; }
  bool addHeader(const char* n, const char* v, bool = true) { _headers.push_back(Header{String(n), String(v)}); return true; }
  const std::list<Header>& headers() const { return _headers; }
  void _assembleHead(String& b, uint8_t) { b = _chunked ? "C\r\n\r\n" : "L\r\n\r\n"; }   // the text itself is not under test
  bool _started() const { return _state > RESPONSE_SETUP; }
  bool _finished() const { return _state > RESPONSE_WAIT_ACK; }
  virtual void _respond(AsyncWebServerRequest*) = 0;
  virtual size_t _ack(AsyncWebServerRequest*, size_t, uint32_t) = 0;
};
class AsyncBasicResponse : public AsyncWebServerResponse {
  String _content;
public:
  explicit AsyncBasicResponse(int code, const char* contentType = "", const char* content = "");
  void _respond(AsyncWebServerRequest*) override { _state = RESPONSE_END; }
  size_t _ack(AsyncWebServerRequest*, size_t, uint32_t) override { return 0; }
};
"""

HARNESS = r"""
#include "lib_impl.inc"          // the class declarations of WebResponseImpl.h
class AsyncWebServerRequest {
public:
  AsyncWebServerResponse* resp = nullptr; Client c; bool sent = false;
  ~AsyncWebServerRequest() { delete resp; }
  AsyncWebServerResponse* beginResponse(int code, const String& ct = String(), const char* body = "") { return new AsyncBasicResponse(code, ct.c_str(), body); }
  AsyncWebServerResponse* beginResponse(int code, const String& ct, const String& body) { return new AsyncBasicResponse(code, ct.c_str(), body.c_str()); }
  AsyncResponseStream* beginResponseStream(const char* ct, size_t n) { return new AsyncResponseStream(ct, n); }
  AsyncWebServerResponse* beginChunkedResponse(const char* ct, AwsResponseFiller f) { return new AsyncChunkedResponse(ct, f); }
  void send(AsyncWebServerResponse* r) { delete resp; resp = r; }
  void abort() { if (!sent) { sent = true; c.abort(); } }        // as the library: nothing any more once the answer has started
  Client* client() { return &c; }
  uint8_t version() const { return 1; }                          // HTTP/1.1
};
#include "lib_slices.inc"

static AsyncWebServerRequest* currentRequest = nullptr;
enum HTTPMethod { HTTP_GET, HTTP_HEAD, HTTP_POST, HTTP_PUT, HTTP_PATCH, HTTP_DELETE };
static HTTPMethod methodCompat() { return HTTP_GET; }
static const char* uriCompat() { return "/api/v2/otgw/otmonitor"; }
static const char* httpMethodToStr(HTTPMethod) { return "GET"; }
#define strstr_P strstr
#define _VERSION_PRERELEASE beta.1
#include "restGateDiag.h"
static RestGateKnobs g_restKnobs;
#include "heap_diag.inc"
typedef uint8_t DeviceAddress[8];
struct { HeapDiagSection heapdiag; struct { bool bSensorSim = false; } debug; } state;
struct { struct { bool bEnabled = false; } s0; struct { bool bEnabled = false; bool bLegacyFormat = false; } sensors; } settings;
static bool g_responseSent = false; static uint8_t g_restSizeClass = 0; static uint16_t g_restSizeCap = 0;
struct { uint8_t count = 0; char name[6][32]; char value[6][128]; } g_pendingHeaders;
static void webPushHeader(const __FlashStringHelper* n, const char* v) { const uint8_t i = g_pendingHeaders.count++; snprintf(g_pendingHeaders.name[i], 32, "%s", (const char*)n); snprintf(g_pendingHeaders.value[i], 128, "%s", v); }
static void webPushHeader(const __FlashStringHelper* n, const __FlashStringHelper* v) { webPushHeader(n, (const char*)v); }
static bool restForceStarved() { return false; }
static void sendCorsOriginHeader() {}
static int16_t restResponseStatus = 0;
static void requestDeferredReboot(const char*) {}
#define DebugTln(x) ((void)0)
#define DebugTf(...) ((void)0)
#define RESTDebugTf(...) ((void)0)
#define PROGMEM_STR
#include "fw_slices.inc"
void restStreamSizeReport(uint8_t, size_t, size_t) {}

// ---- the values ----------------------------------------------------------------------
#define CONOFF(x) (x?"On":"Off")
#define OT_STATE_READ_LOCK_MS 100
#define MAXDALLASDEVICES 16
enum { OT_Statusflags, OT_ASFflags, OT_Toutside, OT_Tr, OT_TrSet, OT_TrOverride, OT_TSet, OT_RelModLevel, OT_MaxRelModLevelSetting, OT_Tboiler, OT_Tret, OT_Tdhw,
       OT_TdhwSet, OT_MaxTSet, OT_CHPressure, OT_OEMDiagnosticCode, OT_COUNT };
static uint16_t g_seen[OT_COUNT];
static uint16_t getMsgLastUpdated(uint8_t id) { return g_seen[id]; }
struct { uint16_t ASFflags = 0x1FF; float Toutside, Tr, TrSet, TrOverride, TSet, RelModLevel, MaxRelModLevelSetting, Tboiler, Tret, Tdhw, TdhwSet, MaxTSet, CHPressure; uint16_t OEMDiagnosticCode; } OTcurrentSystemState;
static bool g_flag = true;
#define FLAG(n) static bool n() { return g_flag; }
FLAG(isFlameStatus) FLAG(isCentralHeatingActive) FLAG(isCentralHeatingEnabled) FLAG(isCentralHeating2Active) FLAG(isCentralHeating2enabled) FLAG(isDomesticHotWaterActive)
FLAG(isDomesticHotWaterEnabled) FLAG(isDiagnosticIndicator) FLAG(isFaultIndicator) FLAG(isCoolingEnabled) FLAG(isCoolingActive) FLAG(isOutsideTemperatureCompensationActive)
FLAG(isServiceRequest) FLAG(isLockoutReset) FLAG(isLowWaterPressure) FLAG(isGasFlameFault) FLAG(isAirTemperature) FLAG(isWaterOverTemperature)
static float OTGWs0powerkw = 1.234f; static uint16_t OTGWs0pulseCount = 65535; static uint32_t OTGWs0pulseCountTot = 4294967295u; static time_t OTGWs0lasttime = 1766500000;
static int DallasrealDeviceCount = 0;
struct { int id; DeviceAddress addr; float tempC; time_t lasttime; } DallasrealDevice[MAXDALLASDEVICES];
static int g_locks = 0, g_held = 0, g_lockMs = -1;
struct OTStateLock { explicit OTStateLock(uint32_t ms = 0) { g_locks++; g_held++; g_lockMs = (int)ms; } ~OTStateLock() { g_held--; } };
#define time(p) ((time_t)1766500100)   // a clock that stands still: answers are compared byte for byte
#define pgm_read_byte(p) (*(const uint8_t*)(p))
static size_t host_strlcat(char* d, const char* s, size_t n) { const size_t l = strlen(d); if (l + 1 < n) snprintf(d + l, n - l, "%s", s); return l + strlen(s); }
#define strlcat host_strlcat
#include "otmon_slices.inc"

static void values(float v, uint16_t age, bool allIds) {
  for (int i = 0; i < OT_COUNT; i++) g_seen[i] = (i == OT_Statusflags || allIds) ? age : 0;
  auto& s = OTcurrentSystemState;
  for (float* p : {&s.Toutside, &s.Tr, &s.TrSet, &s.TrOverride, &s.TSet, &s.RelModLevel, &s.MaxRelModLevelSetting, &s.Tboiler, &s.Tret, &s.Tdhw, &s.TdhwSet, &s.MaxTSet, &s.CHPressure}) *p = v;
  s.OEMDiagnosticCode = 65535;
  for (int i = 0; i < MAXDALLASDEVICES; i++) { const uint8_t a[8] = {0x28, 0xFF, (uint8_t)i, 0x00, 0x11, 0x22, 0x33, 0x44}; memcpy(DallasrealDevice[i].addr, a, 8); DallasrealDevice[i].tempC = v; DallasrealDevice[i].lasttime = 1766500000; }
}
static void scene(bool allIds, bool s0, int sensors) { values(-127.123456f, 65535, allIds); settings.s0.bEnabled = s0; settings.sensors.bEnabled = sensors >= 0; DallasrealDeviceCount = sensors < 0 ? 0 : sensors; }

struct Out { bool threw = false, libThrew = false, chunked = false, done = false, aborted = false, timedOut = false; int heldBetween = 0; uint32_t ms = 0; long live = 0; size_t peak = 0; unsigned cuts = 0; int pieces = 0; std::string body; };
static uint32_t g_stamp = 0;
// Runs one request as the async_tcp task does: the handler, _respond(), then acknowledgements and polls until the connection is gone.
// win: free TCP space at each round; change(round): the world moves between two pieces; lossRounds: rounds without an acknowledgement.
static Out run(size_t win, void (*change)(int) = nullptr) {
  Out o; g_live = 0; g_bytes = g_peak = 0; g_n = 0; g_locks = 0; g_held = 0; g_ms = 1000; state.heapdiag = HeapDiagSection();
  g_restStream = nullptr; g_responseSent = false; g_restSizeClass = 0; g_restSizeCap = 0; g_pendingHeaders.count = 0;
  AsyncWebServerRequest* rq = new AsyncWebServerRequest(); currentRequest = rq; rq->c.win = win + 5;   // 5: the head goes out first
  g_armed = true;
  try { sendOTmonitorV2(); } catch (const std::bad_alloc&) { o.threw = true; }
  try {                                 // from here on the library runs, after the handler has returned
    currentRequest = nullptr;
    if (rq->resp && rq->c.open) {
      rq->sent = true; rq->resp->_respond(rq);
      for (int round = 0; round < 4000 && rq->c.open; round++) {
        if (g_held) o.heldBetween++;
        g_armed = false; if (change) change(round); g_armed = true;
        const size_t got = rq->c.queued; rq->c.queued = 0; rq->c.win = win;
        if (got) { g_ms += 5; rq->c.ackAt = g_ms; if (rq->resp->_finished()) { rq->c.close(); o.done = true; break; } rq->resp->_ack(rq, got, 5); if (rq->resp->_finished() && !rq->c.queued) { rq->c.close(); o.done = true; } }
        else { g_ms += 500; if ((int32_t)(rq->c.txAt - rq->c.ackAt) >= 0 && g_ms - rq->c.txAt >= 5000) { rq->c.close(); o.timedOut = true; } else rq->resp->_ack(rq, 0, 0); }   // AsyncClient::_poll()
      }
    }
  } catch (const std::bad_alloc&) { o.libThrew = true; }   // _respond() adds headers and catches nothing: the same for every answer
  g_armed = false; currentRequest = nullptr;
  o.peak = g_peak; o.ms = g_ms - 1000; o.aborted = rq->c.aborted; o.body = rq->c.wire; o.cuts = state.heapdiag.iWebCutCount;
  o.chunked = !o.body.empty() && o.body[0] == 'C';
  delete rq; o.live = g_live; return o;
}
// The body as a browser reads it; whole = the closing piece of length 0 came (or, without pieces, the connection ended normally).
static std::string decode(Out& o, bool& whole) {
  if (o.body.size() < 5) { whole = false; return ""; }
  std::string w = o.body.substr(5), b; whole = false;
  if (!o.chunked) { whole = o.done; return w; }
  for (size_t p = 0; p + 6 <= w.size();) { const size_t n = strtoul(w.substr(p, 4).c_str(), nullptr, 16); if (n == 0) { whole = true; break; } b += w.substr(p + 6, n); p += 6 + n + 2; o.pieces++; }
  return b;
}
static void show(const char* name, Out o) {
  bool whole; const std::string b = decode(o, whole);
  printf("CASE %s whole=%d aborted=%d timedout=%d threw=%d held=%d locks=%d lockms=%d pieces=%d ms=%u peak=%zu live=%ld cuts=%u body=%s\n", name, (int)whole, (int)o.aborted, (int)o.timedOut, (int)o.threw,
         o.heldBetween, g_locks, g_lockMs, o.pieces, (unsigned)o.ms, o.peak, o.live, o.cuts, b.c_str());
}
static size_t longestEntry(const std::string& b) {   // the entries are the only objects with "epoch" at the end
  size_t best = 0, from = 0; int depth = 0;
  for (size_t i = 0; i < b.size(); i++) { if (b[i] == '{') depth++; if (b[i] == '}' && depth-- == 3) { best = std::max(best, i + 1 - from); from = i + 1; } }
  return best;                                        // the first one counts the head, the others their comma
}
static void moving(int round) {
  const float v[] = {9.5f, -127.123456f, 100.0f, 0.0f, 3.25f}; values(v[round % 5], (uint16_t)(round % 2 ? 9 : 65535), round % 3 != 0);
  g_flag = round % 2; DallasrealDeviceCount = (round * 7) % 17; settings.s0.bEnabled = round % 4 < 2; settings.sensors.bEnabled = round % 5 != 0; state.debug.bSensorSim = round % 7 == 0;
}
static int g_backAt = 0;
static void dipOver(int round) { if (round == g_backAt) g_mode = NONE; }

int main() {
  scene(true, true, 16);  show("full16", run(5760));
  scene(true, true, 0);   show("full0", run(5760));
  scene(true, false, 1);  show("one_sensor", run(5760));
  scene(false, false, -1); show("bare", run(5760));
  // Every piece size: the library starts a round only with 2872 B free. The first piece is then at most 2864 B, and the next one in the same
  // round gets what is left, down to MSS/2.
  scene(true, true, 16); Out ref = run(5760); bool whole; const std::string full = decode(ref, whole);
  printf("LONGEST %zu\n", longestEntry(full));
  long same = 0, other = 0; size_t firstBad = 0;
  for (size_t w = 2872; w <= 5760; w++) { Out o = run(w); bool ok; const std::string b = decode(o, ok); if (ok && b == full && !o.heldBetween && !o.live) same++; else { other++; if (!firstBad) firstBad = w; } }
  printf("SIZES same=%ld other=%ld first=%zu\n", same, other, firstBad);
#if HAS_ENTRIES
  { long good = 0, broke = 0, wrong = 0; const size_t longest = longestEntry(full);
    for (size_t cap = 1; cap <= 720; cap++) {         // the filler alone: sizes the library never asks for
      AsyncWebServerRequest rq; uint16_t next = 0; std::string b; std::vector<uint8_t> buf(cap); int end = 0;
      for (int i = 0; i < 5000 && !end; i++) { const size_t n = restFillEntries<otmonEntry, OtmonPieceLock>(&rq, next, buf.data(), cap); if (n == RESPONSE_TRY_AGAIN) end = 2; else if (n == 0) end = 1; else b.append((char*)buf.data(), n); }
      if (cap >= longest ? (end == 1 && b == full && !rq.c.aborted) : (end == 2 && rq.c.aborted)) { if (end == 1) good++; else broke++; } else wrong++; }
    printf("FILLER good=%ld broke=%ld wrong=%ld\n", good, broke, wrong); }
#endif
  // Only an answer that goes out in several pieces can change halfway. Two things decide that: the window (under 3,500 bytes, with more
  // room everything fits in one piece) and the values (about one case in four gives an answer longer than one piece of 2864 bytes).
  for (int i = 0; i < MOVING; i++) { char n[24]; snprintf(n, sizeof(n), "moving%d", i); moving(i); static int shift; shift = i; show(n, run(2872 + (i * 73) % 600, [](int r) { moving(r + shift); })); }
  g_flag = true; state.debug.bSensorSim = false; scene(true, true, 16);
  // no memory from allocation k on, for good, and for a while
  long complete = 0, brokenOff = 0, bad = 0, uncounted = 0, library = 0, recovered = 0, gaveUp = 0, dipBad = 0; uint32_t longestWait = 0;
  for (size_t k = 1; k < 400; k++) { g_mode = FROM; g_k = k; g_hit = false; Out o = run(3000); g_mode = NONE; if (!g_hit) break; bool ok; const std::string b = decode(o, ok);
    if (o.libThrew) { library++; continue; }
    if (ok && b == full) complete++; else if (!ok && !o.threw && !o.live && (o.aborted || o.timedOut)) { brokenOff++; if (o.aborted && o.body.empty() && !o.cuts) uncounted++; } else bad++;
    longestWait = std::max(longestWait, o.ms);
    if (o.timedOut) for (g_backAt = 0; g_backAt < 8; g_backAt++) {   // the same dip, but the memory comes back in this round
      g_mode = FROM; g_k = k; g_hit = false; Out d = run(3000, dipOver); g_mode = NONE; bool dok; const std::string db = decode(d, dok);
      if (dok && db == full) recovered++; else if (!dok && !d.threw && !d.libThrew && !d.live && (d.aborted || d.timedOut)) gaveUp++; else dipBad++; } }
  printf("FROM complete=%ld broken=%ld bad=%ld uncounted=%ld wait=%u library=%ld\n", complete, brokenOff, bad, uncounted, (unsigned)longestWait, library);
  printf("DIP recovered=%ld gaveup=%ld bad=%ld\n", recovered, gaveUp, dipBad);
  return 0;
}
"""


def firmware_parts():
    """The send helpers, then sendOTmonitorV2() with what it uses. Old sources have no entry helpers."""
    chunked, rest = read(SRC / "jsonChunked.h"), read(SRC / "restAPI.ino")
    new = "restSendEntries" in rest
    out = ""
    if new:
        out += region(chunked, "//=====[ TASK-", "#endif // JSONCHUNKED_H", "the entry sender")
        b = rest.index("// One value of the otmonitor answer")
        out += rest[b:rest.index("\n}\n", rest.index("\nvoid sendOTmonitorV2()\n{", b)) + 3]
    else:
        out += function(rest, "void sendOTmonitorV2()\n{")
    return new, function(read(SRC / "sensors_ext.ino"), "char* getDallasAddress(") + out


def library_parts(lib):
    text, impl = read(lib / "WebResponses.cpp"), read(lib / "WebResponseImpl.h")

    def cls(name):
        b = impl.index("class " + name + " ")
        return impl[b:impl.index("\n};", b) + 4]
    decl = "\n".join(cls(c) for c in ("AsyncAbstractResponse : public", "AsyncChunkedResponse : public", "AsyncResponseStream : public"))
    decl = "\n".join(line for line in decl.split("\n") if "const String &contentType" not in line and "contentType.c_str()" not in line)
    b = text.index("AsyncAbstractResponse::AsyncAbstractResponse(")
    # the template search is cut off: no answer here has a template, and its text needs the rest of String
    body = text[b:text.index("  const size_t originalLen = len;", b)] + "  return len;\n}\n"
    names = ("AsyncBasicResponse::AsyncBasicResponse(int code, const char *contentType, const char *content) {",
             "AsyncChunkedResponse::AsyncChunkedResponse(", "size_t AsyncChunkedResponse::_fillBuffer(",
             "AsyncResponseStream::AsyncResponseStream(const char *contentType, size_t bufferSize) {",
             "size_t AsyncResponseStream::_fillBuffer(",
             "size_t AsyncResponseStream::write(const uint8_t *data, size_t len) {", "size_t AsyncResponseStream::write(uint8_t data) {")
    return decl, body + "\n".join(function(text, n) for n in names)


class OtmonitorStream(unittest.TestCase):
    out = None

    @classmethod
    def setUpClass(cls):
        lib, core = cut.find_lib(), cut.find_cbuf()
        if lib is None or core is None:
            raise unittest.SkipTest("needs the ESPAsyncWebServer source and the ESP32 core (one firmware build)")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        fake = REPO / "test" / "host" / "fake_rtos"
        (d / "freertos").mkdir()
        for h in ("FreeRTOS.h", "ringbuf.h", "semphr.h"):
            (d / "freertos" / h).write_text(read(fake / "freertos" / h), encoding="utf-8")
        (d / "sdkconfig.h").write_text(read(fake / "sdkconfig.h"), encoding="utf-8")
        (d / "esp32-hal-log.h").write_text(cut.FAKE_LOG_H, encoding="utf-8")
        (d / "platform.h").write_text("#pragma once\n", encoding="utf-8")
        (d / "Arduino.h").write_text(cut.ARDUINO_H, encoding="utf-8")
        for f in ("cbuf.cpp", "cbuf.h"):
            (d / f).write_text(read(core / f), encoding="utf-8")
        for f in ("jsonEmit.h", "restGateDiag.h"):
            (d / f).write_text(read(SRC / f), encoding="utf-8")
        decl, slices = library_parts(lib)
        new, own = firmware_parts()
        # the counted heap of the 3710 test, with the bytes in use added
        heap = cut.HARNESS[:cut.HARNESS.index("// ---- the library's response classes")]
        for a, b in (("static long g_live = 0;", "static long g_live = 0; static size_t g_bytes = 0, g_peak = 0; static uint32_t g_ms = 0;"),
                     ("if (h->mine) g_live++; return h + 1;", "h->pad = n; if (h->mine) { g_live++; g_bytes += n; if (g_bytes > g_peak) g_peak = g_bytes; } return h + 1;"),
                     ("if (h->mine) g_live--; std::free(h);", "if (h->mine) { g_live--; g_bytes -= h->pad; } std::free(h);")):
            if a not in heap:
                raise AssertionError(f"the 3710 harness changed: {a}")
            heap = heap.replace(a, b)
        for name, text in (("heap_diag.inc", cut.heap_diag_struct()), ("lib_impl.inc", decl), ("lib_slices.inc", slices),
                           ("fw_slices.inc", cut.firmware_slices()), ("otmon_slices.inc", own)):
            (d / name).write_text(text, encoding="utf-8")
        (d / "t.cpp").write_text(f"#define HAS_ENTRIES {int(new)}\n#define MOVING {MOVING}\n" + heap + LIB_CLASSES + HARNESS, encoding="utf-8")
        exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", gcc_flags=("-O1", "-w", "-I", str(d)), cl_flags=("/w", "/I.", "/utf-8"), tail=20000)
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the harness does not compile")
        r = subprocess.run([str(exe)], capture_output=True, timeout=300)
        cls.out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        cls.new = new
        print("\n".join(line[:230] for line in cls.out.split("\n") if not line.startswith("CASE moving")), file=sys.stderr)
        if r.returncode != 0:
            raise AssertionError(f"harness ended with {r.returncode}: {r.stderr.decode('utf-8', 'replace')[-500:]}")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def case(self, name):
        m = re.search(rf"^CASE {name} (.*?) body=(.*)$", self.out, re.M)
        self.assertIsNotNone(m, f"no line for {name}")
        return {k: int(v) for k, v in (x.split("=") for x in m.group(1).split())}, m.group(2)

    def numbers(self, tag):
        m = re.search(rf"^{tag} (.*)$", self.out, re.M)
        self.assertIsNotNone(m, f"no line {tag}")
        return {k: int(v) for k, v in (x.split("=") for x in m.group(1).split())}

    def test_memory_peak(self):
        # 2872 B send buffer + 600 B for the answer object, its headers and the request; a buffer of 2048 B or more does not fit in that
        for name in ("full16", "full0", "bare"):
            c, _ = self.case(name)
            self.assertLess(c["peak"], 2872 + 600, name)
            self.assertEqual(c["live"], 0, name)

    def test_same_answer(self):
        for name, args in (("full16", (True, True, 16)), ("full0", (True, True, 0)), ("one_sensor", (True, False, 1)), ("bare", (False, False, None))):
            c, body = self.case(name)
            self.assertEqual(c["whole"], 1, name)
            root = json.loads(body, object_pairs_hook=lambda p: p)
            self.assertEqual([k for k, _ in root], ["otmonitor"])
            got = []
            for key, fields in root[0][1]:
                names, f = [k for k, _ in fields], dict(fields)
                dallas = "type" in f
                self.assertEqual(names, ["value", "unit", "type", "epoch"] if dallas else ["value", "unit", "epoch"], key)
                self.assertIsInstance(f["epoch"], int)
                got.append((key, f["unit"], f["type"] if dallas else kind(f["value"])))
            self.assertEqual(got, expected(*args), name)

    def test_every_piece_size(self):
        n = self.numbers("SIZES")
        self.assertEqual((n["same"], n["other"]), (5760 - 2872 + 1, 0), n)

    def test_filler_never_ends_early_or_loops(self):
        self.assertTrue(self.new, "the answer is not sent entry by entry")
        n, longest = self.numbers("FILLER"), int(re.search(r"^LONGEST (\d+)$", self.out, re.M).group(1))
        self.assertEqual((n["broke"], n["good"], n["wrong"]), (longest - 1, 720 - longest + 1, 0), n)

    def test_longest_entry_is_within_the_limit(self):
        limit = re.search(r"REST_ENTRY_MAX = (\d+);", read(SRC / "jsonChunked.h"))
        self.assertIsNotNone(limit, "no limit in the source")
        self.assertLessEqual(int(re.search(r"^LONGEST (\d+)$", self.out, re.M).group(1)), int(limit.group(1)))

    def test_values_that_change_halfway(self):
        several = 0
        for i in range(MOVING):
            c, body = self.case(f"moving{i}")
            self.assertEqual((c["whole"], c["aborted"], c["live"]), (1, 0, 0), f"moving{i}")
            keys = [k for k, _ in json.loads(body, object_pairs_hook=lambda p: p)[0][1]]
            self.assertEqual(len(keys), len(set(keys)), f"moving{i}: a key twice")
            several += c["pieces"] > 1
        self.assertGreater(several, 10, "too few answers in more than one piece to say anything")

    def test_lock_per_piece(self):
        for i in range(MOVING):
            c, _ = self.case(f"moving{i}")
            self.assertEqual((c["held"], c["lockms"]), (0, 100))
            self.assertGreaterEqual(c["locks"], c["pieces"])

    def test_no_memory(self):
        n = self.numbers("FROM")
        self.assertGreater(n["broken"], 0, n)
        self.assertEqual((n["bad"], n["uncounted"]), (0, 0), n)
        self.assertLess(n["wait"], 12000, "the browser waits longer than the acknowledge timeout explains")
        d = self.numbers("DIP")
        self.assertEqual(d["bad"], 0, d)
        self.assertGreater(d["recovered"], 0, d)


if __name__ == "__main__":
    unittest.main(verbosity=2)
