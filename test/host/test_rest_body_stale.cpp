// TASK-1565 host harness: does a request read ANOTHER request's body, of the previous one or of one that arrives at the same time?
// The body-capture code (webServerCompat.h: webCaptureBody,
// hasBodyCompat, bodyCompat) is included from the generated slice, never copied.
// The mock below stands in for ESPAsyncWebServer only: a request object whose
// destructor runs its onDisconnect handler and frees _tempObject, as AsyncWebServerRequest does, and
// whose onDisconnect keeps ONE callback: a second call REPLACES the first
// (ESPAsyncWebServer WebRequest.cpp: _onDisconnectfn = fn).
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstddef>
#include <cstdlib>
#include <functional>
#include <new>
#include <string>

static int blocks = 0;            // bodies on the heap now
static bool noMemory = false;
static size_t largest = 0;       // the largest block a body asked for
static uint32_t room = 1000000;  // the largest free block of the pretended heap; a body takes its size from it
uint32_t platformMaxFreeBlock() { return room; }
static void* hostCalloc(size_t n, size_t size) { if (noMemory) return nullptr; blocks++; if (n * size > largest) largest = n * size; room -= (uint32_t)(n * size); return calloc(n, size); }

typedef std::function<void()> ArDisconnectHandler;
struct AsyncWebServerRequest {
  size_t _len;
  ArDisconnectHandler _fn;
  void* _tempObject = nullptr;
  bool _sent = false;
  explicit AsyncWebServerRequest(size_t contentLength) : _len(contentLength) {}
  ~AsyncWebServerRequest() { if (_fn) _fn(); if (_tempObject) { free(_tempObject); blocks--; } }
  void abort() { _sent = true; }
  bool isSent() const { return _sent; }
  size_t contentLength() const { return _len; }
  void onDisconnect(ArDisconnectHandler fn) { _fn = fn; }
};
static AsyncWebServerRequest* currentRequest = nullptr;
static bool g_restSlotHeld = false;
static int restReleases = 0, fileReleases = 0;
void restSlotRelease() { restReleases++; }
void restAnswerEnded(AsyncWebServerRequest*) {}   // TASK-2038
void webFileGateRelease() { fileReleases++; }

#define calloc hostCalloc
#include "body_slice.inc"
#undef calloc
#ifdef ONE_BUFFER
WebRequestBody g_requestBody{};   // sources before the body moved into the request
#endif

// The real start of processAPI() (restAPI.ino), up to its first check. That check counts here: did processAPI() go on with the request?
static int apiWentOn = 0;
static uint32_t g_lastRestRequestMs = 0;
static uint32_t millis() { return 1; }
static void webBeginRequest(AsyncWebServerRequest*) {}
static bool webConnCapExceeded() { apiWentOn++; return false; }
#include "api_start.inc"

static int failures = 0;
static void check(const char* id, bool ok, const char* what) {
  printf("CASE %s %s  %s\n", id, ok ? "pass" : "FAIL", what);
  if (!ok) failures++;
}
static void capture(AsyncWebServerRequest* r, const char* body) {
  webCaptureBody(r, (const uint8_t*)body, strlen(body), 0, strlen(body));
}
// Bytes from..to of a body, as one TCP segment brings them.
static void piece(AsyncWebServerRequest* r, const std::string& body, size_t from, size_t to) {
  webCaptureBody(r, (const uint8_t*)body.data() + from, to - from, from, body.size());
}
static bool reads(AsyncWebServerRequest* r, const std::string& body) {   // what the handler of r sees
  currentRequest = r;
  const bool same = hasBodyCompat() && body == bodyCompat();
  if (!same) printf("  request of %u bytes reads: %.60s\n", (unsigned)r->_len, hasBodyCompat() ? bodyCompat() : "(nothing)");
  currentRequest = nullptr;
  return same;
}

// One fixed storage block so request B lands on request A's address, the
// condition the allocator produces on the device.
alignas(AsyncWebServerRequest) static unsigned char slot[sizeof(AsyncWebServerRequest)];

int main() {
  // S1 control: a request with a captured body reads its own body.
  AsyncWebServerRequest* a = new (slot) AsyncWebServerRequest(40);
  capture(a, "{\"name\":\"sattargettemp\",\"value\":18.5}");
  currentRequest = a;
  check("S1", hasBodyCompat() && strstr(bodyCompat(), "18.5") != nullptr, "own captured body is visible");

  // S2 defect: A ends, B (form-urlencoded, hook never called) is created at the
  // same address with a non-zero Content-Length. It must not see A's body.
  a->~AsyncWebServerRequest();
  AsyncWebServerRequest* b = new (slot) AsyncWebServerRequest(3);
  currentRequest = b;
  check("S2", !hasBodyCompat() && bodyCompat()[0] == '\0', "same-address request without a capture sees no body");

  // S3 control: B with its own capture reads its own body, not A's.
  capture(b, "pwm");
  check("S3", hasBodyCompat() && strcmp(bodyCompat(), "pwm") == 0, "request with its own capture reads its own body");

  // S4 control: an older request that is destroyed late must not wipe the body
  // of a newer owner (keep-alive: B is current while an earlier request ends).
  AsyncWebServerRequest older(5);
  capture(&older, "older");
  capture(b, "newer");
  currentRequest = b;
  older.~AsyncWebServerRequest();
  new (&older) AsyncWebServerRequest(0);   // keep the automatic destructor valid
  check("S4", hasBodyCompat() && strcmp(bodyCompat(), "newer") == 0, "late end of another request keeps the current body");

  b->~AsyncWebServerRequest();
  currentRequest = nullptr;

  // S5 defect (bench): body captured, then the REST gate is taken and
  // webArmSlotRelease() runs. Its callback must still release the body, and the
  // gate slot exactly once.
  restReleases = fileReleases = 0;
  a = new (slot) AsyncWebServerRequest(40);
  capture(a, "{\"name\":\"sattargettemp\",\"value\":18.5}");
  currentRequest = a; g_restSlotHeld = true;
  webArmSlotRelease();
  a->~AsyncWebServerRequest();
  check("S5", restReleases == 1 && fileReleases == 0,
        "capture then gate arm: gate released once");
  b = new (slot) AsyncWebServerRequest(3);
  currentRequest = b; g_restSlotHeld = false;
  check("S5b", !hasBodyCompat() && bodyCompat()[0] == '\0', "next request at the same address sees no body");
  b->~AsyncWebServerRequest();

  // S6: rearming replaces the callback, never duplicates REST/body cleanup.
  restReleases = fileReleases = 0;
  a = new (slot) AsyncWebServerRequest(40);
  capture(a, "body6");
  currentRequest = a; g_restSlotHeld = true;
  webArmSlotRelease();
  webArmSlotRelease();
  a->~AsyncWebServerRequest();
  check("S6", restReleases == 1 && fileReleases == 0,
        "rearmed REST/body callback runs once; file release stays response-owned");

  // S7: the gate is taken (and armed) BEFORE the body capture; the capture must
  // not lose the gate release.
  restReleases = fileReleases = 0;
  a = new (slot) AsyncWebServerRequest(40);
  currentRequest = a; g_restSlotHeld = true;
  webArmSlotRelease();
  capture(a, "body7");
  a->~AsyncWebServerRequest();
  check("S7", restReleases == 1,
        "gate armed before capture: gate still released once");
  currentRequest = nullptr; g_restSlotHeld = false;

  // Two bodies on their way at the same time, each in two pieces.
  const std::string A(1800, 'a'), B(1500, 'b'), small("{\"value\":21.5}");
  {
    AsyncWebServerRequest p(A.size()), q(B.size());
    piece(&p, A, 0, 1000); piece(&q, B, 0, 1000); piece(&p, A, 1000, A.size()); piece(&q, B, 1000, B.size());
    const bool first = reads(&p, A), second = reads(&q, B);
    check("P1", first && second, "two bodies in turns: each request reads its own body");
  }
  {
    AsyncWebServerRequest p(A.size());
    piece(&p, A, 0, 1000);
    { AsyncWebServerRequest q(small.size()); capture(&q, small.c_str()); check("P2a", reads(&q, small), "a small body in between is read whole"); }
    piece(&p, A, 1000, A.size());
    check("P2", reads(&p, A), "the body that was on its way is still whole after a small one in between");
  }
  {
    AsyncWebServerRequest q(B.size());
    { AsyncWebServerRequest p(A.size()); piece(&p, A, 0, 1000); }
    piece(&q, B, 0, 1000); piece(&q, B, 1000, B.size());
    check("P3", reads(&q, B), "a request that ends halfway leaves nothing behind");
  }
  {
    const std::string big(4000, 'x');
    AsyncWebServerRequest p(big.size());
    piece(&p, big, 0, 1436); piece(&p, big, 1436, 2872); piece(&p, big, 2872, 4000);
    check("P4", reads(&p, big.substr(0, 2559)), "a body that is too long: the first 2559 bytes, as before");
  }
  {
    AsyncWebServerRequest p(A.size());
    noMemory = true; piece(&p, A, 0, 1000); noMemory = false; piece(&p, A, 1000, A.size());
    check("P5", p.isSent() || reads(&p, A), "no memory for the body: the connection is broken off, or the body is whole");
  }
  {
    // Content-Length is what the client says, not what it sends.
    static const uint8_t bytes[4000] = {'z'};
    bool capped = true;
    for (size_t total : {(size_t)2559, (size_t)2560, (size_t)100000, (size_t)4294967295u, (size_t)-1}) {
      largest = 0;
      AsyncWebServerRequest p(total);
      webCaptureBody(&p, bytes, 1, 0, total);
      webCaptureBody(&p, bytes, sizeof(bytes), 1, total);
      webCaptureBody(&p, bytes, sizeof(bytes), 4001, total);
      currentRequest = &p;
      if (largest > 2560 || strnlen(bodyCompat(), 5000) > 2559) { printf("  Content-Length %zu takes %zu bytes\n", total, largest); capped = false; }
      currentRequest = nullptr;
    }
    check("P7", capped, "a huge Content-Length never takes more than 2560 bytes");
    largest = 0;
    AsyncWebServerRequest p(4);
    webCaptureBody(&p, (const uint8_t*)"12345678", 8, 0, 4);
    webCaptureBody(&p, (const uint8_t*)"abcdefgh", 8, 8, 4);
    check("P8", largest <= 5 && strncmp((currentRequest = &p, bodyCompat()), "1234", 4) == 0, "more bytes than Content-Length says: the rest is dropped");
    currentRequest = nullptr;
  }
  // The room that stays free for the answers: 4096 bytes in one block after the body is kept.
  {
    room = 4096 + 1801; AsyncWebServerRequest p(A.size()); piece(&p, A, 0, 1000); piece(&p, A, 1000, A.size());
    check("M1", !p.isSent() && reads(&p, A) && room == 4096, "just enough room: the body is kept whole");
  }
  {
    room = 4096 + 1800; AsyncWebServerRequest p(A.size()); piece(&p, A, 0, 1000); piece(&p, A, 1000, A.size());
    check("M2", p.isSent() && !p._tempObject && room == 4096 + 1800, "one byte short: the connection is broken off and nothing is kept");
  }
  {
    room = 4096 + 2 * 1801 - 1; AsyncWebServerRequest p(A.size()), q(A.size()); piece(&p, A, 0, 1000); piece(&q, A, 0, 1000);
    check("M3", !p.isSent() && q.isSent() && !q._tempObject && room == 4096 + 1800, "a second body counts what the first one took");
  }
  {
    room = 10; AsyncWebServerRequest p(0); webCaptureBody(&p, (const uint8_t*)"", 0, 0, 0);
    check("M4", !p.isSent(), "a request without a body is never broken off here");
    room = 1000000;
  }
  // The library calls processAPI() also after webCaptureBody() broke the connection off.
  {
    room = 4096 + 1800; AsyncWebServerRequest p(A.size()); piece(&p, A, 0, 1000); piece(&p, A, 1000, A.size());
    apiWentOn = 0; processAPI(&p);
    check("M5", p.isSent() && apiWentOn == 0, "a request that was broken off: processAPI() stops at once");
    room = 1000000;
  }
  {
    AsyncWebServerRequest p(A.size()), q(0); piece(&p, A, 0, 1000); piece(&p, A, 1000, A.size());
    apiWentOn = 0; processAPI(&p); processAPI(&q);
    check("M6", apiWentOn == 2, "a request with its whole body, and one without a body: processAPI() goes on");
  }
  check("P6", blocks == 0, "no body stays on the heap");

  printf(failures ? "FAILED %d\n" : "ALL PASS\n", failures);
  return failures ? 1 : 0;
}
