#!/usr/bin/env python3
"""TASK-3710 AC4: no web answer leaves as a 200 with cut content when memory is short.

Two ways it happened (ESPAsyncWebServer 3.11.2):
  * a buffered JSON answer: AsyncResponseStream::write() stores what fits and returns the rest as a smaller number, which JsonEmit does
    not read. Content-Length counts the stored bytes only, so the browser gets a complete 200 with broken JSON. A failed growth followed
    by a smaller write that does fit even leaves a hole in the middle;
  * a small answer: AsyncBasicResponse keeps a String copy of the body. A String without memory is empty, so the browser gets a 200
    without content. The web UI read that as "no sensor labels" and its next save dropped the others.

The test compiles REAL code: the send and buffered-answer regions of webServerCompat.h, sendApiError(), sendApiBusy() and
restAnswerCut() of restAPI.ino, doRedirect() of FSexplorer.ino, jsonEmit.h, the library's AsyncResponseStream constructor and write()
and AsyncBasicResponse constructor, and the core's cbuf.cpp. Fake are the heap, the request, String and the ring buffer.

Every allocation goes through one counter, and the same answer is repeated with
  * one:   only allocation number k fails (a short dip), for every k until the answer makes no k-th allocation;
  * from:  allocation k and all later ones fail (the heap stays empty);
  * limit: every allocation above L bytes fails (a fragmented heap), L from 256 to 12000.
Allowed for a read: the complete answer, a 503 with Retry-After, or a closed connection. Allowed for an action: the complete answer, a
500 without Retry-After, or a closed connection, because a repeat would run it twice. Never: a 200 with other content, an exception that
leaves the handler (it ends the firmware), or memory that is not given back.

AC5: every answer that is not complete is counted once or more and logged with method, route, stored bytes, free heap and largest
blocks; a complete one never is. The debug flag "restcut" cuts one answer on a healthy heap, so the bench can force it.

What it cannot reach: the header text the library builds after the handler returned, lwIP, and the real heap (bench).

OTGW_SRC_DIR=<dir> tests other firmware sources (the red run), OTGW_ESPASYNCWS_DIR=<dir> names the library source directory.
Without a library copy, the core or a compiler the cases are skipped, and a skip is no evidence.

Run: python tests/test_rest_cut_answer_3710.py
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
LIB_REL = Path(".pio") / "libdeps" / "esp32-combo" / "ESPAsyncWebServer" / "src"


def find_lib():
    env = os.environ.get("OTGW_ESPASYNCWS_DIR")
    if env:
        return Path(env)
    for tree in (REPO, REPO.parent / "OTGW-firmware"):
        if (tree / LIB_REL / "WebResponses.cpp").exists():
            return tree / LIB_REL
    return None


def find_cbuf():
    core = Path(os.environ.get("PLATFORMIO_CORE_DIR") or Path.home() / ".platformio")
    d = core / "packages" / "framework-arduinoespressif32" / "cores" / "esp32"
    return d if (d / "cbuf.cpp").exists() else None


def read(path):
    return Path(path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def region(text, begin, end, what):
    b = text.find(begin)
    e = text.find(end, b + 1)
    if b < 0 or e < 0:
        raise AssertionError(f"{what}: anchors not found ({begin!r} .. {end!r})")
    return text[text.rfind("\n", 0, b) + 1:text.rfind("\n", 0, e) + 1]


def function(text, signature, optional=False):
    """The function that starts with signature, up to its closing brace in column 0."""
    b = text.find("\n" + signature)
    if b < 0:
        if optional:
            return ""
        raise AssertionError(f"not found: {signature}")
    e = text.index("\n}", b)
    return text[b + 1:e + 2] + "\n"


ARDUINO_H = r"""
#pragma once
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <list>
#include <memory>
#include <new>
#include <string>
#include <utility>
class __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define FPSTR(p) (reinterpret_cast<const __FlashStringHelper*>(p))
#define PSTR(s) (s)
#define PROGMEM
typedef const char* PGM_P;
#define strlen_P strlen

extern "C" void *track_malloc(size_t n);
extern "C" void track_free(void *p);

static inline int snprintf_P(char* out, size_t n, const char* fmt, ...) {   // %S is a flash string on the ESP32, a wide one here
  static char f[2048];   // no std::string: it would take from the counted heap, and its exception would look like one of the firmware
  if (strlen(fmt) >= sizeof(f)) abort();
  strcpy(f, fmt);
  for (size_t i = 0; f[i] && f[i + 1]; i++) if (f[i] == '%' && f[i + 1] == 'S') f[i + 1] = 's';
  va_list ap; va_start(ap, fmt); const int r = vsnprintf(out, n, f, ap); va_end(ap); return r;
}

// The Arduino String as far as it matters here: short texts are kept inside, a longer one takes a block, and without that block the
// String is empty (WString.cpp copy(): invalidate()).
class String {
public:
  String(const char* s = "") { set(s, s ? strlen(s) : 0); }
  String(const __FlashStringHelper* s) : String(reinterpret_cast<const char*>(s)) {}
  String(int v) { char b[16]; snprintf(b, sizeof(b), "%d", v); set(b, strlen(b)); }
  String(const String& o) { set(o.c_str(), o._len); }
  String& operator=(const String& o) { if (this != &o) { drop(); set(o.c_str(), o._len); } return *this; }
  String& operator=(const char* s) { drop(); set(s, s ? strlen(s) : 0); return *this; }
  ~String() { drop(); }
  const char* c_str() const { return _heap ? _heap : _sso; }
  size_t length() const { return _len; }
  void replace(const char* a, const char* b) {
    std::string t(c_str()); const size_t la = strlen(a), lb = strlen(b);
    for (size_t p = 0; (p = t.find(a, p)) != std::string::npos; p += lb) t.replace(p, la, b);
    drop(); set(t.c_str(), t.size());
  }
  friend String operator+(const String& a, const String& b) { std::string t(a.c_str()); t += b.c_str(); return String(t.c_str()); }
  friend String operator+(const String& a, const __FlashStringHelper* b) { return a + String(b); }
private:
  char* _heap = nullptr; char _sso[16] = {0}; size_t _len = 0;
  void drop() { if (_heap) track_free(_heap); _heap = nullptr; _sso[0] = 0; _len = 0; }
  void set(const char* s, size_t n) {
    if (!s) return;
    if (n < 15) { memcpy(_sso, s, n); _sso[n] = 0; _len = n; return; }
    _heap = (char*)track_malloc((n + 16) & ~(size_t)0xf);
    if (!_heap) return;
    memcpy(_heap, s, n); _heap[n] = 0; _len = n;
  }
};
class Print {
public:
  virtual ~Print() {}
  virtual size_t write(uint8_t b) = 0;
  virtual size_t write(const uint8_t* buf, size_t size) { size_t n = 0; while (size--) { if (write(*buf++)) n++; else break; } return n; }
  size_t write(const char* s) { return s ? write((const uint8_t*)s, strlen(s)) : 0; }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(const char* s) { return write(s); }
  size_t print(const __FlashStringHelper* s) { return write(reinterpret_cast<const char*>(s)); }
  size_t print(const String& s) { return write((const uint8_t*)s.c_str(), s.length()); }
};
template <class A, class B> static inline int max(A a, B b) { return a > b ? a : b; }
template <class A, class B> static inline int min(A a, B b) { return a < b ? a : b; }
"""

HARNESS = r"""
#include "Arduino.h"
#include "cbuf.cpp"        // the real core file, its malloc/free go to the tracker below
#undef malloc
#undef free
#include "jsonEmit.h"      // the real firmware file
#include <vector>

// ---- the heap: one counter for every allocation ---------------------------------
enum Mode { NONE, ONE, FROM, LIMIT };
static Mode g_mode = NONE; static size_t g_k = 0, g_n = 0, g_denied = 0; static bool g_armed = false, g_hit = false; static long g_live = 0;
static uint32_t g_healthyBlock = 20000;
static bool allocFails(size_t size) {
  if (!g_armed) return false;
  g_n++;
  const bool bad = (g_mode == ONE && g_n == g_k) || (g_mode == FROM && g_n >= g_k) || (g_mode == LIMIT && size > g_k);
  if (bad) { g_hit = true; g_denied++; }
  return bad;
}
static uint32_t platformMaxFreeBlock() { return g_mode == LIMIT ? (uint32_t)g_k : (g_mode == FROM && g_hit) ? 300u : g_healthyBlock; }
static uint32_t platformMaxFreeDramBlock() { return platformMaxFreeBlock() - 100u; }   // another number, so a mix-up shows
static uint32_t platformFreeHeap() { return platformMaxFreeBlock() + 5000u; }
static uint32_t platformFreeDram() { return platformMaxFreeBlock() + 4000u; }
struct Hdr { uint64_t mine; uint64_t pad; };
static void* rawAlloc(size_t n) { Hdr* h = (Hdr*)std::malloc(sizeof(Hdr) + n); h->mine = g_armed ? 1 : 0; if (h->mine) g_live++; return h + 1; }
static void rawFree(void* p) { if (!p) return; Hdr* h = (Hdr*)p - 1; if (h->mine) g_live--; std::free(h); }
extern "C" void *track_malloc(size_t n) { return allocFails(n) ? nullptr : rawAlloc(n); }
extern "C" void track_free(void *p) { rawFree(p); }
void* operator new(size_t n) { if (allocFails(n)) throw std::bad_alloc(); return rawAlloc(n); }
void* operator new(size_t n, const std::nothrow_t&) noexcept { return allocFails(n) ? nullptr : rawAlloc(n); }
void operator delete(void* p) noexcept { rawFree(p); }
void operator delete(void* p, size_t) noexcept { rawFree(p); }
void operator delete(void* p, const std::nothrow_t&) noexcept { rawFree(p); }
struct Quiet { bool was; Quiet() : was(g_armed) { g_armed = false; } ~Quiet() { g_armed = was; } };   // the test's own allocations

// ---- the ESP-IDF byte ring buffer --------------------------------------------------
struct Ring { size_t cap; uint8_t* mem; size_t len; std::vector<uint8_t> item; };
extern "C" RingbufHandle_t xRingbufferCreate(size_t n, RingbufferType_t) {
  if (allocFails(n)) return nullptr;
  Ring* r; { Quiet q; r = new Ring{n, nullptr, 0, {}}; }
  r->mem = (uint8_t*)rawAlloc(n ? n : 1); return r;
}
extern "C" void vRingbufferDelete(RingbufHandle_t h) { Ring* r = (Ring*)h; rawFree(r->mem); Quiet q; delete r; }
extern "C" size_t xRingbufferGetMaxItemSize(RingbufHandle_t h) { return ((Ring*)h)->cap; }
extern "C" size_t xRingbufferGetCurFreeSize(RingbufHandle_t h) { Ring* r = (Ring*)h; return r->cap - r->len; }
extern "C" void* xRingbufferReceiveUpTo(RingbufHandle_t h, size_t* got, TickType_t, size_t want) {
  Ring* r = (Ring*)h; const size_t n = r->len < want ? r->len : want; *got = n; if (!n) return nullptr;
  Quiet q; r->item.assign(r->mem, r->mem + n); memmove(r->mem, r->mem + n, r->len - n); r->len -= n; return r->item.data();
}
extern "C" void vRingbufferReturnItem(RingbufHandle_t, void*) {}
extern "C" BaseType_t xRingbufferSend(RingbufHandle_t h, const void* p, size_t n, TickType_t) {
  Ring* r = (Ring*)h; if (n > r->cap - r->len) return pdFALSE; memcpy(r->mem + r->len, p, n); r->len += n; return pdTRUE;
}
extern "C" void vRingbufferGetInfo(RingbufHandle_t h, UBaseType_t*, UBaseType_t*, UBaseType_t*, UBaseType_t*, UBaseType_t* w) { if (w) *w = (UBaseType_t)((Ring*)h)->len; }

// ---- the library's response classes (declarations as in 3.11.2, the bodies under test are the library's own) ----
#define async_ws_log_e(...) ((void)0)
#define RESPONSE_STREAM_BUFFER_SIZE 1460
static const char* const T_text_plain = "text/plain"; static const char* const T_Connection = "Connection"; static const char* const T_close = "close";
struct Header { String name, value; };
class AsyncWebServerResponse {
protected:
  int _code = 0; std::list<Header> _headers; String _contentType; size_t _contentLength = 0;
public:
  virtual ~AsyncWebServerResponse() {}
  virtual bool _started() const { return false; }
  void setCode(int c) { _code = c; }
  int code() const { return _code; }
  bool addHeader(const char* n, const char* v, bool = true) { _headers.push_back(Header{String(n), String(v)}); return true; }
  const std::list<Header>& headers() const { return _headers; }
  size_t contentLengthForTest() const { return _contentLength; }
  virtual std::string bodyForTest() = 0;
};
class AsyncBasicResponse : public AsyncWebServerResponse {
private:
  String _content;
public:
  explicit AsyncBasicResponse(int code, const char* contentType = "", const char* content = "");
  std::string bodyForTest() override { return std::string(_content.c_str(), _content.length()); }
};
class AsyncResponseStream : public AsyncWebServerResponse, public Print {
private:
  std::unique_ptr<cbuf> _content;
public:
  AsyncResponseStream(const char* contentType, size_t bufferSize);
  size_t write(const uint8_t* data, size_t len);
  size_t write(uint8_t data);
  size_t available() const { return _content->available(); }
  using Print::write;
  std::string bodyForTest() override { std::string s(_content->available(), '\0'); if (!s.empty()) _content->read(&s[0], s.size()); return s; }
};
#include "lib_slices.inc"

// ---- the request: what the browser would get ----------------------------------------
enum HTTPMethod { HTTP_GET, HTTP_HEAD, HTTP_POST, HTTP_PUT, HTTP_PATCH, HTTP_DELETE };
struct Client { void* pcb() { return nullptr; } void abort() {} };
class AsyncWebServerRequest {
public:
  AsyncWebServerResponse* resp = nullptr; bool closed = false; Client c;
  ~AsyncWebServerRequest() { delete resp; }
  AsyncWebServerResponse* beginResponse(int code, const String& ct = String(), const char* body = "") { return new AsyncBasicResponse(code, ct.c_str(), body); }
  AsyncWebServerResponse* beginResponse(int code, const String& ct, const String& body) { return new AsyncBasicResponse(code, ct.c_str(), body.c_str()); }
  AsyncResponseStream* beginResponseStream(const char* ct, size_t n) { return new AsyncResponseStream(ct, n); }
  void send(AsyncWebServerResponse* r) { if (closed) return; delete resp; resp = r; }   // as the library: after abort() the answer is dropped
  void abort() { closed = true; }
  Client* client() { return &c; }
};
static AsyncWebServerRequest* currentRequest = nullptr;
static HTTPMethod g_method = HTTP_GET;
static HTTPMethod methodCompat() { return g_method; }
static const char* g_uri = "/api/v2/test";
static const char* uriCompat() { return g_uri; }
static const char* httpMethodToStr(HTTPMethod m) { return m == HTTP_GET ? "GET" : m == HTTP_POST ? "POST" : "OTHER"; }
#define strstr_P strstr
#define _VERSION_PRERELEASE beta.1
#include "restGateDiag.h"
static RestGateKnobs g_restKnobs;
#include "heap_diag.inc"
struct { HeapDiagSection heapdiag; } state;
#if CUT_COUNTER
#define CUTS(field) state.heapdiag.field
#define CUT_KNOB g_restKnobs.cut
#else   // sources without the counter: nothing is counted, so its cases are red there and the others still run
#define CUTS(field) 0u
#define CUT_KNOB 0u
#endif
static std::string g_log; static int g_logLines = 0;
template <class... A> static void logLine(const char* fmt, A... a) { Quiet q; char b[400]; snprintf(b, sizeof(b), fmt, a...); g_log += b; g_logLines++; }

// ---- firmware globals and stubs -----------------------------------------------------
static bool g_responseSent = false; static uint8_t g_restSizeClass = 0; static uint16_t g_restSizeCap = 0;
struct { uint8_t count = 0; char name[6][32]; char value[6][128]; } g_pendingHeaders;
static bool g_armOnHeader = false;
static void webPushHeader(const __FlashStringHelper* n, const char* v) {
  Quiet q; const uint8_t i = g_pendingHeaders.count++;
  snprintf(g_pendingHeaders.name[i], 32, "%s", (const char*)n); snprintf(g_pendingHeaders.value[i], 128, "%s", v);
  if (g_armOnHeader) q.was = true;
}
static void webPushHeader(const __FlashStringHelper* n, const __FlashStringHelper* v) { webPushHeader(n, (const char*)v); }
static bool g_forceStarved = false;
static bool restForceStarved() { return g_forceStarved; }
static void sendCorsOriginHeader() { webPushHeader(F("Access-Control-Allow-Origin"), "http://x"); }
static int16_t restResponseStatus = 0;
static int g_reboots = 0;
static void requestDeferredReboot(const char*) { g_reboots++; }
#define DebugTln(x) ((void)0)
#define DebugTf(...) logLine(__VA_ARGS__)
#define RESTDebugTf(...) ((void)0)
#include "fw_slices.inc"
void restStreamSizeReport(uint8_t, size_t, size_t) {}

// ---- the handlers -------------------------------------------------------------------
static int g_fields = 0;
static void emitBody(AsyncResponseStream* strm) {
  if (!strm) return;
  JsonEmit je(*strm);
  je.beginObject();
  for (int i = 0; i < g_fields; i++) { char k[24]; snprintf(k, sizeof(k), "field_number_%d", i); je.field(k, (uint32_t)(100000 + i)); }
  je.endObject();
}
static void hBuffered() { emitBody(restBeginStream("application/json")); restFinalize(); }
static void hSized()    { emitBody(restBeginStreamSized("application/json", REST_SIZE_OTMONITOR)); restFinalize(); }
static void h404()      { AsyncResponseStream* s = restBeginStream("text/html"); if (!s) return; s->setCode(404); emitBody(s); restFinalize(); }
static void hRedirect() { doRedirect("Reboot OTGW firmware ..", 120, "./", "User reboot"); }
static char g_long[901];
static void hRedirectLong() { doRedirect(g_long, 120, "./", "User reboot"); }   // no caller has a text this long today: it makes the page grow past 1460 B
static char g_small[600];
static void hSmall()    { sendCorsOriginHeader(); webSend(200, F("application/json"), g_small); }
static void hSmallF()   { webSend(200, F("application/json"), (const __FlashStringHelper*)g_small); }
static void hSmallP()   { webSendP(200, PSTR("text/plain"), g_small); }
static void hStatus()   { sendCorsOriginHeader(); webSendStatus(204); }
static void hBusy()     { sendApiBusy(F("low heap")); }

struct Out { bool threw = false, closed = false, sent = false, retry = false; int code = 0; std::string body; size_t cl = 0, headers = 0; long live = 0; int reboots = 0; unsigned cuts = 0; int lines = 0; std::string log; };
static Out run(void (*h)(), Mode m, size_t k, HTTPMethod method, bool armLate = false) {
  Out o; g_mode = m; g_k = k; g_n = 0; g_denied = 0; g_hit = false; g_live = 0; g_method = method; g_reboots = 0;
  state.heapdiag = HeapDiagSection(); g_log.clear(); g_logLines = 0;
  g_restStream = nullptr; g_responseSent = false; g_restSizeClass = 0; g_restSizeCap = 0; g_pendingHeaders.count = 0;
  AsyncWebServerRequest* rq = new AsyncWebServerRequest(); currentRequest = rq;
  g_armOnHeader = armLate; g_armed = !armLate;
  try { h(); } catch (const std::bad_alloc&) { o.threw = true; }
  g_armed = false; g_armOnHeader = false;
  o.closed = rq->closed; o.reboots = g_reboots; o.cuts = CUTS(iWebCutCount); o.lines = g_logLines; o.log = g_log;
  if (rq->resp) {
    o.sent = true; o.code = rq->resp->code(); o.cl = rq->resp->contentLengthForTest(); o.body = rq->resp->bodyForTest(); o.headers = rq->resp->headers().size();
    for (const Header& hd : rq->resp->headers()) if (!strcmp(hd.name.c_str(), "Retry-After")) o.retry = true;
  }
  delete rq; currentRequest = nullptr; o.live = g_live;
  return o;
}

// One line per case: how often each outcome came, and the first wrong one.
struct Tally { long runs = 0, hit = 0, full = 0, e503 = 0, e500 = 0, status = 0, closed = 0, cut200 = 0, empty200 = 0, crash = 0, nothing = 0, leak = 0, other = 0, noboot = 0, denied = 0, uncounted = 0, wrongcount = 0; char first[160] = ""; };
static void judge(Tally& t, const Out& ref, const Out& o, const char* mode, size_t k, bool redirect) {
  t.runs++; if (g_hit) t.hit++;
  if ((long)g_denied > t.denied) t.denied = (long)g_denied;   // the most failed requests in one answer: each is a log line on the unit
  const char* bad = nullptr;
  if (o.threw) { t.crash++; bad = "exception leaves the handler"; }
  else if (o.closed) t.closed++;
  else if (!o.sent) { t.nothing++; bad = "no answer and not closed"; }
  else if (o.code == ref.code && o.body == ref.body && o.cl == ref.cl) t.full++;
  else if (o.code == 200 && o.body.empty()) { t.empty200++; bad = "200 without content"; }
  else if (o.code == 200) { t.cut200++; bad = "200 with cut content"; }
  else if (o.code == 503 && o.retry) t.e503++;
  else if (o.code == 500 && !o.retry) t.e500++;
  else if (o.code == ref.code && o.body.empty() && o.cl == 0) t.status++;
  else { t.other++; bad = "other answer"; }
  if (!o.threw && o.live != 0) { t.leak++; if (!bad) bad = "memory not given back"; }
  if (redirect && !o.threw && o.reboots != 1) { t.noboot++; if (!bad) bad = "no reboot"; }
  const bool complete = !o.closed && o.sent && o.code == ref.code && o.body == ref.body;
  if (!complete && (o.cuts == 0 || (int)o.cuts != o.lines || o.log.find(" /api/v2/test ") == std::string::npos)) { t.uncounted++; if (!bad) bad = "not counted or not logged"; }
  if (complete && (o.cuts != 0 || o.lines != 0)) { t.wrongcount++; if (!bad) bad = "a complete answer is counted"; }
  if (bad && !t.first[0]) snprintf(t.first, sizeof(t.first), "%s k=%zu: %s, code %d, %zu of %zu B", mode, k, bad, o.code, o.body.size(), ref.body.size());
}
static void report(const char* name, const Out& ref, const Tally& t) {
  printf("CASE %s refcode=%d refbytes=%zu refheaders=%zu runs=%ld hit=%ld full=%ld e503=%ld e500=%ld status=%ld closed=%ld cut200=%ld empty200=%ld crash=%ld nothing=%ld leak=%ld other=%ld noboot=%ld denied=%ld uncounted=%ld wrongcount=%ld first=[%s]\n",
         name, ref.code, ref.body.size(), ref.headers, t.runs, t.hit, t.full, t.e503, t.e500, t.status, t.closed, t.cut200, t.empty200, t.crash, t.nothing, t.leak, t.other, t.noboot, t.denied, t.uncounted, t.wrongcount, t.first);
}
static void sweep(const char* name, void (*h)(), HTTPMethod method, bool redirect = false) {
  const Out ref = run(h, NONE, 0, method, redirect);
  Tally t;
  for (int m = 0; m < 2; m++) for (size_t k = 1; k < 5000; k++) {
    const Out o = run(h, m ? FROM : ONE, k, method, redirect);
    if (!g_hit) break;                                   // the answer made fewer than k allocations
    judge(t, ref, o, m ? "from" : "one", k, redirect);
  }
  for (size_t l = 256; l <= 12000; l += 64) judge(t, ref, run(h, LIMIT, l, method, redirect), "limit", l, redirect);
  report(name, ref, t);
}

int main() {
  memset(g_small, 'x', 420); g_small[0] = '{'; g_small[419] = '}'; g_small[420] = 0;
  g_fields = 60;  sweep("get_1460_to_2k", hBuffered, HTTP_GET);     // grows past the 1460 B start
  g_fields = 170; sweep("get_4k", hBuffered, HTTP_GET);
  g_fields = 20;  sweep("get_fits_first_buffer", hBuffered, HTTP_GET);
  g_fields = 90;  sweep("get_presized", hSized, HTTP_GET);
  g_fields = 60;  sweep("head_2k", hBuffered, HTTP_HEAD);
  g_fields = 60;  sweep("post_action", hBuffered, HTTP_POST);
  g_fields = 60;  sweep("html_404", h404, HTTP_GET);
  sweep("reboot_page", hRedirect, HTTP_GET, true);
  memset(g_long, 'y', 900); sweep("reboot_page_long", hRedirectLong, HTTP_GET, true);
  sweep("small_get", hSmall, HTTP_GET);
  sweep("small_post", hSmall, HTTP_POST);
  sweep("small_flash_text", hSmallF, HTTP_GET);
  sweep("small_progmem", hSmallP, HTTP_GET);
  sweep("status_only", hStatus, HTTP_GET);
  sweep("busy_503", hBusy, HTTP_GET);
  // the forced-starved bench key closes the connection instead of a 503
  g_fields = 300; g_forceStarved = true;
  { const Out o = run(hBuffered, LIMIT, 5000, HTTP_GET); printf("STARVEDKEY closed=%d sent=%d\n", (int)o.closed, (int)o.sent); }
  g_forceStarved = false;
  // AC5: the numbers in the counter and in the line are those of the moment itself
  printf("STRUCT size=%zu\n", sizeof(HeapDiagSection));
  { const Out o = run(hBuffered, LIMIT, 5000, HTTP_GET);
    printf("VALUES code=%d count=%u free=%u dram=%u log=%s", o.code, o.cuts, (unsigned)CUTS(iWebCutLastFree), (unsigned)CUTS(iWebCutLastDramBlock), o.log.c_str()); }
#if CUT_COUNTER
  { state.heapdiag = HeapDiagSection(); state.heapdiag.iWebCutCount = 0xFFFF; webNoteCut(0, WebHeapNow{200000u, 90000u, 90000u});
    printf("CAPPED count=%u free=%u dram=%u\n", (unsigned)state.heapdiag.iWebCutCount, (unsigned)state.heapdiag.iWebCutLastFree, (unsigned)state.heapdiag.iWebCutLastDramBlock); }
#endif
  // the forced cut on a healthy heap
  g_fields = 60;
  const Out full = run(hBuffered, NONE, 0, HTTP_GET);
  auto forced = [&](const char* what, void (*h)(), HTTPMethod m, const char* uri) {
    g_uri = uri; const Out o = run(h, NONE, 0, m); g_uri = "/api/v2/test";
    printf("FORCED %s code=%d retry=%d closed=%d whole=%d count=%u waiting=%u live=%ld\n", what, o.code, (int)o.retry, (int)o.closed, (int)(o.sent && o.body == full.body), o.cuts, (unsigned)CUT_KNOB, o.live); };
  printf("KNOB set=%d", restKnobSet(g_restKnobs, "restcut", "1000")); printf(" toobig=%d\n", restKnobSet(g_restKnobs, "restcut", "20001"));
  forced("debug_route", hBuffered, HTTP_GET, "/api/v2/debug/flags");
  forced("shorter", hSmall, HTTP_GET, "/api/v2/sensors/labels");
  forced("get", hBuffered, HTTP_GET, "/api/v2/test");
  forced("get_again", hBuffered, HTTP_GET, "/api/v2/test");
  restKnobSet(g_restKnobs, "restcut", "1000"); forced("post", hBuffered, HTTP_POST, "/api/v2/test");
  restKnobSet(g_restKnobs, "restcut", "1");    forced("labels", hSmall, HTTP_GET, "/api/v2/sensors/labels");
  forced("labels_again", hSmall, HTTP_GET, "/api/v2/sensors/labels");
  return 0;
}
"""

FAKE_LOG_H = """#pragma once
#include <stdlib.h>
extern "C" void *track_malloc(size_t n);
extern "C" void track_free(void *p);
#define malloc(n) track_malloc(n)
#define free(p) track_free(p)
#define log_e(...) ((void)0)
"""


def has_counter():
    """Sources from before the counter (the red run) have neither the field nor its functions."""
    return "iWebCutCount" in read(SRC / "OTGW-firmware.h")


def firmware_slices():
    compat, rest, fs = read(SRC / "webServerCompat.h"), read(SRC / "restAPI.ino"), read(SRC / "FSexplorer.ino")
    small = region(compat, "send EXACTLY ONCE ]", "// PROGMEM body send without a heap copy.", "small answers")
    buffered = region(compat, "//=====[ Small-JSON path", "// ADR-146 / TASK-886: the ArduinoJson chunked-pull path", "buffered answers")
    new = "class RestBufferedResponse" in compat
    out = ["class RestBufferedResponse;\nstatic RestBufferedResponse* g_restStream = nullptr;\n" if new
           else "static AsyncResponseStream* g_restStream = nullptr;\n",
           region(compat, "// TASK-3710: the heap at the moment an answer ran out of memory", "//=====[ WRITE side", "the heap note")
           if has_counter() else "",
           function(compat, "inline void webAbortCurrentRequest() {"), function(compat, "inline void webApplyHeaders("), small, buffered,
           function(rest, "static void sendApiError(int httpCode, const __FlashStringHelper* message) {"),
           "static const uint32_t REST_BUSY_MIN_MAXBLOCK = 4096;\n",
           function(rest, "static void sendApiBusy(const __FlashStringHelper* message) {"),
           rest[rest.find("static WebHeapNow* s_cutLater"):rest.index("\nvoid webNoteCut(")] + "\n" if "static WebHeapNow* s_cutLater" in rest else "",
           function(rest, "void webNoteCut(", optional=not has_counter()), function(rest, "bool webForcedCut(", optional=not has_counter()),
           function(rest, "void restAnswerCut(", optional=True),
           function(fs, "void doRedirect(String msg, int wait, const char* URL, const char* rebootReason)")]
    if "static const uint32_t REST_BUSY_MIN_MAXBLOCK = 4096;" not in rest:
        raise AssertionError("REST_BUSY_MIN_MAXBLOCK changed: update this test")
    return "\n".join(out)


def heap_diag_struct():
    text = read(SRC / "OTGW-firmware.h")
    b = text.index("struct HeapDiagSection {")
    return text[b:text.index("\n};", b) + 4]


def library_slices(lib):
    text = read(lib / "WebResponses.cpp")
    impl, head = read(lib / "WebResponseImpl.h"), read(lib / "ESPAsyncWebServer.h")
    for need, where in (("class AsyncResponseStream : public AsyncAbstractResponse, public Print {", impl),
                        ("  size_t write(const uint8_t *data, size_t len);\n  size_t write(uint8_t data);", impl),
                        ("class AsyncBasicResponse : public AsyncWebServerResponse {", impl)):
        if need not in where:
            raise AssertionError(f"the library changed, the harness classes no longer match: {need}")
    if not re.search(r"RESPONSE_STREAM_BUFFER_SIZE\s+1460", head + impl):
        raise AssertionError("RESPONSE_STREAM_BUFFER_SIZE is not 1460 any more")
    return "\n".join(function(text, s) for s in (
        "AsyncBasicResponse::AsyncBasicResponse(int code, const char *contentType, const char *content) {",
        "AsyncResponseStream::AsyncResponseStream(const char *contentType, size_t bufferSize) {",
        "size_t AsyncResponseStream::write(const uint8_t *data, size_t len) {",
        "size_t AsyncResponseStream::write(uint8_t data) {"))


class CutAnswers(unittest.TestCase):
    out = None

    @classmethod
    def setUpClass(cls):
        lib, core = find_lib(), find_cbuf()
        if lib is None or core is None:
            raise unittest.SkipTest("needs the ESPAsyncWebServer source and the ESP32 core (one firmware build)")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        fake = REPO / "test" / "host" / "fake_rtos"
        (d / "freertos").mkdir()
        for h in ("FreeRTOS.h", "ringbuf.h", "semphr.h"):
            (d / "freertos" / h).write_text(read(fake / "freertos" / h), encoding="utf-8")
        (d / "sdkconfig.h").write_text(read(fake / "sdkconfig.h"), encoding="utf-8")
        (d / "esp32-hal-log.h").write_text(FAKE_LOG_H, encoding="utf-8")
        (d / "platform.h").write_text("#pragma once\n", encoding="utf-8")
        (d / "Arduino.h").write_text(ARDUINO_H, encoding="utf-8")
        for f in ("cbuf.cpp", "cbuf.h"):
            (d / f).write_text(read(core / f), encoding="utf-8")
        (d / "jsonEmit.h").write_text(read(SRC / "jsonEmit.h"), encoding="utf-8")
        (d / "restGateDiag.h").write_text(read(SRC / "restGateDiag.h"), encoding="utf-8")
        (d / "heap_diag.inc").write_text(heap_diag_struct(), encoding="utf-8")
        (d / "lib_slices.inc").write_text(library_slices(lib), encoding="utf-8")
        (d / "fw_slices.inc").write_text(firmware_slices(), encoding="utf-8")
        (d / "t.cpp").write_text(f"#define CUT_COUNTER {int(has_counter())}\n" + HARNESS, encoding="utf-8")
        exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", gcc_flags=("-O1", "-w", "-I", str(d)), cl_flags=("/w", "/I.", "/utf-8"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300)
        cls.out = r.stdout
        sha = hashlib.sha256((lib / "WebResponses.cpp").read_bytes()).hexdigest()[:12]
        print(f"library WebResponses.cpp sha256 {sha}, sources {SRC}\n{r.stdout}{r.stderr}", file=sys.stderr)
        if r.returncode != 0:
            raise AssertionError(f"harness ended with {r.returncode}")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def case(self, name):
        m = re.search(rf"^CASE {name} (.*) first=\[(.*)\]$", self.out, re.M)
        self.assertIsNotNone(m, f"no line for {name}")
        c = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", m.group(1))}
        c["first"] = m.group(2)
        self.assertGreater(c["hit"], 0, f"{name}: no allocation failed, the case tests nothing")
        self.assertGreater(c["full"], 0, f"{name}: never a complete answer, also not with enough memory")
        return c

    def never(self, c, *names):
        for n in names:
            self.assertEqual(c[n], 0, f"{n}: {c[n]} of {c['runs']} runs, first: {c['first']}")

    WRONG = ("cut200", "empty200", "crash", "nothing", "leak", "other", "wrongcount")

    def test_read_is_complete_or_can_be_asked_again(self):
        for name in ("get_1460_to_2k", "get_4k", "get_presized", "head_2k"):
            with self.subTest(name):
                c = self.case(name)
                self.never(c, *self.WRONG, "e500", "status")
                self.assertGreater(c["e503"], 0, "with a healthy heap after a short dip the browser gets a 503 with Retry-After")
                self.assertGreater(c["closed"], 0, "with an empty heap the connection is closed")

    def test_first_failure_ends_the_attempts(self):
        """A tester's unit logged up to 1495 failed requests in one burst: every later piece of the answer asked for memory again."""
        for name in ("get_1460_to_2k", "get_4k", "get_presized", "post_action"):
            with self.subTest(name):
                self.assertLessEqual(self.case(name)["denied"], 3)

    def test_answer_that_fits_the_first_buffer(self):
        self.never(self.case("get_fits_first_buffer"), *self.WRONG, "e500", "status")

    def test_action_never_invites_a_repeat(self):
        c = self.case("post_action")
        self.never(c, *self.WRONG, "e503", "status")
        self.assertGreater(c["e500"], 0)

    def test_reboot_page_reboots_and_never_invites_a_repeat(self):
        for name in ("reboot_page", "reboot_page_long"):
            with self.subTest(name):
                self.never(self.case(name), *self.WRONG, "e503", "status", "noboot")
        self.assertGreater(self.case("reboot_page")["closed"], 0)       # fits the first buffer: complete or no answer object at all
        self.assertGreater(self.case("reboot_page_long")["e500"], 0)

    def test_other_status_stays(self):
        c = self.case("html_404")
        self.assertEqual(c["refcode"], 404)
        self.never(c, *self.WRONG, "e503", "e500")
        self.assertGreater(c["status"], 0)

    def test_small_answer_is_complete_or_closed(self):
        for name in ("small_get", "small_post", "small_flash_text", "small_progmem", "busy_503"):
            with self.subTest(name):
                self.never(self.case(name), *self.WRONG, "e500", "status")

    def test_status_only_never_ends_the_firmware(self):
        c = self.case("status_only")
        self.assertEqual((c["refcode"], c["refbytes"], c["refheaders"]), (204, 0, 2))
        self.never(c, *self.WRONG)

    def test_headers_are_kept(self):
        self.assertEqual(self.case("small_get")["refheaders"], 2)      # Connection and the CORS header
        self.assertEqual(self.case("reboot_page")["refheaders"], 1)    # Refresh
        self.assertEqual(self.case("busy_503")["refheaders"], 3)       # Connection, Retry-After, CORS

    def test_every_incomplete_answer_is_counted_and_logged(self):
        for name in re.findall(r"^CASE (\w+) ", self.out, re.M):
            if name == "busy_503":   # a refusal on a starved heap closes the connection by itself: that is no cut answer
                continue
            with self.subTest(name):
                self.never(self.case(name), "uncounted")

    def test_counter_costs_no_static_ram(self):
        self.assertIn("STRUCT size=196\n", self.out)   # 196 B before TASK-3710 too: the three fields fill gaps that were there

    def test_values_are_those_of_the_moment(self):
        self.assertRegex(self.out, r"VALUES code=503 count=1 free=10000 dram=4900 log=Web answer cut: GET /api/v2/test stored=\d+ "
                                   r"free=10000 block=5000 dram_block=4900 count=1")
        self.assertIn("CAPPED count=65535 free=65535 dram=65535", self.out)

    def test_forced_cut(self):
        line = lambda what: re.search(rf"^FORCED {what} (.*)$", self.out, re.M).group(1)
        self.assertIn("KNOB set=1 toobig=-1", self.out)
        self.assertEqual(line("debug_route"), "code=200 retry=0 closed=0 whole=1 count=0 waiting=1000 live=0")
        self.assertEqual(line("shorter"), "code=200 retry=0 closed=0 whole=0 count=0 waiting=1000 live=0")
        self.assertEqual(line("get"), "code=503 retry=1 closed=0 whole=0 count=1 waiting=0 live=0")
        self.assertEqual(line("get_again"), "code=200 retry=0 closed=0 whole=1 count=0 waiting=0 live=0")
        self.assertEqual(line("post"), "code=500 retry=0 closed=0 whole=0 count=1 waiting=0 live=0")
        self.assertEqual(line("labels"), "code=0 retry=0 closed=1 whole=0 count=1 waiting=0 live=0")
        self.assertEqual(line("labels_again"), "code=200 retry=0 closed=0 whole=0 count=0 waiting=0 live=0")

    def test_starved_key_closes(self):
        self.assertIn("STARVEDKEY closed=1 sent=0", self.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
