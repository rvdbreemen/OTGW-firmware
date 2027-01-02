/* 
***************************************************************************  
**  Program  : restAPI
**  Version  : v2.1.0-beta.10
**
**  Copyright (c) 2021-2026 Robert van den Breemen
**     based on Framework ESP8266 from Willem Aandewiel
**
**  TERMS OF USE: GNU GPLv3. See bottom of file.                                                            
***************************************************************************      
*/

#include <string.h>
#include <ctype.h>
#if HAS_REMOTE_TELEMETRY
#include <atomic>
#endif

#define RESTDebugTln(...) DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebugTlnX, __VA_ARGS__)
#define RESTDebugln(...)  DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebuglnX, __VA_ARGS__)
#define RESTDebugTf(...)  DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebugTfX, __VA_ARGS__)
#define RESTDebugf(...)   DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebugfX, __VA_ARGS__)
#define RESTDebugT(...)   DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebugTX, __VA_ARGS__)
#define RESTDebug(...)    DEBUG_GATED(bRestAPI, DBGREC_RESTAPI, DebugX, __VA_ARGS__)

// REST API debug: tracks last response status for the access-log line.
// Set by sendApiError/sendApiOptions; defaults to 200 before each handler.
static int16_t restResponseStatus = 0;

// TASK-884/883: max concurrent in-flight REST requests before returning 503 (backpressure).
// 4 matches the verified-safe realistic load (the 4-worker load test passes clean);
// excess is rejected cheaply so the heap is never asked to hold more concurrent response
// buffers than it can serve. AsyncResponseStream buffers each whole response in one
// contiguous cbuf (RESPONSE_STREAM_BUFFER_SIZE then grown via resizeAdd); under flood the
// internal-RAM heap fragments below the response size, every grow alloc fails, and
// AsyncResponseStream::write() logs "Failed to allocate" per overflowing write through the
// slow esp_diagnostics hook until async_tcp misses the 30 s watchdog (45e26b8d / ADR-145
// trail). Pre-sizing alone did NOT stop this (hardware A/B, alpha.212); the driver is the
// number of large contiguous buffers competing at once. So the cap is HEAP-TIER-AWARE
// (restEffectiveInflightCap below): the static ceiling holds while maxblock is healthy and
// tightens toward 1 as the largest contiguous block shrinks, serializing big responses
// under pressure (more cheap 503s) instead of piling cbufs into the resize storm. This is a
// mitigation for the architectural whole-response-buffer issue; the real fix is true
// chunked/pull-based streaming, scoped to TASK-883. restInFlight is async_tcp-task-local
// (all handlers serialize on the one async_tcp task; no atomic needed).
#ifndef REST_MAX_INFLIGHT
#define REST_MAX_INFLIGHT 4   // TASK-3104, ADR-300 (was 2, ADR-165): the ceiling when the memory rule below admits; -DREST_MAX_INFLIGHT=255 disables the gate (A/B "raw" arm)
#endif
static uint8_t restInFlight = 0;

// TASK-2921: prerelease bench key 'B' (handleDebug.ino). While it is on, the REST gate acts as on a starved
// heap: the in-flight cap is 1 and the busy path closes the connection instead of building a 503 (TASK-2910),
// so that branch runs on a real AsyncWebServer connection without starving the heap. Off at every boot;
// production builds compile the check to a constant false.
#if defined(_VERSION_PRERELEASE)
static std::atomic<bool> s_restForceStarved{false};
bool restDebugToggleForceStarved() {
  const bool on = !s_restForceStarved.load();
  s_restForceStarved.store(on);
  return on;
}
static inline bool restForceStarved() { return s_restForceStarved.load(std::memory_order_relaxed); }
#else
static inline bool restForceStarved() { return false; }
#endif

// TASK-3091: the cap the heap-tier clamp below starts from. Prerelease builds can override it at runtime (debug flag "restcap",
// telnet key 'R', RAM only, 2..8; state.debug.iRestCap, 0 = no override = the shipped cap REST_MAX_INFLIGHT) so one binary can sweep N on
// the bench; the stable always uses the compile-time REST_MAX_INFLIGHT.
#if defined(_VERSION_PRERELEASE)
static inline uint8_t restCapBase() {
  const uint8_t n = state.debug.iRestCap;
  return (n < 2) ? (uint8_t)REST_MAX_INFLIGHT : ((n > 8) ? 8 : n);
}
#else
static inline uint8_t restCapBase() { return REST_MAX_INFLIGHT; }
#endif

// TASK-3285: connections the patched ESPAsyncWebServer request parse refused on a low heap (defined in the patched WebRequest.cpp).
// In every build: device/info reads it (TASK-3698).
extern uint32_t otgw_asyncws_parse_refused;

#if defined(_VERSION_PRERELEASE)
// TASK-3104 parts A to C (restGateDiag.h): the requirement rule ("restrule"), the send cap ("txcap"), the statistics and the telnet
// line ("restlog"). RAM only, off at every boot, prerelease builds only; a stable build compiles to the code without them.
static RestGateKnobs g_restKnobs;
static RestGateRow*  g_restRows = nullptr;       // REST_ROWS rows, made by the first GET of debug/restgate and never freed (TASK-3755); async_tcp only
static uint32_t      g_restRefused[RGR_COUNT];   // why a request was refused, per reason (index = RestGateReason)
static uint32_t      g_restGateSeq = 0;
static bool          g_restAlone = false;        // the request in flight was admitted alone and nothing else was admitted since
static bool          g_restMonitorOn = false;    // the IDF heap monitor runs for the request admitted alone
static uint32_t      g_restAdmFree = 0;          // free internal heap at admission
static uint32_t      g_restAdmMs = 0;
static int8_t        g_restPendingRow = -1;      // the endpoint row of the request in flight, set when its handler returned
static uint16_t      g_restRmaxN1Last = 0;
static void restGateReleaseNote();               // defined below (restSlotRelease() calls it)
#endif

// TASK-3104, ADR-300 (supersedes ADR-165): REST admission by the measured memory need. Nothing in flight: one request is always admitted
// (liveness). Otherwise up to REST_MAX_INFLIGHT (4) requests run while the largest free block holds one request's biggest single
// allocation plus headroom (REST_RULE_BNEED, 8192 B) and the free heap holds REST_RULE_FNEED_BASE (8192 B) plus the measured transient need
// of one request (REST_RMAX, 14336 B: series 4 of the sweep, one request's free-heap dip). When the memory is short nothing new is
// admitted (cap = requests in flight) and the cheap 503 follows. The cbuf of the biggest response (settings, about 8.6 KB) no longer shares
// a buffer with the settings read (TASK-883), so the old 16000/24000 tiers of ADR-165 no longer hold. Prerelease builds keep that rule as
// an A/B arm (restrule 0) and the starved-heap key of TASK-2921.
static inline uint8_t restEffectiveInflightCap() {
  // <=1 = minimal cap; ==255 = the "disable the gate" A/B raw-arm sentinel (line 35). Both bypass the memory rule so 255 measures truly
  // unmitigated behaviour under load, not gated-vs-gated.
  if (REST_MAX_INFLIGHT <= 1 || REST_MAX_INFLIGHT >= 255) return REST_MAX_INFLIGHT;
  if (restForceStarved()) return 1;   // TASK-2921 bench key: the starved-heap cap
  const uint32_t mb = platformMaxFreeBlock();
  const uint32_t fh = platformFreeHeap();
  uint32_t rmax = REST_RMAX;
#if defined(_VERSION_PRERELEASE)
  rmax = g_restKnobs.rmax;
  if (g_restKnobs.rule == 0) {   // the rule before ADR-300 (A/B arm): 16000 floor, 24000 test, base cap 2
    if (mb < 16000) return 1;
    if (mb < 24000) return (restCapBase() < 2) ? restCapBase() : 2;
    return restCapBase();
  }
#endif
  if (restInFlight == 0) return 1;   // one request is always admitted
  if (restRuleVerdict(mb, fh, rmax) == RGR_NONE) return restCapBase();
  return restInFlight;               // memory short: nothing new while these run
}

// TASK-3230 (ADR-300 B2): the number the web UI is told to keep in flight (rest_max_inflight in /api/v2/health): what the memory rule above
// admits NOW, not the compile-time ceiling. The same verdict as restEffectiveInflightCap() with one request in flight, so it never exceeds
// the cap that function returns for any request count of 1 or more: the base cap while the memory holds, otherwise 1. A page that sends
// what the device admits gets no cheap 503 for the rest. The bypass values (<=1, 255), the starved key and the old-rule A/B arm follow
// restEffectiveInflightCap() the same way.
static inline uint8_t restAdvertisedInflight() {
  if (REST_MAX_INFLIGHT <= 1 || REST_MAX_INFLIGHT >= 255) return REST_MAX_INFLIGHT;
  if (restForceStarved()) return 1;
  const uint32_t mb = platformMaxFreeBlock();
  const uint32_t fh = platformFreeHeap();
  uint32_t rmax = REST_RMAX;
#if defined(_VERSION_PRERELEASE)
  rmax = g_restKnobs.rmax;
  if (g_restKnobs.rule == 0) {   // the rule before ADR-300 (A/B arm), as in restEffectiveInflightCap()
    if (mb < 16000) return 1;
    if (mb < 24000) return (restCapBase() < 2) ? restCapBase() : 2;
    return restCapBase();
  }
#endif
  return (restRuleVerdict(mb, fh, rmax) == RGR_NONE) ? restCapBase() : 1;
}

// ADR-147 D4.1: backpressure gate for the LittleFS static-file path (webSendFile in
// webServerCompat.h). Static serving allocates an esp_littlefs FD struct + a VFS read
// buffer + the AsyncWebServer file-response buffer from the heap per concurrent stream;
// under fragmentation a small FD-struct alloc fails ("esp_littlefs: Unable to allocate
// FD"), the invalid-source response then hangs, the leaked accept slot drains the 16-slot
// lwIP PCB pool, and the webserver dies (TASK-879 silent hang). Limit active file
// streams before allocating their file/buffer state; webSendFile queues ordinary
// contention in a bounded response-owned FIFO. SEPARATE counter from the REST gate
// keeps the proven REST path untouched. Base cap 2 per ADR-165, clamped to 1 under
// fragmentation. All admission, polling and destruction run on async_tcp.
#ifndef WEB_FILE_MAX_INFLIGHT
#define WEB_FILE_MAX_INFLIGHT 2
#endif

// ADR-188: cap all possible senders, except identified idle file waiters.
// A queued candidate reserves one sender before becoming eligible to transmit.
#ifndef WEB_MAX_TX_CONNECTIONS
#define WEB_MAX_TX_CONNECTIONS 4
#endif
static bool webConnCapExceeded(bool report = true, bool reserve = false) {
  const uint16_t held = WebQueuedFileResponse::txHolding() + (reserve ? 1 : 0);
  const uint16_t ws   = webSocketClientCount();
  const uint16_t http = (held > ws) ? (uint16_t)(held - ws) : 0;
#if defined(_VERSION_PRERELEASE)
  const uint16_t txCap = g_restKnobs.txcap;   // TASK-3104 part B: "txcap", 4 = WEB_MAX_TX_CONNECTIONS
#else
  const uint16_t txCap = WEB_MAX_TX_CONNECTIONS;
#endif
  if (http <= txCap) return false;
  if (!report) return true;
#if defined(_VERSION_PRERELEASE)
  g_restRefused[RGR_TX]++;
#endif
  PlatformTcpTxBreakdown why;   // TASK-1947: a second walk, on the refusal path only
  WebQueuedFileResponse::txBreakdown(&why);
  RESTDebugTf(PSTR("WEB CONN CAP: %u connections hold TX (%u ws, cap %u) => 503 "
                   "[est-idle %u est-data %u closing-data %u closing-fin %u syn-rcvd %u other %u, %u B queued]\r\n"),
              held, ws, (unsigned)txCap, why.estIdle, why.estData,
              why.closingData, why.closingFin, why.synRcvd, why.otherEmpty,
              (unsigned)why.payloadBytes);
  state.heapdiag.iWebConn503Count++;
  return true;
}

static uint8_t webFileInFlight = 0;
// Silent: a pending response may retry admission on every native response poll.
bool webFileGateTryAdmit() {
  uint8_t cap = WEB_FILE_MAX_INFLIGHT;
  const uint32_t mb = platformMaxFreeBlock();
  // TASK-1673: the two-tab dip runs out of total heap (3.7 KB free) while the largest block
  // is still 12.8 KB, so total free heap also caps the streams at one.
  if (mb < 16000 || platformFreeHeap() < 24000) cap = 1;
  else if (mb < 24000 && cap > 2) cap = 2;   // only ever lowers the cap
  if (webFileInFlight >= cap) return false;
  webFileInFlight++;
  if (webFileInFlight > state.heapdiag.iWebfileInflightHwm) state.heapdiag.iWebfileInflightHwm = webFileInFlight;  // TASK-1017
  return true;
}
bool webFileGateCanSend(bool reserve) { return !webConnCapExceeded(false, reserve); }
void webFileGateRejected() {
  RESTDebugTf(PSTR("WEBFILE BUSY: pending queue full or wait expired => 503 (freeheap=%u maxblock=%u)\r\n"),
              platformFreeHeap(), platformMaxFreeBlock());
  state.heapdiag.iWebfile503Count++;
}
void webFileGateRelease() { if (webFileInFlight) webFileInFlight--; }
uint8_t webFileInFlightNow() { return webFileInFlight; }  // TASK-1673 dip snapshot
// TASK-1679: runs on async_tcp inside the file response ack wrapper.
void webAckLowObserve(uint32_t windowMin, uint32_t freeBefore) {
  state.heapdiag.iAckLowHits++;
  if (windowMin >= state.heapdiag.iAckLowMin) return;
  state.heapdiag.iAckLowMin        = windowMin;
  state.heapdiag.iAckLowFreeBefore = freeBefore;
  state.heapdiag.iAckLowFiles      = webFileInFlight;
}
uint8_t restInFlightNow()    { return restInFlight; }
void restSlotRelease()
{
  if (restInFlight) restInFlight--;
#if defined(_VERSION_PRERELEASE)
  restGateReleaseNote();   // TASK-3104 part C
#endif
}

// Zero-allocation HTTP method to string (returns PROGMEM pointer).
// Replaced an older helper that returned String, i.e. a heap allocation per
// call; that helper has since been deleted (ADR-004, no String in hot paths).
static const char* httpMethodToStr(HTTPMethod m) {
  switch (m) {
    case HTTP_GET:     return "GET";
    case HTTP_POST:    return "POST";
    case HTTP_PUT:     return "PUT";
    case HTTP_PATCH:   return "PATCH";
    case HTTP_DELETE:  return "DELETE";
    case HTTP_OPTIONS: return "OPTIONS";
    case HTTP_HEAD:    return "HEAD";
    default:           return "?";
  }
}

// H3: Send dynamic CORS Allow-Origin header echoing the request Origin,
// instead of a wildcard. Only sends the header when Origin is present.
static void sendCorsOriginHeader() {
  // At most 127 characters of what the client sent. No allocation on the hot path.
  static char originBuf[128];
  strlcpy(originBuf, headerCompat(F("Origin")), sizeof(originBuf));
  if (originBuf[0] != '\0') {
    webPushHeader(F("Access-Control-Allow-Origin"), originBuf);
  }
}

//=======================================================================
// RESTful v2 API: Consistent JSON error response helper (ADR-035)
// Returns: {"error":{"status":N,"message":"..."}}
//=======================================================================
static void sendApiError(int httpCode, const __FlashStringHelper* message) {
  restResponseStatus = httpCode;
  char jsonBuff[200];
  snprintf_P(jsonBuff, sizeof(jsonBuff),
    PSTR("{\"error\":{\"status\":%d,\"message\":\"%S\"}}"),
    httpCode, (PGM_P)message);
  sendCorsOriginHeader();
  webSend(httpCode, F("application/json"), jsonBuff);
}

// T44: 405 responses with RFC 7231 §6.5.5 Allow header
static void sendApiMethodNotAllowed(const __FlashStringHelper* allowedMethods) {
  webPushHeader(F("Allow"), allowedMethods);
  sendApiError(405, F("Method not allowed"));
}

// TASK-1124: a 503 caused by transient heap or concurrency pressure carries
// Retry-After: 1, like the static-file gate (webServerCompat.h, TASK-960), so a
// client backs off instead of hammering the gate. A 503 that reports missing
// hardware or a disconnected MQTT uses sendApiError() and carries no Retry-After.
// TASK-2910: on a starved heap the 503 itself cannot be built: the response and its header list nodes come
// from operator new, which aborted the firmware there (.61, beta.388, 2026-11-19, task async_tcp:
// processAPI -> sendApiBusy -> addHeader). Below REST_BUSY_MIN_MAXBLOCK the connection is closed
// without a response; the client sees a reset and retries. Same threshold as a starved heap for
// the WiFi supervisor (WIFI_STARVED_MAXBLOCK, networkStuff.ino).
static const uint32_t REST_BUSY_MIN_MAXBLOCK = 4096;
static void sendApiBusy(const __FlashStringHelper* message) {
  if (restForceStarved() || platformMaxFreeBlock() < REST_BUSY_MIN_MAXBLOCK) {
    webAbortCurrentRequest();
    return;
  }
  webPushHeader(F("Retry-After"), F("1"));
  sendApiError(503, message);
}

// TASK-3710 (AC5): every web answer that did not fit in memory is counted here, with the heap at that moment, and logged with its route
// (twice when the 503 or 500 that replaces it does not fit either).
// Not gated by the REST debug flag: it is rare, and it is the only trace of a page that stayed empty. The route is the path without the query.
// TASK-3817: a handler that answers while it holds the labels lock sets s_cutLater, and logs the line itself after the unlock.
static WebHeapNow* s_cutLater = nullptr;
static void webLogCut(size_t stored, const WebHeapNow& heap) {
  DebugTf(PSTR("Web answer cut: %s %s stored=%u free=%lu block=%lu dram_block=%lu count=%u\r\n"),
          httpMethodToStr(methodCompat()), uriCompat(), (unsigned)stored, (unsigned long)heap.freeHeap,
          (unsigned long)heap.block, (unsigned long)heap.dramBlock, (unsigned)state.heapdiag.iWebCutCount);
}
void webNoteCut(size_t stored, const WebHeapNow& heap) {
  const auto cap16 = [](uint32_t v) { return (uint16_t)(v > 0xFFFFu ? 0xFFFFu : v); };
  if (restResponseStatus == 200) restResponseStatus = 503;   // for the REST log and telemetry: this answer did not arrive (restAnswerCut() may say 500)
  if (state.heapdiag.iWebCutCount < 0xFFFF) state.heapdiag.iWebCutCount++;
  state.heapdiag.iWebCutLastFree      = cap16(heap.freeHeap);
  state.heapdiag.iWebCutLastDramBlock = cap16(heap.dramBlock);
  if (s_cutLater) *s_cutLater = heap;
  else webLogCut(stored, heap);
}

// jsonChunked.h, RestPieces::fill(): an answer in pieces was broken off, because a value in the part already sent had changed. Expected
// around a save of the settings; at any other time a closure reads a value live that belongs in its snapshot. Its own counter:
// iWebCutCount means that memory ran out. The route comes from the request itself, uriCompat() is another request by now.
void webNoteShift(const char* route) {
  if (state.heapdiag.iWebShiftCount < 0xFF) state.heapdiag.iWebShiftCount++;
  DebugTf(PSTR("Web answer broken off, a value changed while it was sent: %s count=%u\r\n"), route, (unsigned)state.heapdiag.iWebShiftCount);
}

#if defined(_VERSION_PRERELEASE)
// Debug flag "restcut" (POST /api/v2/debug/flags {"name":"restcut","value":N}): the first answer above N bytes is cut, once, so the
// repeat succeeds. The debug routes are left out, or the answer to that POST would use it up.
bool webForcedCut(size_t total) {
  if (g_restKnobs.cut == 0 || total <= g_restKnobs.cut || strstr_P(uriCompat(), PSTR("/debug/")) != nullptr) return false;
  g_restKnobs.cut = 0;
  return true;
}
#endif

// TASK-3710: a buffered answer did not fit in memory and restFinalize() (webServerCompat.h) threw it away. A read gets the 503 with
// Retry-After: it can ask again. A request that did something gets a 500 without Retry-After, because asking again would do it twice.
// An answer that already carried another status keeps it, without the text. On a starved heap the connection is closed in all three cases.
void restAnswerCut(int code, bool acted) {
  const HTTPMethod method = methodCompat();
  const bool read = !acted && (method == HTTP_GET || method == HTTP_HEAD);
  restResponseStatus = (code != 200) ? code : (read ? 503 : 500);
  if (restForceStarved() || platformMaxFreeBlock() < REST_BUSY_MIN_MAXBLOCK) {
    webAbortCurrentRequest();
    return;
  }
  if (code != 200) webSendStatus(code);
  else if (read)   sendApiBusy(F("the answer did not fit in memory"));
  else             sendApiError(500, F("low memory: the request may have been carried out, its answer is lost"));
}

// TASK-3276: the handlers' own memory floor (a handler needs a block of 8192 B, or its response could not be allocated) refuses with
// "low heap". That is not the ADR-300 admission rule (maxblock 8192 AND freeheap 22528 B), so restGateCountRefusal() never saw it and the
// page counted refusals the device did not (bench 2026-12-05: 25 of 27). Every such refusal is counted here, then answered as before.
static void sendApiBusyLowHeap() {
  state.heapdiag.iRestLowHeapCount++;
  {   // the largest block at the refusal (TASK-3276): which block sizes the floors refuse at
    const uint32_t mb = platformMaxFreeBlock();
    const uint16_t b = (mb > 0xFFFFu) ? (uint16_t)0xFFFF : (uint16_t)mb;
    state.heapdiag.iRestLowHeapLastBlock = b;
    if (b < state.heapdiag.iRestLowHeapMinBlock) state.heapdiag.iRestLowHeapMinBlock = b;
  }
#if defined(_VERSION_PRERELEASE)
  g_restRefused[RGR_LOWHEAP]++;
#endif
  sendApiBusy(F("low heap"));
}

// A: Boot-time flash & filesystem values cached once at startup.
// Avoids repeated SPI-flash queries on every /api/v2/device/info call.
// Uses platform abstraction functions so this compiles on both ESP8266 and ESP32.
struct BootFlashCache {
  uint32_t    sketchSize;
  uint32_t    freeSketchSpace;
  char        flashChipId[9];     // formatted as "%08X"
  float       flashChipSizeMB;
  float       flashChipRealSizeMB;
  float       flashChipSpeedMHz;
  uint8_t     flashChipModeIdx;   // index into flashMode[] array
  float       littleFSSizeMB;
};
static BootFlashCache sBootFlash;

void cacheBootFlashInfo() {
  sBootFlash.sketchSize          = platformSketchSize();
  sBootFlash.freeSketchSpace     = platformFreeSketchSpace();
  snprintf_P(sBootFlash.flashChipId, sizeof(sBootFlash.flashChipId),
             PSTR("%08X"), (unsigned int)platformFlashChipId());
  sBootFlash.flashChipSizeMB     = platformFlashChipSize()     / 1024.0f / 1024.0f;
  sBootFlash.flashChipRealSizeMB = platformFlashChipRealSize() / 1024.0f / 1024.0f;
  sBootFlash.flashChipSpeedMHz   = floorf(platformFlashChipSpeed() / 1000.0f / 1000.0f);
  sBootFlash.flashChipModeIdx    = platformFlashChipMode();
  FSInfo fsinfo;
  platformFSInfo(fsinfo);
  sBootFlash.littleFSSizeMB      = fsinfo.totalBytes / (1024.0f * 1024.0f);
}

//=======================================================================
// CSRF same-origin helper for admin operations (ADR-056 §2)
// Returns true if the request appears to come from the same origin.
// Permissive for legacy/non-browser clients that don't send Origin/Referer.
static bool isSameOriginRequest() {
  // Copies on the stack, no String (H6). Their sizes are part of the check: a host name over 63 characters never matches.
  char originBuf[128];
  char hostBuf[64];

  strlcpy(originBuf, headerCompat(F("Origin")), sizeof(originBuf));
  if (originBuf[0] == '\0') {
    strlcpy(originBuf, headerCompat(F("Referer")), sizeof(originBuf));
  }
  if (originBuf[0] == '\0') return true;  // no origin header — allow (non-browser client)

  strlcpy(hostBuf, hostHeaderCompat(), sizeof(hostBuf));
  if (hostBuf[0] == '\0') return true;  // can't validate without Host header

  const char* schemeSep = strstr(originBuf, "://");
  if (schemeSep == nullptr) {
    RESTDebugTln(F("REST CSRF: malformed Origin/Referer, rejecting"));
    return false;
  }
  const char* hostStart = schemeSep + 3;
  const char* pathStart = strchr(hostStart, '/');
  size_t hostLen = pathStart ? (size_t)(pathStart - hostStart) : strlen(hostStart);
  size_t reqHostLen = strlen(hostBuf);
  if (hostLen != reqHostLen || strncasecmp(hostStart, hostBuf, hostLen) != 0) {
    RESTDebugTf(PSTR("REST CSRF: origin host != request host '%s'\r\n"), hostBuf);
    return false;
  }
  return true;
}

// HTTP Basic Auth helper (ADR-056)
// Returns true if request is authorized (no password set, or valid credentials
// AND same-origin CSRF check passes).
// Sends 401 or 403 and returns false if auth/CSRF fails.
bool checkHttpAuth() {
  if (settings.sHTTPpasswd[0] == '\0') return true;  // auth disabled

  // SECURITY (ADR-056): do NOT short-circuit OPTIONS here. The /api/v2 CORS
  // preflight is already answered upstream in processAPI (OPTIONS -> sendApiOptions
  // -> 204, before any handler or this auth check). A blanket "OPTIONS returns
  // true" would let a cross-origin CORS preflight bypass Basic Auth AND the
  // same-origin CSRF check on the HTTP_ANY admin routes (/ReBoot, /ResetWireless,
  // /pic) whose handlers reach their side effect directly: a malicious LAN page's
  // preflight could wipe WiFi credentials or reboot the device. OPTIONS therefore
  // falls through to the same auth + same-origin gate as every other method.

  if (!authenticateCompat("admin", settings.sHTTPpasswd)) {
    webRequestAuth();
    return false;
  }

  if (!isSameOriginRequest()) {
    sendApiError(403, F("CSRF protection: invalid origin"));
    return false;
  }

  return true;
}

//=======================================================================

static bool isDigitStr(const char *s) {
  if (s == nullptr || *s == '\0') return false;
  while (*s) {
    if (!isdigit(static_cast<unsigned char>(*s))) return false;
    s++;
  }
  return true;
}

static bool parseMsgId(const char *token, uint8_t &msgId) {
  if (!isDigitStr(token)) return false;
  long val = strtol(token, nullptr, 10);
  if (val < 0 || val > OT_MSGID_MAX) return false;
  msgId = static_cast<uint8_t>(val);
  return true;
}


//=======================================================================
// v2 API Route Dispatch Table (ADR-050)
// Each resource gets its own handler function. Adding a new endpoint
// requires: (1) add handler function, (2) add one entry to kV2Routes[].
//=======================================================================

#define API_MAX_WORDS  8
#define API_WORD_LEN   32

static void diagCaptureRest(uint8_t routeIdx, const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method);

static void handleHealth(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleSettings(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleSensors(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleDevice(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleFlash(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handlePic(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleFirmware(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleFilesystem(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleSimulate(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleOtgw(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleWebhook(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleSAT(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleDiscovery(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleMqtt(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleDebugDump(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);
static void handleGraph(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);  // TASK-1296
static void handleDiag(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);   // TASK-1666
// TASK-585: WiFi network scan
static void handleNetwork(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI);

void sendOTValue(int msgid);
void sendOTLabel(const char *msglabel);
void sendOTmonitorV2();
void sendFilesystemHashCheck();
void sendApiNotFound(const char *URI);

// Common OPTIONS/CORS preflight response for all v2 endpoints
static void sendApiOptions() {
  sendCorsOriginHeader();
  webPushHeader(F("Access-Control-Allow-Methods"), F("GET, POST, PUT, OPTIONS"));
  webPushHeader(F("Access-Control-Allow-Headers"), F("Content-Type"));
  webPushHeader(F("Access-Control-Max-Age"), F("86400"));
  webSendStatus(204);
}

// Helper to queue a command from URL segment or request body, with validation
static void handleCommandSubmit(const char* cmdStr) {
  if (!hasOTCommandInterface()) {
    sendApiError(503, F("No OT command interface detected - commands disabled"));
    return;
  }
  if (!cmdStr || cmdStr[0] == '\0') {
    sendApiError(400, F("Missing command"));
    return;
  }
  constexpr size_t kMaxCmdLen = sizeof(cmdqueue[0].cmd) - 1;
  const size_t cmdLen = strlen(cmdStr);
  // OTGW commands are a letter, a letter or digit (C2=, H2=), '=' and a value (otgwCommandFormatOk, TASK-1709).
  // Other prefixes are rejected so malformed bytes cannot reach the command queue (review I2).
  if (!otgwCommandFormatOk(cmdStr, cmdLen)) {
    sendApiError(400, F("Invalid command format (expected XX=value)"));
    return;
  }
  if (cmdLen > kMaxCmdLen) {
    sendApiError(413, F("Command too long"));
    return;
  }
  // TASK-1970: while SAT is enabled an external CV control command is refused (ADR-179, the same rule
  // addCommandToQueue() and the OT-Direct handler apply). Refuse it here with its own answer: it stays
  // refused while SAT controls the boiler, a full queue (503 below) clears by itself. On OT-Direct the
  // command was queued with 202 and refused later on the loop task, out of the client's sight.
  if (satOwnsControlSetpoint() && satBlocksExternalCommand(cmdStr, static_cast<int>(cmdLen))) {
    satNoteExternalRefused(cmdStr, static_cast<int>(cmdLen));
    sendApiError(409, F("Command refused: SAT is in control of the boiler (disable SAT to send it)"));
    return;
  }
  // TASK-1761: a full queue (PIC) or a full OT-Direct text ring is Dropped: say so instead of 202.
  if (addCommandToQueue(cmdStr, static_cast<int>(cmdLen)) == CmdQueueResult::Dropped) {
    sendApiError(503, F("Command not queued (queue full)"));
    return;
  }
  sendCorsOriginHeader();
  webSend(202, F("application/json"), F("{\"status\":\"queued\"}"));
}

static void sendSimulationStatus() {
  static const char kOTGWSimulationFile[] PROGMEM = "/otgw_simulation.log";
  // TASK-1294: replay is always available. Since TASK-1071 it runs loop-side on every
  // board and transport, and without a /otgw_simulation.log on LittleFS it replays the
  // fixture built into the firmware. "source" says which one the next replay reads:
  // "file" when the LittleFS file exists, else "builtin". TASK-1899: this runs on async_tcp, so it reads the flag the
  // loop task keeps (refreshLittleFSFileFlags(), helperStuff.ino) instead of a cross-core LittleFS.exists().
  const bool haveFile = LittleFSsimFilePresent;
  char jsonBuf[240];
  snprintf_P(jsonBuf, sizeof(jsonBuf),
             PSTR("{\"simulation\":{\"active\":%s,\"available\":true,\"source\":\"%s\",\"file\":\"%S\",\"interval_ms\":%lu,\"timing\":\"%s\"}}"),
             state.debug.bOTGWSimulation ? "true" : "false",
             haveFile ? "file" : "builtin",
             reinterpret_cast<PGM_P>(kOTGWSimulationFile),
             static_cast<unsigned long>(state.debug.iOTGWSimulationIntervalMs),
             otgwReplayTimingMode());
  sendCorsOriginHeader();
  webSend(200, F("application/json"), jsonBuf);
}

static void setOTGWSimulationEnabled(bool enabled) {
  state.debug.bOTGWSimulation = enabled;
  state.debug.iOTGWSimulationNextDueMs = 0;
  if (enabled) requestOTGWReplayReselect();   // TASK-1294: a start re-picks file vs built-in, as the status says
  requestOTGWSimulationEvent(enabled);   // TASK-1321: the loop task sends the WS event (the log buffer has one writer)
}

//=== Resource handler functions ===

static void handleHealth(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  sendHealth();
}

static void handleSettings(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  // Auth required for all methods (GET includes sensitive config)
  if (!checkHttpAuth()) return;
  if (method == HTTP_POST || method == HTTP_PUT) {
    postSettings();
  } else if (method == HTTP_GET) {
    sendDeviceSettings();
  } else {
    sendApiMethodNotAllowed(F("GET, POST, PUT"));
  }
}

static void sendSensorStatus() {
  // ADR-141 / TASK-885: streaming JsonEmit replaces the JsonDocument path. The
  // getDallasAddress() shared static buffer is emitted immediately as the key, so
  // no per-device String() copy is needed (mirrors sendDeviceInfoV2/sendOTmonitorV2).
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.beginObject(F("sensors"));     // "sensors":{

    // Dallas temperature sensors
    je.field(F("dallas_enabled"),  settings.sensors.bEnabled);
    je.field(F("dallas_detected"), bSensorsDetected);
    je.field(F("dallas_count"),    (int32_t)DallasrealDeviceCount);
    je.field(F("dallas_gpio"),     (int32_t)settings.sensors.iPin);
    je.field(F("dallas_poll_sec"), (int32_t)settings.sensors.iInterval);
    je.field(F("simulated"),       state.debug.bSensorSim);

    // Individual sensor readings
    if (bSensorsDetected || state.debug.bSensorSim) {
      je.beginObject(F("devices"));   // "devices":{
      for (int i = 0; i < DallasrealDeviceCount; i++) {
        const char *addr = getDallasAddress(DallasrealDevice[i].addr);
        if (!addr) continue;
        je.beginObject(addr);         // dynamic per-address key
        je.field(F("temp"),  DallasrealDevice[i].tempC);
        je.field(F("epoch"), (uint32_t)DallasrealDevice[i].lasttime);
        je.endObject();
      }
      je.endObject();                 // close "devices"
    }

    // S0 pulse counter
    je.beginObject(F("s0"));          // "s0":{
    je.field(F("enabled"),  settings.s0.bEnabled);
    je.field(F("gpio"),     (int32_t)settings.s0.iPin);   // TASK-3120: -1 = not set
    je.field(F("poll_sec"), settings.s0.iInterval);
    je.field(F("pulses"),   (uint32_t)OTGWs0pulseCount);
    je.field(F("total"),    (uint32_t)OTGWs0pulseCountTot);
    je.field(F("power_kw"), OTGWs0powerkw);
    je.field(F("epoch"),    (uint32_t)OTGWs0lasttime);
    je.endObject();                   // close "s0"

    je.endObject();                   // close "sensors"
    je.endObject();                   // close root
  }
  restFinalize();
}

static void handleSensors(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (wc == 4 || (wc > 4 && strcmp_P(words[4], PSTR("status")) == 0)) {
    // GET /api/v2/sensors or GET /api/v2/sensors/status
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    sendSensorStatus();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("labels")) == 0) {
    if (method == HTTP_GET) {
      getDallasLabels();
    } else if (method == HTTP_POST || method == HTTP_PUT) {
      updateAllDallasLabels();
    } else {
      sendApiMethodNotAllowed(F("GET, POST, PUT"));
    }
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handleDevice(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (wc > 4 && strcmp_P(words[4], PSTR("info")) == 0) {
    sendDeviceInfoV2();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("time")) == 0) {
    sendDeviceTimeV2();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("crashlog")) == 0) {
    sendDeviceCrashLog();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("coredump")) == 0) {
    sendDeviceCoreDump();   // TASK-1560, admin route (ADR-210)
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handleFlash(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (wc > 4 && strcmp_P(words[4], PSTR("status")) == 0) {
    sendFlashStatus();
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handlePic(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (!isPICEnabled()) { sendApiError(503, F("No PIC detected - PIC functions disabled")); return; }
  if (wc > 4 && strcmp_P(words[4], PSTR("flash-status")) == 0) {
    sendPICFlashStatus();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("update-check")) == 0) {
    sendPICUpdateCheck();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("settings")) == 0) {
    sendPICsettings();
  } else {
    sendApiNotFound(originalURI);
  }
}

#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
static void handleOTDirect(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (!isOTDirectEnabled()) { sendApiError(503, F("No OT-Direct hardware: OT-Direct functions disabled")); return; }

  if (wc > 4 && strcmp_P(words[4], PSTR("status")) == 0) {
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    sendOTDirectStatus();
  }
  // POST /api/v2/otdirect/mode?mode=gateway|monitor|bypass
  else if (wc > 4 && strcmp_P(words[4], PSTR("mode")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!hasArgCompat("mode")) { sendApiError(400, F("Missing 'mode' parameter")); return; }
    String modeStr = argCompat("mode");
    // TASK-438: GW=0 is now monitor (PIC parity); bypass moved to GW=P alias.
    const char* gw = nullptr;
    if (modeStr == F("gateway"))       gw = "GW=1";
    else if (modeStr == F("monitor"))  gw = "GW=0";
    else if (modeStr == F("bypass"))   gw = "GW=P";
    else if (modeStr == F("master"))   gw = "GW=S";
    else if (modeStr == F("loopback")) gw = "GW=L";
    else { sendApiError(400, F("Invalid mode. Use: gateway, monitor, bypass, master, loopback")); return; }
    if (addCommandToQueue(gw, 4, true) == CmdQueueResult::Dropped) { sendApiError(503, F("Command not queued (queue full)")); return; }
    // TASK-1761: the switch runs on the loop task at its next pass, so this status can still show the old mode.
    sendOTDirectStatus();
  }
  // GET /api/v2/otdirect/settings — read OTD settings
  // POST /api/v2/otdirect/settings?... — update
  else if (wc > 4 && strcmp_P(words[4], PSTR("settings")) == 0) {
    if (method == HTTP_GET) {
      AsyncResponseStream* strm = restBeginStream("application/json");
      if (strm) {
        JsonEmit je(*strm);
        je.beginObject();                       // root {
        je.beginObject(F("otdirect_settings")); // "otdirect_settings":{
        je.field(F("mode"),            (int32_t)settings.otd.iMode);
        je.field(F("setback_temp"),    settings.otd.fSetbackTemp);
        // TASK-584: ventilation override persistence
        je.field(F("vent_enable"),      settings.otd.bVentEnable);
        je.field(F("open_bypass"),      settings.otd.bOpenBypass);
        je.field(F("auto_bypass"),      settings.otd.bAutoBypass);
        je.field(F("free_vent_enable"), settings.otd.bFreeVentEnable);
        je.field(F("vent_setpoint"),    (int32_t)settings.otd.iVentSetpoint);
        je.endObject();                         // close "otdirect_settings"
        je.endObject();                         // close root
      }
      restFinalize();
    } else if (method == HTTP_POST || method == HTTP_PUT) {
      // TASK-3782: check both numbers first, so a refused request changes nothing
      if (hasArgCompat("setbacktemp") && refuseSettingValue("OTDsetbacktemp", argCompat("setbacktemp"))) return;
      if (hasArgCompat("ventsetpoint") && refuseSettingValue("OTDventsetpoint", argCompat("ventsetpoint"))) return;
      if (hasArgCompat("setbacktemp"))    updateSetting("OTDsetbacktemp", argCompat("setbacktemp"));
      // TASK-584: ventilation override persistence settings
      if (hasArgCompat("ventenable"))    updateSetting("OTDventenable", argCompat("ventenable"));
      if (hasArgCompat("openbypass"))    updateSetting("OTDopenbypass", argCompat("openbypass"));
      if (hasArgCompat("autobypass"))    updateSetting("OTDautobypass", argCompat("autobypass"));
      if (hasArgCompat("freeventenable")) updateSetting("OTDfreeventenable", argCompat("freeventenable"));
      if (hasArgCompat("ventsetpoint"))  updateSetting("OTDventsetpoint", argCompat("ventsetpoint"));
      sendOTDirectStatus();
    } else {
      sendApiMethodNotAllowed(F("GET, POST"));
    }
  }
  // GET /api/v2/otdirect/overrides — list all active overrides
  // POST /api/v2/otdirect/overrides?action=sr&msgid=X&value=HHHH — set stored response
  // POST /api/v2/otdirect/overrides?action=cr&msgid=X — clear stored response
  // POST /api/v2/otdirect/overrides?action=rm&msgid=X&value=HHHH — set response modifier
  // POST /api/v2/otdirect/overrides?action=cm&msgid=X — clear response modifier
  // POST /api/v2/otdirect/overrides?action=ui&msgid=X — mark unknown ID
  // POST /api/v2/otdirect/overrides?action=ki&msgid=X — mark known ID
  else if (wc > 4 && strcmp_P(words[4], PSTR("overrides")) == 0) {
    if (method == HTTP_GET) {
      sendCorsOriginHeader();
      sendOTDirectOverridesJSON();
    } else if (method == HTTP_POST || method == HTTP_PUT) {
      if (!hasArgCompat("action") || !hasArgCompat("msgid")) {
        sendApiError(400, F("Missing 'action' and/or 'msgid' parameter")); return;
      }
      // TASK-3876: 1 to 3 digits up to 127, checked as the command checks it.
      const char* msgidRaw = argCompat("msgid");
      uint8_t msgid = 0;
      if (strlen(msgidRaw) > 3 || otdPicDataIdArg(msgidRaw, 0, msgid)) {
        sendApiError(400, F("Invalid msgid (0-127)")); return;
      }

      char action[4];   // room for one character too many
      strlcpy(action, argCompat("action"), sizeof(action));
      char cmdBuf[16];
      if (strcmp_P(action, PSTR("sr")) == 0 || strcmp_P(action, PSTR("rm")) == 0) {
        if (!hasArgCompat("value")) { sendApiError(400, F("Missing 'value' parameter")); return; }
        const char* valRaw = argCompat("value");
        // Validate value is hex, max 4 chars
        size_t vLen = strlen(valRaw);
        if (vLen == 0 || vLen > 4) { sendApiError(400, F("Invalid value (hex, 1-4 chars)")); return; }
        for (size_t i = 0; i < vLen; i++) {
          if (!isxdigit((unsigned char)valRaw[i])) { sendApiError(400, F("Invalid value (hex chars only)")); return; }
        }
        if (action[0] == 's') {   // SR= reads decimal bytes: its hex form takes a value without a letter as decimal, so 0100 became 100
          const unsigned data = (unsigned)strtoul(valRaw, nullptr, 16);
          snprintf_P(cmdBuf, sizeof(cmdBuf), PSTR("SR=%u:%u,%u"), msgid, data >> 8, data & 0xFF);
        } else {
          snprintf_P(cmdBuf, sizeof(cmdBuf), PSTR("RM=%u:%s"), msgid, valRaw);
        }
      } else if (strcmp_P(action, PSTR("cr")) == 0 || strcmp_P(action, PSTR("cm")) == 0 ||
                 strcmp_P(action, PSTR("ui")) == 0 || strcmp_P(action, PSTR("ki")) == 0) {
        const char* prefix;
        if (strcmp_P(action, PSTR("cr")) == 0)      prefix = "CR=";
        else if (strcmp_P(action, PSTR("cm")) == 0)  prefix = "CM=";
        else if (strcmp_P(action, PSTR("ui")) == 0)  prefix = "UI=";
        else                                        prefix = "KI=";
        snprintf_P(cmdBuf, sizeof(cmdBuf), PSTR("%s%u"), prefix, msgid);
      } else {
        sendApiError(400, F("Invalid action. Use: sr, cr, rm, cm, ui, ki")); return;
      }
      if (addCommandToQueue(cmdBuf, strlen(cmdBuf), true) == CmdQueueResult::Dropped) {   // TASK-1761
        sendApiError(503, F("Command not queued (queue full)")); return;
      }
      // Return the override list (TASK-1761: the command runs at the next loop pass, so it may not show yet)
      sendCorsOriginHeader();
      sendOTDirectOverridesJSON();
    } else {
      sendApiMethodNotAllowed(F("GET, POST"));
    }
  }
  else {
    sendApiNotFound(originalURI);
  }
}
#endif

static void handleFirmware(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (wc > 4 && strcmp_P(words[4], PSTR("files")) == 0) {
    apifirmwarefilelist();
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handleFilesystem(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (wc > 4 && strcmp_P(words[4], PSTR("files")) == 0) {
    apilistfiles();
  } else if (wc > 4 && strcmp_P(words[4], PSTR("hash-check")) == 0) {
    sendFilesystemHashCheck();
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handleSimulate(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  const bool isGet = (method == HTTP_GET);
  const bool isPostOrPut = (method == HTTP_POST || method == HTTP_PUT);

  if (wc == 4) {
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    sendSimulationStatus();
    return;
  }

  if (wc > 4 && strcmp_P(words[4], PSTR("start")) == 0) {
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    // TASK-1071: replay is driven by handleOTReplay() from the loop on every board and
    // transport, and the fixture reaches processOT() through the same
    // dispatchOTGWInputLine() a real frame takes, so OT-Direct boards can replay too.
    // TASK-1294: the replay can no longer be unavailable. Without a LittleFS fixture
    // (or without LittleFS) it replays the fixture built into the firmware, so the
    // earlier 409 for an unmounted filesystem is gone.
    setOTGWSimulationEnabled(true);
    sendSimulationStatus();
    return;
  }

  if (wc > 4 && strcmp_P(words[4], PSTR("stop")) == 0) {
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    setOTGWSimulationEnabled(false);
    sendSimulationStatus();
    return;
  }

  sendApiNotFound(originalURI);
}

static void handleOtgw(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  const bool isGet = (method == HTTP_GET);
  const bool isPostOrPut = (method == HTTP_POST || method == HTTP_PUT);

  if (wc <= 4) { sendApiNotFound(originalURI); return; }

  if (strcmp_P(words[4], PSTR("otmonitor")) == 0 || strcmp_P(words[4], PSTR("telegraf")) == 0) {
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    sendOTmonitorV2();
  } else if (strcmp_P(words[4], PSTR("messages")) == 0 || strcmp_P(words[4], PSTR("id")) == 0) {
    // GET /api/v2/otgw/messages/{id} or /api/v2/otgw/id/{id} (compat alias)
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    uint8_t msgId = 0;
    if (wc > 5 && parseMsgId(words[5], msgId)) {
      sendOTValue(msgId);
    } else {
      sendApiError(400, F("Invalid or missing message ID"));
    }
  } else if (strcmp_P(words[4], PSTR("commands")) == 0) {
    // POST /api/v2/otgw/commands — command in body, 202 Accepted
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    const char* body = bodyCompat();
    char cmdBuf[64] = "";
    // const char* overload: no String heap copy (ADR-004; TASK-886 review L2).
    if (!extractJsonField(body, F("command"), cmdBuf, sizeof(cmdBuf))) {
      strlcpy(cmdBuf, body, sizeof(cmdBuf));
    }
    otgwCommandDropLineEnd(cmdBuf);
    handleCommandSubmit(cmdBuf);
  } else if (strcmp_P(words[4], PSTR("command")) == 0) {
    // POST /api/v2/otgw/command/{cmd} — backward compat alias (prefer /commands)
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    if (wc <= 5 || words[5][0] == '\0') { sendApiError(400, F("Missing command")); return; }
    handleCommandSubmit(words[5]);
  } else if (strcmp_P(words[4], PSTR("diagnose")) == 0) {
    // POST /api/v2/otgw/diagnose — raw keystrokes for the PIC's diagnostic test
    // menu, which speaks text rather than OpenTherm. Deliberately BYPASSES the
    // command queue: that queue exists for OTGW commands with retry semantics,
    // and a menu wants the bytes as typed, in order, once.
    //
    // Fail-closed on the firmware type. Unlike the boot-command skip, which is
    // fail-open so an unidentified PIC still gets its commands, there is no
    // sensible reason to push menu keystrokes at a gateway PIC.
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    if (!isPICEnabled()) { sendApiError(503, F("No PIC detected - PIC functions disabled")); return; }
    if (!isDiagnoseFirmware()) { sendApiError(409, F("PIC is not running diagnostic firmware")); return; }

    const char* body = bodyCompat();
    char dataBuf[33] = "";
    // No raw-body fallback (TASK-1133, 1.x parity): a body without a usable "data"
    // field, such as {"input":"\r"}, was written to the PIC verbatim before.
    if (!extractJsonField(body, F("data"), dataBuf, sizeof(dataBuf))) {
      sendApiError(400, F("Missing data, or longer than 32 characters"));
      return;
    }

    // Printable ASCII plus CR only. The menu reads a line and acts on CR; an LF
    // would submit a second, empty choice and redraw the menu unasked.
    uint8_t outBytes[sizeof(dataBuf)];
    size_t outLen = 0;
    for (size_t i = 0; dataBuf[i] != '\0' && outLen < sizeof(outBytes); i++) {
      const char c = dataBuf[i];
      if (c == '\r' || (c >= 0x20 && c <= 0x7E)) outBytes[outLen++] = static_cast<uint8_t>(c);
    }
    if (outLen == 0) { sendApiError(400, F("Nothing sendable in body")); return; }

    // enqueuePICTx returns false on a full TX queue, so say what actually went
    // rather than assuming the whole payload was handed over.
    if (!enqueuePICTx(outBytes, outLen)) { sendApiError(503, F("PIC transmit queue full")); return; }
    sendCorsOriginHeader();
    char resp[48];
    snprintf_P(resp, sizeof(resp), PSTR("{\"status\":\"sent\",\"bytes\":%u}"),
               static_cast<unsigned>(outLen));
    webSend(202, F("application/json"), resp);
  } else if (strcmp_P(words[4], PSTR("discovery")) == 0 || strcmp_P(words[4], PSTR("autoconfigure")) == 0) {
    // POST /api/v2/otgw/discovery (or /autoconfigure compat alias)
    if (!isPostOrPut) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    sendCorsOriginHeader();
    webSend(202, F("application/json"), F("{\"status\":\"accepted\"}"));
    doAutoConfigure();
  } else if (strcmp_P(words[4], PSTR("reset_water_total")) == 0) {
    // POST /api/v2/otgw/reset_water_total: zero the DHW water total (ADR-176, TASK-1123),
    // the REST half of set/<node>/otgw/reset_water_total. Answered like
    // /api/v2/sat/reset_integral. This handler runs on the async_tcp task and the total
    // is loop-task state, so it only queues the reset (the TASK-1176 pattern); loop()
    // zeroes RAM and /dhw_water.json and publishes 0 before it decodes the next frame.
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    queueDHWWaterMeterReset();
    sendCorsOriginHeader();
    webSend(200, F("application/json"), F("{\"status\":\"ok\",\"dhw_water_total\":0}"));
  } else if (strcmp_P(words[4], PSTR("label")) == 0) {
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    if (wc <= 5 || words[5][0] == '\0') { sendApiError(400, F("Missing label")); return; }
    sendOTLabel(words[5]);
  } else if (strcmp_P(words[4], PSTR("boiler-support")) == 0) {
    // TASK-692 port (dev TASK-686): GET /api/v2/otgw/boiler-support ->
    // unsupported_read / unsupported_write arrays sourced from the in-RAM
    // bitmaps populated by processOT. ADR-146: built with streaming JsonEmit (not ArduinoJson);
    // document so the OTmap label/friendly strings are escape-safe (the old
    // snprintf path did not escape them). label/friendly are PROGMEM const
    // char* literals — store-by-pointer is safe, they outlive the document.
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    sendCorsOriginHeader();
    {
      AsyncResponseStream* strm = restBeginStream("application/json");
      if (strm) {
        JsonEmit je(*strm);
        je.beginObject();                          // root {
        je.beginArray(F("unsupported_read"));      // "unsupported_read":[
        for (int i = 0; i <= 255; i++) {
          if (!isBoilerMsgIdUnsupportedRead((uint8_t)i)) continue;
          OTlookup_t item;
          const char* label = "Unknown";
          const char* friendly = "";
          if (i <= OT_MSGID_MAX) { PROGMEM_readAnything(&OTmap[i], item); label = item.label; friendly = item.friendlyname; }
          je.beginObject();
          je.field(F("id"),       i);
          je.field(F("label"),    label);
          je.field(F("friendly"), friendly);
          je.endObject();
        }
        je.endArray();                             // close "unsupported_read"
        je.beginArray(F("unsupported_write"));     // "unsupported_write":[
        for (int i = 0; i <= 255; i++) {
          if (!isBoilerMsgIdUnsupportedWrite((uint8_t)i)) continue;
          OTlookup_t item;
          const char* label = "Unknown";
          const char* friendly = "";
          if (i <= OT_MSGID_MAX) { PROGMEM_readAnything(&OTmap[i], item); label = item.label; friendly = item.friendlyname; }
          je.beginObject();
          je.field(F("id"),       i);
          je.field(F("label"),    label);
          je.field(F("friendly"), friendly);
          je.endObject();
        }
        je.endArray();                             // close "unsupported_write"
        je.endObject();                            // close root
      }
      restFinalize();
    }
  } else if (strcmp_P(words[4], PSTR("ot-support")) == 0) {
    // TASK-694 port (dev TASK-689): GET /api/v2/otgw/ot-support -> bilateral
    // OT support map. Compact mode — only msgIDs where at least one of the
    // six bitmaps has the bit set. ADR-146: streaming JsonEmit (not ArduinoJson); the six
    // ts*/bl* fields stay real JSON bools (assigned from the native bool vars).
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    sendCorsOriginHeader();
    {
      AsyncResponseStream* strm = restBeginStream("application/json");
      if (strm) {
        JsonEmit je(*strm);
        je.beginObject();                 // root {
        je.beginArray(F("msgids"));       // "msgids":[
        for (int i = 0; i <= 255; i++) {
          const uint8_t id = (uint8_t)i;
          const bool tsR  = isThermostatMsgIdSentRead(id);
          const bool tsW  = isThermostatMsgIdSentWrite(id);
          const bool blAR = isBoilerMsgIdAckedRead(id);
          const bool blAW = isBoilerMsgIdAckedWrite(id);
          const bool blUR = isBoilerMsgIdUnsupportedRead(id);
          const bool blUW = isBoilerMsgIdUnsupportedWrite(id);
          if (!(tsR || tsW || blAR || blAW || blUR || blUW)) continue;
          OTlookup_t item;
          const char* label = "Unknown";
          if (id <= OT_MSGID_MAX) { PROGMEM_readAnything(&OTmap[id], item); label = item.label; }
          je.beginObject();
          je.field(F("id"),    id);
          je.field(F("label"), label);
          je.field(F("tsR"),   tsR);
          je.field(F("tsW"),   tsW);
          je.field(F("blAR"),  blAR);
          je.field(F("blAW"),  blAW);
          je.field(F("blUR"),  blUR);
          je.field(F("blUW"),  blUW);
          je.endObject();
        }
        je.endArray();                    // close "msgids"
        je.endObject();                   // close root
      }
      restFinalize();
    }
  } else if (strcmp_P(words[4], PSTR("overrides")) == 0) {
    // ADR-118: GET /api/v2/otgw/overrides -> active gateway-override values that the
    // boiler-side-worldview gate (ADR-096/103) drops from canonical. Additive surface;
    // distinct from the OT-Direct overrides under /api/v2/otdirect/overrides.
    // ADR-146: streaming JsonEmit (not ArduinoJson); value is the native float (serialised
    // directly, no dtostrf) and age_s an unsigned long.
    if (!isGet) { sendApiMethodNotAllowed(F("GET")); return; }
    sendCorsOriginHeader();
    {
      AsyncResponseStream* strm = restBeginStream("application/json");
      if (strm) {
        JsonEmit je(*strm);
        je.beginObject();                 // root {
        char bootId[9];
        snprintf_P(bootId, sizeof(bootId), PSTR("%08lx"), (unsigned long)controlBootId);
        je.field(F("boot_id"), bootId);
        je.field(F("control_revision"), controlRevision());
        je.beginArray(F("overrides"));    // "overrides":[
        const uint32_t now = millis();
        for (int i = 0; i < OVERRIDE_STORE_MAX; i++) {
          if (otOverrideStore[i].lastSeen == 0) continue;
          if ((now - otOverrideStore[i].lastSeen) >= OVERRIDE_ACTIVE_TIMEOUT) continue;
          const uint8_t id = otOverrideStore[i].id;
          OTlookup_t item;
          const char* label = "Unknown";
          const char* friendly = "";
          if (id <= OT_MSGID_MAX) { PROGMEM_readAnything(&OTmap[id], item); label = item.label; friendly = item.friendlyname; }
          je.beginObject();
          je.field(F("id"),       id);
          je.field(F("label"),    label);
          je.field(F("friendly"), friendly);
          je.field(F("kind"),     (otOverrideStore[i].kind == OT_OVERRIDE_ANSWER) ? "answer" : "substituted");
          je.field(F("value"),    otOverrideStore[i].value);
          je.field(F("age_s"),    (uint32_t)((now - otOverrideStore[i].lastSeen) / 1000UL));
          je.endObject();
        }
        je.endArray();                    // close "overrides"
        je.endObject();                   // close root
      }
      restFinalize();
    }
  } else {
    sendApiNotFound(originalURI);
  }
}

static void handleWebhook(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  if (wc > 4 && strcmp_P(words[4], PSTR("test")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST")); return; }
    String stateParam = argCompat(F("state"));
    if (!stateParam.length()) {
      sendApiError(400, F("Missing required 'state' parameter; expected on|1 or off|0"));
      return;
    }
    bool isOn  = (stateParam.equalsIgnoreCase("on")  || stateParam == "1");
    bool isOff = (stateParam.equalsIgnoreCase("off") || stateParam == "0");
    if (!isOn && !isOff) {
      sendApiError(400, F("Invalid state; expected on|1 or off|0"));
      return;
    }
    if (!testWebhook(isOn)) {
      if (webhookTaskNeeded()) sendApiError(503, F("The webhook sender is not running yet: try again in a minute, or restart the gateway"));
      else                     sendApiError(409, F("Switch the webhook on and set a URL first"));
      return;
    }
    sendCorsOriginHeader();
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  } else {
    sendApiNotFound(originalURI);
  }
}

// Extract value from POST body: accepts raw "21.5" or JSON {"value":"21.5"}
// Returns pointer into buf (null-terminated), or nullptr if no value found.
static const char* satExtractPostValue(const char* body, char* buf, size_t bufSize)
{
  if (!body || !*body) return nullptr;
  // Try to find "value" key in JSON: crude but avoids pulling in a JSON library
  const char* vp = strstr_P(body, PSTR("\"value\""));
  if (vp) {
    // Skip past "value" and any : and whitespace, and the opening quote of a string
    vp += 7; // strlen("\"value\"")
    while (*vp == ':' || isspace((unsigned char)*vp)) vp++;
    const bool quoted = (*vp == '"');
    if (quoted) { vp++; while (isspace((unsigned char)*vp)) vp++; }
    // Copy until quote or end; only outside a string do a comma and a brace end the value too ("0,69" was read as 0, TASK-3782)
    size_t i = 0;
    while (vp[i] && vp[i] != '"' && (quoted || (vp[i] != ',' && vp[i] != '}')) && i < bufSize - 1) {
      buf[i] = vp[i];
      i++;
    }
    if (quoted && vp[i] == '\0') return nullptr;   // no closing quote: "1} is not a value, and /sat/enable would read it as off
    buf[i] = '\0';
    return buf;
  }
  // No JSON structure found — treat body as raw value
  strlcpy(buf, body, bufSize);
  return buf;
}

//=== SAT extended health summary (detail=full) ===
// Sends a comprehensive JSON with health booleans, pressure, cycle, error,
// and auto-tune diagnostics. Built with streaming JsonEmit (ADR-146; not ArduinoJson).
// Called instead of satSendStatusJSON() when ?detail=full is present.
static void satSendHealthJSON()
{
  // --- Derive health booleans ---
  bool syncSetpoint    = state.sat.bSetpointMismatch;
  bool syncModulation  = !state.sat.bModulationReliable;
  // CH sync: computed the same way as the MQTT publisher (SATcontrol.ino)
  bool boilerCHActive  = (OTcurrentSystemState.SlaveStatus & 0x02) != 0;
  bool syncCH          = (state.sat.bActive != boilerCHActive);
  // The three health fields follow the MQTT sat/*_health contract (TASK-1496, TASK-1485):
  // true = problem, same meaning as the topics in SATcontrol.ino satPublishMQTT().
  // flame_health is null while the flame status is INSUFFICIENT_DATA (MQTT publishes nothing then).
  const SATFlameStatus fs = state.sat.eFlameStatus;
  const bool flameKnown   = (fs != SAT_FS_INSUFFICIENT_DATA);
  bool flameProblem    = (fs == SAT_FS_STUCK_ON || fs == SAT_FS_STUCK_OFF ||
                          fs == SAT_FS_PWM_SHORT || fs == SAT_FS_SHORT_CYCLING);
  // device_health: true while the boiler status has not been evaluated yet since boot
  bool deviceProblem   = !state.sat.bBoilerStatusKnown;
  const SATCycleClass lcc = satReportedLastCycleClass(state.sat, millis());
  bool cycleProblem    = (lcc == SAT_CYCLE_OVERSHOOT)
                      || (lcc == SAT_CYCLE_UNDERHEAT)
                      || (lcc == SAT_CYCLE_UNDERHEAT_PWM)
                      || (lcc == SAT_CYCLE_SHORT);

  // --- Cycle class / kind names (kept in PROGMEM via static const) ---
  static const char* const ccNames[] = {
    "none", "good", "overshoot", "underheat", "short", "uncertain",
    "underheat_pwm", "insufficient"
  };
  int ccIdx = (int)satReportedLastCycleClass(state.sat, millis());
  if (ccIdx < 0 || ccIdx > 7) ccIdx = 0;

  static const char* const ckNames[] = {
    "unknown", "ch", "dhw", "mixed"
  };
  int ckIdx = (int)state.sat.eLastCycleKind;
  if (ckIdx < 0 || ckIdx > 3) ckIdx = 0;

  // --- Build JSON response (ADR-141 / TASK-885: streaming JsonEmit) ---
  // Flat ROOT object. JsonEmit serialises NaN/Inf as null, matching the old
  // satSendJsonFloat null handling, so per-field decimal precision is dropped.
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {

    // Synchronization problem indicators (AC#3)
    je.field(F("sync_setpoint"),       syncSetpoint);
    je.field(F("sync_modulation"),     syncModulation);
    je.field(F("sync_ch"),             syncCH);

    // Pressure diagnostics (AC#4)
    je.field(F("pressure_smoothed"),   state.sat.fSmoothedPressure);
    je.field(F("pressure_drop_rate"),  state.sat.fPressureDropRate);
    je.field(F("pressure_alarm"),      state.sat.bPressureAlarm);

    // Cycle diagnostics (AC#5)
    je.field(F("cycle_kind"),          ckNames[ckIdx]);
    je.field(F("cycle_duration"),      state.sat.fLastCycleDuration);
    je.field(F("cycle_count"),         state.sat.iCycleCount);
    je.field(F("cycle_fraction_ch"),   state.sat.fLastCycleFractionCH);
    je.field(F("cycle_fraction_dhw"),  state.sat.fLastCycleFractionDHW);

    // Error / curve statistics (AC#6)
    je.field(F("error_mean"),          state.sat.fMeanError);
    je.field(F("error_stddev"),        state.sat.fErrorStdDev);
    je.field(F("error_samples"),       (int32_t)state.sat.iErrorSampleCount);
    je.field(F("heating_curve_recommendation"), state.sat.sHeatCurveRec);

    // Problem booleans, true = problem (TASK-1496; AC#7)
    if (flameKnown) je.field(F("flame_health"), flameProblem);
    else            je.fieldRawP(F("flame_health"), PSTR("null"));
    je.field(F("device_health"),       deviceProblem);
    je.field(F("cycle_health"),        cycleProblem);
    je.field(F("cycle_class"),         ccNames[ccIdx]);

    je.endObject();                   // close root
  }
  restFinalize();
}

// Check whether the current request carries ?detail=full
static bool satRequestHasDetailFull()
{
  return hasArgCompat(F("detail"))
      && strcmp_P(argCompat(F("detail")), PSTR("full")) == 0;
}

#if HAS_SAT_BLE
// TASK-508: pull two named fields from a JSON body in one call. Trivial
// wrapper over extractJsonField() (line 2167) so handleSAT label/forget
// branches stay short. TASK-743: gated on the HAS_SAT_BLE capability flag
// (not raw ESP32) to match its only caller (the BLE label/forget branch).
static bool satExtractTwoFields(const char* body,
                                const __FlashStringHelper* k1, char* v1, size_t sz1,
                                const __FlashStringHelper* k2, char* v2, size_t sz2)
{
  if (!body) return false;
  if (!extractJsonField(body, k1, v1, sz1)) return false;
  if (!extractJsonField(body, k2, v2, sz2)) return false;
  return true;
}
#endif

//=== SAT API handler ===
// GET  /api/v2/sat/status               — returns full SAT runtime state
// GET  /api/v2/sat/status?detail=full   — returns extended health diagnostics
// POST /api/v2/sat/target               — set target temperature (body: "21.0" or {"value":"21.0"})
// POST /api/v2/sat/externaltemp         — push indoor temp
// POST /api/v2/sat/externaloutdoor      — push outdoor temp
// POST /api/v2/sat/pvsurplus            — push PV-surplus power in W (TASK-640)
// POST /api/v2/sat/area/<0-3>           — push area temperature (multi-area)
// POST /api/v2/sat/sim/event            — inject sim scenario (window_open/solar_gain/sensor_noise/sensor_dropout/dhw_demand); 409 if sim off
// POST /api/v2/sat/flush                — flush short-lived data (PID integral + cycle window)
// POST /api/v2/sat/settings/<name>      — update any SAT setting (mirrors all MQTT sat/* commands)
#if HAS_SAT_BLE
// TASK-946: BLE roster input validators (the /api/v2/sat/ble/roster endpoint).
// strtol-based idx parse rejects non-numeric (atoi("foo")==0 would silently target
// slot 0); mac/bindkey validators mirror updateSetting() so the endpoint can 400 on
// malformed input instead of reporting 200 on a silent no-op store.
static bool satBleParseRosterIdx(const char* s, int& out) {
  if (!s || !*s) return false;
  char* endp = nullptr;
  long v = strtol(s, &endp, 10);
  if (*endp != '\0' || v < 0 || v >= SAT_BLE_MAX_ROSTER) return false;
  out = (int)v;
  return true;
}
static bool satBleBindkeyValid(const char* k) {       // empty (clear) or exactly 32 hex
  if (!k || k[0] == '\0') return true;
  if (strlen(k) != 32) return false;
  for (int p = 0; p < 32; p++) if (!isxdigit((unsigned char)k[p])) return false;
  return true;
}
#endif
static void handleSAT(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)
{
  if (!checkHttpAuth()) return;

  if (wc <= 4) {
    // GET /api/v2/sat — default to status
    if (method == HTTP_GET) {
      webPushHeader(F("Cache-Control"), F("no-cache"));
      if (satRequestHasDetailFull()) { satSendHealthJSON(); }
      else                           { satSendStatusJSON(); }
    } else {
      sendApiMethodNotAllowed(F("GET"));
    }
    return;
  }

  const char* sub = words[4];
  if (strcasecmp_P(sub, PSTR("status")) == 0) {
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    webPushHeader(F("Cache-Control"), F("no-cache"));
    if (satRequestHasDetailFull()) { satSendHealthJSON(); }
    else                           { satSendStatusJSON(); }
  }
  else if (strcasecmp_P(sub, PSTR("force-boiler")) == 0) {
    // TASK-802 F7-A: test-only boiler-present override so the §4.2 availability
    // gate (edge auto-disable, REST 409, MQTT enable-reject) is verifiable on
    // the bench without a physical boiler. POST/PUT body 0|1|true|false.
    // Transient (cleared on reboot); trusted-LAN only like the admin surface.
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val) { sendApiError(400, F("Missing value (0|1)")); return; }
    const bool on = EVALBOOLEAN(val);
    satSetDebugForceBoilerPresent(on);
    char msg[64];
    snprintf_P(msg, sizeof(msg),
      PSTR("{\"status\":\"ok\",\"force_boiler_present\":%s}"), on ? "true" : "false");
    webSend(200, F("application/json"), msg);
  }
  else if (strcasecmp_P(sub, PSTR("ble")) == 0 && wc > 5 && strcasecmp_P(words[5], PSTR("roster")) == 0) {
    // TASK-935: dedicated SAT BLE roster endpoint (8 slots). GET returns the
    // structured roster; bindkeys are WRITE-ONLY (only has_bindkey is emitted,
    // never the secret). PUT writes a single slot (idx required; mac/label/
    // bindkey optional) by reusing updateSetting() so all validation lives in one
    // place. DELETE clears a slot. Writes are parser-free (flat params, no JSON
    // array parsing — ADR-146). Auth already enforced at the top of handleSAT and
    // centrally for mutating methods in processAPI.
#if HAS_SAT_BLE
    if (method == HTTP_GET) {
      AsyncResponseStream* strm = restBeginStream("application/json");
      if (strm) {
        JsonEmit je(*strm);
        je.beginObject();
        je.field(F("count"), (int32_t)settings.sat.iBleRosterCount);
        je.field(F("name_prefix"), settings.sat.sBleNamePrefix);
        je.field(F("name_filter_ingest"), settings.sat.bBleNameFilterIngest);
        je.beginArray(F("slots"));
        for (int i = 0; i < SAT_BLE_MAX_ROSTER; i++) {
          je.beginObject();
          je.field(F("idx"), (int32_t)i);
          je.field(F("mac"), settings.sat.sBleMac[i]);
          je.field(F("label"), settings.sat.sBleLabel[i]);
          je.field(F("has_bindkey"), settings.sat.sBleBindkey[i][0] != '\0');
          je.endObject();
        }
        je.endArray();
        je.endObject();
      }
      restFinalize();
    }
    else if (method == HTTP_PUT || method == HTTP_POST) {
      const char* idxStr = hasArgCompat(F("idx")) ? argCompat(F("idx")) : (wc > 6 ? words[6] : nullptr);
      int idx;
      if (!satBleParseRosterIdx(idxStr, idx)) { sendApiError(400, F("idx must be an integer 0-7")); return; }
      char fld[24];
      bool wrote = false;
      // TASK-946: validate mac/bindkey HERE and 400 on malformed input. updateSetting
      // silently no-ops a bad value, so without this the PUT would falsely report 200.
      if (hasArgCompat(F("mac"))) {
        const char* mac = argCompat(F("mac"));
        if (!satBleMacValid(mac)) { sendApiError(400, F("mac must be empty or AA:BB:CC:DD:EE:FF")); return; }
        snprintf_P(fld, sizeof(fld), PSTR("SATblemac%d"), idx);     updateSetting(fld, mac);   wrote = true;
      }
      if (hasArgCompat(F("label")))   { snprintf_P(fld, sizeof(fld), PSTR("SATblelabel%d"), idx);   updateSetting(fld, argCompat(F("label"))); wrote = true; }
      if (hasArgCompat(F("bindkey"))) {
        const char* bk = argCompat(F("bindkey"));
        if (!satBleBindkeyValid(bk)) { sendApiError(400, F("bindkey must be empty or 32 hex chars")); return; }
        snprintf_P(fld, sizeof(fld), PSTR("SATblebindkey%d"), idx); updateSetting(fld, bk);    wrote = true;
      }
      if (!wrote) { sendApiError(400, F("Provide at least one of mac, label, bindkey")); return; }
      // updateSetting() armed the 2 s settings flush on the loop task; this handler runs on async_tcp and must not write settings.ini itself (TASK-3405)
      // No user-supplied text echoed (avoids JSON-escaping the label); client GETs to read back.
      char msg[80];
      snprintf_P(msg, sizeof(msg),
        PSTR("{\"status\":\"ok\",\"idx\":%d,\"has_bindkey\":%s}"),
        idx, settings.sat.sBleBindkey[idx][0] ? "true" : "false");
      sendCorsOriginHeader();
      webSend(200, F("application/json"), msg);
    }
    else if (method == HTTP_DELETE) {
      const char* idxStr = hasArgCompat(F("idx")) ? argCompat(F("idx")) : (wc > 6 ? words[6] : nullptr);
      int idx;
      if (!satBleParseRosterIdx(idxStr, idx)) { sendApiError(400, F("idx must be an integer 0-7")); return; }
      char fld[24];
      snprintf_P(fld, sizeof(fld), PSTR("SATblemac%d"), idx);     updateSetting(fld, "");
      snprintf_P(fld, sizeof(fld), PSTR("SATblelabel%d"), idx);   updateSetting(fld, "");
      snprintf_P(fld, sizeof(fld), PSTR("SATblebindkey%d"), idx); updateSetting(fld, "");
      sendCorsOriginHeader();
      webSend(200, F("application/json"), F("{\"status\":\"cleared\"}"));
    }
    else {
      sendApiMethodNotAllowed(F("GET, PUT, DELETE"));
    }
#else
    sendApiError(404, F("BLE not supported on this build"));
#endif
  }
  else if (strcasecmp_P(sub, PSTR("target")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val || !satHandleTargetTemp(val)) {
      sendApiError(400, F("Invalid or missing value (5.0-30.0)"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("externaltemp")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val || !satHandleExternalTemp(val)) {
      sendApiError(400, F("Invalid or missing numeric value"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("externaloutdoor")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val || !satHandleExternalOutdoor(val)) {
      sendApiError(400, F("Invalid or missing numeric value"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  // POST /api/v2/sat/pvsurplus — push PV-surplus power (TASK-640).
  // Body: "1500" or {"value":"1500"} or {"value":1500}. Range 0-50000 W.
  else if (strcasecmp_P(sub, PSTR("pvsurplus")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val || !satHandlePvSurplus(val)) {
      sendApiError(400, F("Invalid or missing numeric value (0-50000 W)"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  // POST /api/v2/sat/sim/event — inject a bench scenario (TASK-797 / plan §12 F2).
  // Body: {"event":"window_open|solar_gain","value":<num>,"duration_s":<int>}.
  // Honoured only while simulation is active (HTTP 409 otherwise) so it never
  // perturbs a real-boiler rig. Topic/value parsing via extractJsonField (no
  // ArduinoJson, per ADR).
  else if (strcasecmp_P(sub, PSTR("sim")) == 0) {
    if (wc < 6 || strcasecmp_P(words[5], PSTR("event")) != 0) {
      sendApiError(404, F("Unknown sim sub-resource (expected sim/event)"));
      return;
    }
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    if (!settings.sat.bSimulation) {
      sendApiError(409, F("simulation inactive: enable bSimulation before injecting events"));
      return;
    }
    if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
    const char* body = argCompat(F("plain"));
    char evtBuf[20], valBuf[16], durBuf[12];
    if (!extractJsonField(body, F("event"), evtBuf, sizeof(evtBuf))) {
      sendApiError(400, F("Missing 'event' field"));
      return;
    }
    float   value = extractJsonField(body, F("value"), valBuf, sizeof(valBuf)) ? atof(valBuf) : 0.0f;
    int32_t durS  = extractJsonField(body, F("duration_s"), durBuf, sizeof(durBuf)) ? atoi(durBuf) : 0;
    if (!satSimInjectEvent(evtBuf, value, durS)) {
      sendApiError(400, F("Unknown or unsupported event (window_open, solar_gain, sensor_noise, sensor_dropout, dhw_demand, tune_hour)"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("reset_integral")) == 0) {
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    satResetControlState();
    webSend(200, F("application/json"), F("{\"status\":\"ok\",\"integral\":0}"));
  }
  else if (strcasecmp_P(sub, PSTR("flush")) == 0) {
    // POST /api/v2/sat/flush — clear short-lived SAT data (PID integral + cycle window) (Task #237)
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    satFlushShortLivedData();
    webSend(200, F("application/json"), F("{\"result\":\"ok\",\"flushed\":[\"pid\",\"cycles\"]}"));
  }
  else if (strcasecmp_P(sub, PSTR("confirm")) == 0) {
    // POST /api/v2/sat/confirm, no body: the outside controller still decides (ADR-439)
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!satConfirmReceived()) {
      sendApiError(409, settings.sat.iStopReason ? F("SAT was switched off because a confirmation was missing; switch SAT on first")
                                                 : F("SATenabled is off; a confirmation does not switch SAT on"));
      return;
    }
    webSend(200, F("application/json"), settings.sat.iConfirmTimeoutMin ? F("{\"status\":\"ok\",\"confirm_state\":\"ok\"}")
                                                                        : F("{\"status\":\"ok\",\"confirm_state\":\"off\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("window")) == 0) {
    if (method == HTTP_POST || method == HTTP_PUT) {
      char valBuf[16];
      const char* val = nullptr;
      if (hasArgCompat(F("plain"))) {
        val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
      } else if (wc > 5) {
        val = words[5];
      }
      if (!val) { sendApiError(400, F("Missing value (open/closed)")); return; }
      bool isOpen = (strcasecmp_P(val, PSTR("open")) == 0 ||
                    strcasecmp_P(val, PSTR("1")) == 0 ||
                    strcasecmp_P(val, PSTR("ON")) == 0);
      satHandleWindow(isOpen);
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    } else {
      sendApiMethodNotAllowed(F("POST, PUT"));
    }
  }
  else if (strcasecmp_P(sub, PSTR("preset")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val) { sendApiError(400, F("Missing preset name (away/eco/comfort/sleep/activity/home)")); return; }
    satHandlePreset(val);
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("enable")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val) { sendApiError(400, F("Missing value (0/1)")); return; }
    satHandleEnabled(val);
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
#if HAS_SAT_BLE
  // TASK-508: BLE roster — discovery + select + label + forget.
  // TASK-742: gated on HAS_SAT_BLE (not raw ESP32); ESP8266 has no BLE roster.
  // Sub-routes:
  //   GET  /api/v2/sat/ble/discovery           — stream the roster as JSON
  //   POST /api/v2/sat/ble/select   {mac}      — promote roster MAC to active sensor
  //   POST /api/v2/sat/ble/label    {mac,label}— set persistent label for a roster slot
  //   POST /api/v2/sat/ble/forget   {mac}      — drop slot + clean up HA discovery
  //   POST /api/v2/sat/ble/rescan              : search for sensors: starts the scanner when it is not running
  else if (strcasecmp_P(sub, PSTR("ble")) == 0) {
    if (wc < 6) { sendApiError(400, F("Missing BLE sub-action (discovery/select/label/bindkey/forget/rescan)")); return; }
    const char* act = words[5];

    if (strcasecmp_P(act, PSTR("discovery")) == 0) {
      if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
      webPushHeader(F("Cache-Control"), F("no-cache"));
      satBLERosterSendJSON();
    }
    else if (strcasecmp_P(act, PSTR("select")) == 0) {
      if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      char macBuf[18];
      if (!extractJsonField(argCompat(F("plain")),
                            F("mac"), macBuf, sizeof(macBuf))) {
        sendApiError(400, F("Missing 'mac' field"));
        return;
      }
      if (!satBLERosterSelect(macBuf)) {
        sendApiError(404, F("MAC not in roster"));
        return;
      }
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else if (strcasecmp_P(act, PSTR("label")) == 0) {
      if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      char macBuf[18];
      char labelBuf[32];
      if (!satExtractTwoFields(argCompat(F("plain")),
                                F("mac"),   macBuf,   sizeof(macBuf),
                                F("label"), labelBuf, sizeof(labelBuf))) {
        sendApiError(400, F("Missing 'mac' or 'label' field"));
        return;
      }
      if (!satBLERosterSetLabel(macBuf, labelBuf)) {
        sendApiError(404, F("MAC not in roster"));
        return;
      }
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else if (strcasecmp_P(act, PSTR("forget")) == 0) {
      if (method != HTTP_POST && method != HTTP_PUT && method != HTTP_DELETE) {
        sendApiMethodNotAllowed(F("POST, PUT, DELETE"));
        return;
      }
      char macBuf[18];
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      if (!extractJsonField(argCompat(F("plain")),
                            F("mac"), macBuf, sizeof(macBuf))) {
        sendApiError(400, F("Missing 'mac' field"));
        return;
      }
      if (!satBLERosterForget(macBuf)) {
        sendApiError(404, F("MAC not in roster"));
        return;
      }
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else if (strcasecmp_P(act, PSTR("bindkey")) == 0) {
      // TASK-930 Phase 2: provision a roster slot's encrypted-MiBeacon bindkey.
      // Body {"mac":"AA:..","key":"<32 hex>"} (empty key clears). Allocates a slot
      // if the MAC is new (encrypted sensors cannot self-announce). The key is a
      // SECRET: validated here, never logged, never echoed back.
      if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      char macBuf[18];
      char keyBuf[40];
      if (!satExtractTwoFields(argCompat(F("plain")),
                                F("mac"), macBuf, sizeof(macBuf),
                                F("key"), keyBuf, sizeof(keyBuf))) {
        sendApiError(400, F("Missing 'mac' or 'key' field"));
        return;
      }
      size_t kl = strlen(keyBuf);
      if (kl != 0 && kl != 32) { sendApiError(400, F("bindkey must be empty or 32 hex chars")); return; }
      for (size_t p = 0; p < kl; p++) {
        if (!isxdigit((unsigned char)keyBuf[p])) { sendApiError(400, F("bindkey must be hex")); return; }
      }
      if (!satBLERosterSetBindkey(macBuf, keyBuf)) {
        sendApiError(507, F("Roster full"));
        return;
      }
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else if (strcasecmp_P(act, PSTR("rescan")) == 0) {
      // The user searches for sensors: starts the scanner until the next restart when no sensor was chosen.
      // No body needed; loop-task-safe (sets a flag, satBLELoop starts it).
      if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
      satBLERescanRequest();
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else {
      sendApiError(404, F("Unknown BLE sub-action (discovery/select/label/forget/rescan)"));
    }
  }
#endif
  else if (strcasecmp_P(sub, PSTR("mode")) == 0) {
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 5) {
      val = words[5];
    }
    if (!val) { sendApiError(400, F("Missing mode (continuous/pwm)")); return; }
    satHandleControlMode(val);
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("weather")) == 0) {
    if (wc > 5 && strcasecmp_P(words[5], PSTR("needs-setup")) == 0) {   // TASK-1969: six words, words[5] exists only from wc 6
      if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
      // "Needs setup" means: after startup grace, outside temp still missing
      // AND weather not yet valid. Browser uses this to trigger the wizard.
      // TASK-511: canonical struct is OTcurrentSystemState (PR #559 used a
      // non-existent state.sat.Toutside). See OTGW-Core.ino:3490 where OT
      // message ID 27 populates this field.
      const bool needs = (millis() >= 300000UL)
                      && (OTcurrentSystemState.Toutside == 0.0f)
                      && (state.sat.weather.iLastUpdateMs == 0);   // never fetched; an outage is no missing setup (TASK-3856)
      webPushHeader(F("Cache-Control"), F("no-cache"));
      {
        AsyncResponseStream* strm = restBeginStream("application/json");
        if (strm) {
          JsonEmit je(*strm);
          je.beginObject();             // root {
          je.field(F("needs_setup"), needs);
          je.endObject();               // close root
        }
        restFinalize();
      }
      return;
    }
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    webPushHeader(F("Cache-Control"), F("no-cache"));
    weatherSendStatusJSON();
  }
  else if (strcasecmp_P(sub, PSTR("area")) == 0) {
    // POST /api/v2/sat/area/<0-3> — push area temperature
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    if (wc <= 5) { sendApiError(400, F("Missing area index (0-3)")); return; }
    int area = atoi(words[5]);
    if (area < 0 || area >= 4) { sendApiError(400, F("Area index must be 0-3")); return; }
    char valBuf[16];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 6) {
      val = words[6];
    }
    if (!val || !satHandleAreaTemp((uint8_t)area, val)) {
      sendApiError(400, F("Invalid or missing numeric value"));
      return;
    }
    webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
  }
  else if (strcasecmp_P(sub, PSTR("settings")) == 0) {
    // POST/PUT /api/v2/sat/settings/<setting-name> — mirrors all MQTT sat/<sub-command> handlers
    if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
    if (wc <= 5) { sendApiError(400, F("Missing setting name")); return; }
    const char* settingName = words[5];
    char valBuf[64];
    const char* val = nullptr;
    if (hasArgCompat(F("plain"))) {
      val = satExtractPostValue(argCompat(F("plain")), valBuf, sizeof(valBuf));
    } else if (wc > 6) {
      val = words[6];
    }
    bool handled = false;
    bool needsVal = true;
    // No-value commands
    if (strcasecmp_P(settingName, PSTR("reset_integral")) == 0) {
      satResetControlState();
      handled = true; needsVal = false;
    }
    if (handled && !needsVal) {
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
      return;
    }
    // All remaining commands require a value
    if (!val) { sendApiError(400, F("Missing value")); return; }
    // TASK-3733: the names here are those of the MQTT table, which knows the setting behind each name
    const char* settingKey = satMqttSettingKey(settingName);
    if (settingKey != nullptr && refuseSettingValue(settingKey, val)) return;
    if (strcasecmp_P(settingName, PSTR("heating_mode")) == 0 && strcasecmp_P(val, PSTR("eco")) != 0 &&
        strcasecmp_P(val, PSTR("comfort")) != 0 && !isWholeNumberText(val)) {   // TASK-3782: has its own handler, so no setting key
      sendApiError(400, F("value must be eco, comfort, 0 or 1"));
      return;
    }
    // Special handlers
    if (strcasecmp_P(settingName, PSTR("control_mode")) == 0) {
      satHandleControlMode(val);
      handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset")) == 0) {
      satHandlePreset(val);
      handled = true;
    } else if (strcasecmp_P(settingName, PSTR("heating_mode")) == 0) {
      satHandleHeatingMode(val);
      settingKey = "SATheatingmode"; handled = true;   // no setting key in the MQTT table: it has a handler there
    // Direct updateSetting() calls
    } else if (strcasecmp_P(settingName, PSTR("pwm_switch_margin")) == 0) {   // TASK-1888
      updateSetting("SATpwmswitchmargin", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("heating_system")) == 0) {
      updateSetting("SATsystem", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("room_source")) == 0) {   // TASK-3011: auto/thermostat/external/ble/areas or 0..4
      updateSetting("SATroomsource", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("manufacturer")) == 0) {
      updateSetting("SATmanufacturer", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("max_modulation")) == 0) {
      updateSetting("SATmaxmodulation", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("dhw_setpoint")) == 0) {
      updateSetting("SATdhwsetpoint", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("max_setpoint")) == 0) {
      if (!satMaxTSetInputOk(clampSettingFloat(val, NAN, -INFINITY, INFINITY))) {   // NAN: not a number (TASK-3733)
        sendApiError(400, F("max_setpoint must be 0 (not chosen) or 20 to 80")); return; }
      updateSetting("SATmaxsetpoint", val); handled = true;   // TASK-1373: user Max flow setpoint (MaxTSet), 0 = not chosen
    } else if (strcasecmp_P(settingName, PSTR("min_start_setpoint")) == 0) {   // TASK-3269 (entry 561): 10 to 80, default 22
      const float msv = clampSettingFloat(val, NAN, -INFINITY, INFINITY);   // NAN: not a number (TASK-3733)
      if (!(msv >= (float)SAT_MINSTART_MIN && msv <= (float)SAT_MINSTART_MAX)) { sendApiError(400, F("min_start_setpoint must be 10 to 80")); return; }
      updateSetting("SATminstartsetpoint", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("dhw_enabled")) == 0) {
      updateSetting("SATdhwenabled", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("dhw_enable")) == 0) {
      // TASK-516: master DHW enable (HW= command). updateSetting() routes to
      // the SATdhwenable case in settingStuff.ino, which both persists the
      // value and queues HW=0/HW=1 when MsgID 3 HB3=1 (storage tank).
      updateSetting("SATdhwenable", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("interval")) == 0) {
      updateSetting("SATinterval", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("push_setpoint")) == 0) {
      updateSetting("SATpushsetpoint", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("flame_off_offset")) == 0) {
      updateSetting("SATflameoffset", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("overshoot_protection")) == 0) {
      updateSetting("SATovershootprotection", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("follow_thermostat")) == 0) {
      updateSetting("SATfollowthermostat", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("curve_self_tune")) == 0) {
      updateSetting("SATcurveselftune", val); handled = true;   // TASK-1525
    } else if (strcasecmp_P(settingName, PSTR("fireplace_mode")) == 0) {
      updateSetting("SATfireplace", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("mqtt_fallback")) == 0) {
      updateSetting("SATmqttfallback", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("external_temp")) == 0) {
      updateSetting("SATexternaltemp", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("flow_offset")) == 0) {
      updateSetting("SATflowoffset", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("summer_simmer")) == 0) {
      updateSetting("SATsummersimmer", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("summer_threshold")) == 0) {
      updateSetting("SATsummerthreshold", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("summer_min_hours")) == 0) {
      updateSetting("SATsummerminhours", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("simulation")) == 0) {
      // TASK-795 §4.2: refuse to enable simulation while a real boiler is on the
      // bus — sim is a boiler-absent bench mode, not a co-existence mode.
      if (EVALBOOLEAN(val) && satBoilerHardwarePresent()) {
        sendApiError(409, F("simulation unavailable: boiler hardware detected"));
        return;
      }
      updateSetting("SATsimulation", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("ble_enable")) == 0) {
      updateSetting("SATbleenable", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("bleriskack")) == 0) {
      updateSetting("SATbleriskack", val); settingKey = "SATbleriskack"; handled = true;   // REST only: not in the MQTT table
    } else if (strcasecmp_P(settingName, PSTR("ble_failover")) == 0) {
      updateSetting("SATblefailover", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("ble_mac")) == 0) {
      updateSetting("SATblemac", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("ble_interval")) == 0) {
      updateSetting("SATbleinterval", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_sync")) == 0) {
      updateSetting("SATpresetsync", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_sync_topic")) == 0) {
      updateSetting("SATpresetsynctopic", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("multi_area")) == 0) {
      updateSetting("SATmultiarea", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("multi_area_count")) == 0) {
      updateSetting("SATmultiareacount", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("heating_curve_coeff")) == 0) {
      updateSetting("SATcoefficient", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("mod_sup_delay")) == 0) {
      updateSetting("SATmodsupdelay", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("mod_sup_offset")) == 0) {
      updateSetting("SATmodsupoffset", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("boiler_capacity")) == 0) {
      updateSetting("SATboilercapacity", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("dhw_capacity")) == 0) {
      updateSetting("SATdhwcapacity", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("boiler_min_power")) == 0) {
      updateSetting("SATboilerminpower", val); handled = true;   // TASK-3730
    } else if (strcasecmp_P(settingName, PSTR("target_temp_step")) == 0) {
      updateSetting("SATtempstep", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("min_pressure")) == 0) {
      updateSetting("SATminpressure", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("max_pressure")) == 0) {
      updateSetting("SATmaxpressure", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("max_pressure_drop")) == 0) {
      updateSetting("SATmaxpressdrop", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_comfort")) == 0) {
      updateSetting("SATpresetcomfort", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_eco")) == 0) {
      updateSetting("SATpreseteco", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_away")) == 0) {
      updateSetting("SATpresetaway", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_sleep")) == 0) {
      updateSetting("SATpresetsleep", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_activity")) == 0) {
      updateSetting("SATpresetactivity", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("preset_home")) == 0) {
      updateSetting("SATpresethome", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("solar_gain")) == 0) {
      updateSetting("SATsolargain", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("window_detection")) == 0) {
      updateSetting("SATwindowdetect", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("sensor_max_age")) == 0) {
      updateSetting("SATsensormaxage", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("pv_surplus_max_age")) == 0) {   // TASK-3771
      updateSetting("SATpvsurplusmaxage", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("error_monitoring")) == 0) {
      updateSetting("SATerrormon", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("cycles_per_hour")) == 0) {
      updateSetting("SATcyclesperhour", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("after_stop")) == 0) {   // TASK-3738
      updateSetting("SATafterstop", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("valve_offset")) == 0) {
      updateSetting("SATvalveoffset", val); handled = true;
    } else if (strcasecmp_P(settingName, PSTR("solar_freeze_integral")) == 0) {
      updateSetting("SATsolarfreezeint", val); handled = true;
    }
    if (!handled) {
      sendApiError(404, F("Unknown setting name"));
      return;
    }
    sendStoredSatSetting(settingName, settingKey);
  }
  // --- TASK-586: Heating curve calibration markers ---
  // GET  /api/v2/sat/markers           — return all markers as JSON array
  // POST /api/v2/sat/markers           — add marker; body: {"outside_temp":5.0,"flow_temp":55.0,"label":"optional"}
  // DELETE /api/v2/sat/markers/<id>    — delete marker by integer id
  else if (strcasecmp_P(sub, PSTR("markers")) == 0) {
    // TASK-1911: served from the RAM copy (// --- satMarkers block above); the loop task writes the file.
    if (method != HTTP_GET && method != HTTP_POST && method != HTTP_DELETE) {
      sendApiMethodNotAllowed(F("GET, POST, DELETE"));
      return;
    }
    float ot = 0.0f, ft = 0.0f;
    char lblBuf[32] = {0};
    int delId = 0;
    if (method == HTTP_POST) {
      // Parse outside_temp, flow_temp, optional label from JSON body
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      const char* body = bodyCompat();
      char otBuf[10], ftBuf[10];
      otBuf[0] = 0; ftBuf[0] = 0;
      extractJsonField(body, F("outside_temp"), otBuf, sizeof(otBuf));
      extractJsonField(body, F("flow_temp"),    ftBuf, sizeof(ftBuf));
      extractJsonField(body, F("label"),        lblBuf, sizeof(lblBuf));
      ot = atof(otBuf);
      ft = atof(ftBuf);
      if (otBuf[0] == 0 || ftBuf[0] == 0 ||
          ot < -15.0f || ot > 25.0f || ft < 10.0f || ft > 90.0f) {
        sendApiError(400, F("outside_temp (-15..25) and flow_temp (10..90) required"));
        return;
      }
      // quotes, backslashes and braces would break the stored JSON or the object scan
      for (char* lp = lblBuf; *lp; lp++) { if (*lp == '"' || *lp == '\\' || *lp == '{' || *lp == '}') *lp = '_'; }
    } else if (method == HTTP_DELETE) {
      // DELETE /api/v2/sat/markers/<id>
      if (wc < 6) { sendApiError(400, F("Missing marker id in path")); return; }
      delId = atoi(words[5]);
      if (delId <= 0) { sendApiError(400, F("Invalid marker id")); return; }
    }
    if (!satMarkersLock(100)) { sendApiError(503, F("Markers busy, retry")); return; }
    if (method == HTTP_GET) {
      webPushHeader(F("Cache-Control"), F("no-cache"));
      webSend(200, F("application/json"), satMarkersJsonLocked());   // webSend copies the body before the unlock
    } else if (method == HTTP_POST) {
      int mcount = 0, maxId = 0;
      satMarkersScanLocked(mcount, maxId);
      const int newId = maxId + 1;
      char entry[192];
      snprintf_P(entry, sizeof(entry),
        PSTR("{\"id\":%d,\"outside_temp\":%.1f,\"flow_temp\":%.1f,\"added\":%lu,\"label\":\"%s\"}"),
        newId, ot, ft, (unsigned long)time(nullptr), lblBuf);
      const int r = satMarkersAppendLocked(entry, mcount);
      if (r == 1)      sendApiError(409, F("Maximum markers (20) reached; delete one first"));
      else if (r != 0) sendApiError(500, F("Cannot store marker"));
      else {
        char resp[64];
        snprintf_P(resp, sizeof(resp), PSTR("{\"status\":\"ok\",\"id\":%d}"), newId);
        webSend(201, F("application/json"), resp);
      }
    } else {
      if (satMarkersDeleteLocked(delId)) webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
      else                               sendApiError(404, F("Marker id not found"));
    }
    satMarkersUnlock();
  }
  // --- TASK-587: DS18B20 sensor-to-SAT-area mapping ---
  // GET   /api/v2/sat/sensor-areas         — return all 4 area mappings as JSON
  // PATCH /api/v2/sat/sensor-areas         — body: {"area":0,"sensor":"AABBCCDD11223344"} (empty sensor clears)
  else if (strcasecmp_P(sub, PSTR("sensor-areas")) == 0) {
    if (method == HTTP_GET) {
      webPushHeader(F("Cache-Control"), F("no-cache"));
      char resp[256];
      snprintf_P(resp, sizeof(resp),
        PSTR("{\"areas\":["
             "{\"index\":0,\"sensor\":\"%s\"},"
             "{\"index\":1,\"sensor\":\"%s\"},"
             "{\"index\":2,\"sensor\":\"%s\"},"
             "{\"index\":3,\"sensor\":\"%s\"}"
             "]}"),
        settings.sat.sSensorArea[0],
        settings.sat.sSensorArea[1],
        settings.sat.sSensorArea[2],
        settings.sat.sSensorArea[3]);
      webSend(200, F("application/json"), resp);
    }
    else if (method == HTTP_PATCH || method == HTTP_POST || method == HTTP_PUT) {
      if (!hasArgCompat(F("plain"))) { sendApiError(400, F("Missing JSON body")); return; }
      const char* body = bodyCompat();
      char areaBuf[4], sensorBuf[18];
      areaBuf[0] = '\0'; sensorBuf[0] = '\0';
      extractJsonField(body, F("area"),   areaBuf,   sizeof(areaBuf));
      // 'sensor' is a required member of this body ("" is how a client clears a
      // mapping, and an empty JSON string still extracts as true). Checking the
      // return keeps an over-long address a 400 instead of being read as a
      // clear now that an unfitting value no longer lands truncated.
      if (!extractJsonField(body, F("sensor"), sensorBuf, sizeof(sensorBuf))) {
        sendApiError(400, F("Missing or oversized 'sensor' field")); return;
      }
      if (areaBuf[0] == '\0') { sendApiError(400, F("Missing 'area' field (0-3)")); return; }
      int areaIdx = atoi(areaBuf);
      if (areaIdx < 0 || areaIdx >= 4) { sendApiError(400, F("'area' must be 0-3")); return; }
      // Validate sensor: empty (clear), a Dallas address (16 hex chars) or a BLE
      // MAC ("AA:BB:CC:DD:EE:FF"). The two shapes are unambiguous by length, so the
      // stored value alone says which source owns the area (TASK-1153).
      size_t slen = strlen(sensorBuf);
      if (slen != 0 && slen != 16 && slen != 17) {
        sendApiError(400, F("'sensor' must be a 16-hex Dallas address, a 17-char BLE MAC, or empty"));
        return;
      }
      if (slen == 16) {
        for (size_t ci = 0; ci < 16; ci++) {
          if (!isxdigit((unsigned char)sensorBuf[ci])) {
            sendApiError(400, F("'sensor' must be 16 hex chars"));
            return;
          }
        }
        for (size_t ci = 0; ci < 16; ci++) sensorBuf[ci] = toupper((unsigned char)sensorBuf[ci]);
      }
      else if (slen == 17) {
        for (size_t ci = 0; ci < 17; ci++) {
          const bool wantColon = ((ci % 3) == 2);
          if (wantColon) {
            if (sensorBuf[ci] != ':') { sendApiError(400, F("'sensor' MAC must be AA:BB:CC:DD:EE:FF")); return; }
          } else if (!isxdigit((unsigned char)sensorBuf[ci])) {
            sendApiError(400, F("'sensor' MAC must be AA:BB:CC:DD:EE:FF"));
            return;
          }
        }
        for (size_t ci = 0; ci < 17; ci++) sensorBuf[ci] = toupper((unsigned char)sensorBuf[ci]);
      }
      char settingKey[16];
      snprintf_P(settingKey, sizeof(settingKey), PSTR("SATsensorarea%d"), areaIdx);
      updateSetting(settingKey, sensorBuf);
      webSend(200, F("application/json"), F("{\"status\":\"ok\"}"));
    }
    else {
      sendApiMethodNotAllowed(F("GET, PATCH, POST, PUT"));
    }
  }
  else {
    sendApiNotFound(originalURI);
  }
}

// TASK-361: stringify VerifyOutcome for telemetry (REST + devinfo).
// Returns a PROGMEM short label matching the enum values in OTGW-firmware.h.
static const __FlashStringHelper* verifyOutcomeLabel(VerifyOutcome o) {
  switch (o) {
    case VerifyOutcome::CLEAN:              return F("clean");
    case VerifyOutcome::MISSING:            return F("missing");
    case VerifyOutcome::ABORTED_HEAP:       return F("aborted_heap");
    case VerifyOutcome::ABORTED_DISCONNECT: return F("aborted_disconnect");
    case VerifyOutcome::UNKNOWN:
    default:                                return F("unknown");
  }
}

//===[ /api/v2/discovery — MQTT auto-discovery verification/republish (ADR-062 / TASK-349) ]===
static void handleDiscovery(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  // GET /api/v2/discovery — status dump
  if (wc == 4 || (wc == 5 && words[4][0] == '\0')) {
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    char msg[512];
    snprintf_P(msg, sizeof(msg),
      PSTR("{\"verification\":{\"active\":%s,\"last_epoch\":%lu,\"last_missing\":%u,\"last_orphan\":%u,\"last_outcome\":\"%S\"},"
           "\"counters\":{\"published_topics\":%lu,\"pending_ids\":%u,\"verify_runs\":%lu,\"republish_triggered\":%lu},"
           "\"cleanup\":{\"active\":%s,\"done\":%s,\"ids\":%u,\"topics\":%u},"
           "\"settings\":{\"auto_verify\":%s}}"),
      isDiscoveryVerificationActive() ? "true" : "false",
      (unsigned long)state.discovery.iLastVerifyEpoch,
      (unsigned)state.discovery.iLastMissingCount,
      (unsigned)state.discovery.iLastOrphanCount,
      (PGM_P)verifyOutcomeLabel(state.discovery.eLastOutcome),
      (unsigned long)state.discovery.iPublishedTopicCount,
      (unsigned)countPendingDiscoveryIds(),
      (unsigned long)state.discovery.iVerifyRunCount,
      (unsigned long)state.discovery.iRepublishTriggeredCount,
      isOrphanDiscoveryCleanupActive() ? "true" : "false",   // TASK-3582
      orphanCleanupDoneCached() ? "true" : "false",   // TASK-3612: RAM, no LittleFS on async_tcp
      (unsigned)orphanCleanupRemovedIds(),
      (unsigned)orphanCleanupRemovedTopics(),
      settings.mqtt.bDiscoveryAutoVerify ? "true" : "false");
    sendCorsOriginHeader();
    webSend(200, F("application/json"), msg);
    return;
  }

  // POST /api/v2/discovery/verify — start verification window
  if (wc > 4 && strcmp_P(words[4], PSTR("verify")) == 0) {
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!state.mqtt.bConnected) { sendApiError(503, F("MQTT not connected")); return; }
    if (platformFreeHeap() < VERIFICATION_MIN_HEAP_START) { sendApiBusy(F("Heap too low for verify")); return; }
    if (isDiscoveryVerificationActive()) { sendApiError(409, F("Verification already active")); return; }
    if (countPendingDiscoveryIds() > 0) { sendApiError(409, F("Discovery drip in progress")); return; }
    if (!startDiscoveryVerification()) { sendApiError(503, F("Verification start refused (see telnet log)")); return; }
    char msg[128];
    snprintf_P(msg, sizeof(msg),
      PSTR("{\"status\":\"verification_started\",\"expected\":%lu,\"window_ms\":15000}"),
      (unsigned long)state.discovery.iPublishedTopicCount);
    sendCorsOriginHeader();
    webSend(202, F("application/json"), msg);
    return;
  }

  // POST /api/v2/discovery/cleanup: TASK-3582 (1.x TASK-3577): remove the retained configs of OT IDs
  // never seen on this bus (zero-byte retained, one OT ID per drip tick). Also runs once by itself.
  if (wc > 4 && strcmp_P(words[4], PSTR("cleanup")) == 0) {
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!state.mqtt.bConnected) { sendApiError(503, F("MQTT not connected")); return; }
    if (isOrphanDiscoveryCleanupActive()) { sendApiError(409, F("Cleanup already active")); return; }
    if (!startOrphanDiscoveryCleanup(true)) { sendApiError(503, F("Cleanup start refused")); return; }
    sendCorsOriginHeader();
    webSend(202, F("application/json"), F("{\"status\":\"cleanup_started\"}"));
    return;
  }

  // POST /api/v2/discovery/republish — force full re-announce
  if (wc > 4 && strcmp_P(words[4], PSTR("republish")) == 0) {
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!state.mqtt.bConnected) { sendApiError(503, F("MQTT not connected")); return; }

    // TASK-356 (CWE-770): 60 s cooldown between successful republish invocations.
    // Rationale: rapid-fire POSTs keep countPendingDiscoveryIds > 0 permanently,
    // which blocks startDiscoveryVerification() (precondition at MQTTstuff.ino).
    // A post-auth LAN actor could otherwise DoS the verify endpoint. 60 s gives
    // the drip publisher time to drain pending IDs so verify becomes reachable
    // again. Timer is a function-local static so no new globals leak out.
    static unsigned long lastRepublishMs = 0;
    constexpr unsigned long REPUBLISH_COOLDOWN_MS = 60000UL;
    if (lastRepublishMs != 0) {
      const unsigned long elapsed = millis() - lastRepublishMs;
      if (elapsed < REPUBLISH_COOLDOWN_MS) {
        const unsigned long remaining = (REPUBLISH_COOLDOWN_MS - elapsed + 999UL) / 1000UL;
        restResponseStatus = 429;
        char jsonBuff[160];
        snprintf_P(jsonBuff, sizeof(jsonBuff),
          PSTR("{\"error\":{\"status\":429,\"message\":\"Republish cooldown active, retry in %lus\"}}"),
          remaining);
        sendCorsOriginHeader();
        webSend(429, F("application/json"), jsonBuff);
        return;
      }
    }

    markAllMQTTConfigPending();
    char msg[96];
    snprintf_P(msg, sizeof(msg),
      PSTR("{\"status\":\"marked_pending\",\"count\":%u}"),
      (unsigned)countPendingDiscoveryIds());
    lastRepublishMs = millis();  // stamp only after work commits
    sendCorsOriginHeader();
    webSend(200, F("application/json"), msg);
    return;
  }

  sendApiNotFound(originalURI);
}

//===[ /api/v2/mqtt — force OT-value republish (TASK-936, ported from 1.x v1.6.0 handleMqtt) ]===
// Distinct from /api/v2/discovery/republish: that re-announces HA *discovery configs*;
// this resets OT publish eligibility so the next observed OT values publish as first-seen
// again. The reset itself is queued for loop() (queueMQTTRepublishAll, OTGW-Core.ino),
// which owns the publish state; this handler runs on async_tcp (TASK-1176). Use case:
// force a full OT-value republish after a broker wipe, without re-announcing discovery.
static void handleMqtt(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI) {
  // POST /api/v2/mqtt/republish — reset publish eligibility, re-emit observed OT values
  if (wc > 4 && strcmp_P(words[4], PSTR("republish")) == 0) {
    if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
    if (!state.mqtt.bConnected) { sendApiError(503, F("MQTT not connected")); return; }

    // CWE-770 rate-limit, mirroring the discovery/republish cooldown: a rapid-fire
    // POST loop would keep forcing status-frame republishes on every OT cycle. 60 s
    // is ample for a legitimate post-broker-wipe refresh. Function-local static, no
    // new global leaks out.
    static unsigned long lastMqttRepublishMs = 0;
    constexpr unsigned long MQTT_REPUBLISH_COOLDOWN_MS = 60000UL;
    if (lastMqttRepublishMs != 0) {
      const unsigned long elapsed = millis() - lastMqttRepublishMs;
      if (elapsed < MQTT_REPUBLISH_COOLDOWN_MS) {
        const unsigned long remaining = (MQTT_REPUBLISH_COOLDOWN_MS - elapsed + 999UL) / 1000UL;
        restResponseStatus = 429;
        char jsonBuff[160];
        snprintf_P(jsonBuff, sizeof(jsonBuff),
          PSTR("{\"error\":{\"status\":429,\"message\":\"Republish cooldown active, retry in %lus\"}}"),
          remaining);
        sendCorsOriginHeader();
        webSend(429, F("application/json"), jsonBuff);
        return;
      }
    }

    queueMQTTRepublishAll();
    lastMqttRepublishMs = millis();  // stamp once the request is queued
    sendCorsOriginHeader();
    webSend(200, F("application/json"), F("{\"status\":\"republish_requested\"}"));
    return;
  }

  sendApiNotFound(originalURI);
}

// TASK-1296: GET /api/v2/graph/history. Loaded once when the Monitor graph tab
// opens, so it is not in kApiRateLimitRoutes.
static void handleGraph(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)
{
  (void)originalURI;
  if (wc > 4 && strcmp_P(words[4], PSTR("history")) == 0) {
    if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
    sendCorsOriginHeader();
    sendGraphHistory();
    return;
  }
  sendApiError(404, F("Unknown graph resource"));
}

// TASK-1666: /api/v2/diag/recording[/status|/start|/stop]; TASK-2984 (ADR-268): served from the remote telemetry
// recorder's local ring, and 404 on a build without that recorder (the capture tool skips it). The download and the
// status are open (Robert 2026-11-05); start and stop are POST/PUT, so the central mutating-method
// auth check above already covers them. The download is not in kApiRateLimitRoutes: it is pulled
// by a host script every few minutes, one at a time, and holds one REST slot until it ends.
void sendDiagRecordingDownload();
void sendDiagRecordingStatus();
void sendDiagRecordingControl(bool start);
static void handleDiag(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)
{
#if HAS_REMOTE_TELEMETRY
  if (wc > 4 && strcasecmp_P(words[4], PSTR("recording")) == 0) {
    if (wc == 5) {
      if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
      sendDiagRecordingDownload();
      return;
    }
    if (wc == 6 && strcasecmp_P(words[5], PSTR("status")) == 0) {
      if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
      sendDiagRecordingStatus();
      return;
    }
    if (wc == 6 && (strcasecmp_P(words[5], PSTR("start")) == 0 || strcasecmp_P(words[5], PSTR("stop")) == 0)) {
      if (method != HTTP_POST && method != HTTP_PUT) { sendApiMethodNotAllowed(F("POST, PUT")); return; }
      sendDiagRecordingControl(strcasecmp_P(words[5], PSTR("start")) == 0);
      return;
    }
  }
#else
  (void)words; (void)wc; (void)method;
#endif
  sendApiNotFound(originalURI);
}

static void debugFormatLocalIp(char* buf, size_t bufSize)
{
  IPAddress ip = WiFi.localIP();
  snprintf_P(buf, bufSize, PSTR("%u.%u.%u.%u"), ip[0], ip[1], ip[2], ip[3]);
}

// TASK-883: per-response snapshot for the chunked /v2/debug dump. Same
// DETERMINISM CONTRACT as DeviceInfoSnap (jsonChunked.h): the closure re-runs per
// TCP window, so every AUTONOMOUS value (heap, uptime, RSSI, all state.* the
// OT/MQTT/SAT tasks mutate, and the float SAT telemetry whose text width varies
// wildly) is frozen ONCE here, and so are the settings the firmware changes by
// itself. The other settings.* and the build constants stay live.
struct DebugDumpSnap {
  OTGWState st;                       // frozen copy of every state.* the emit reads
  uint32_t  heapFree;
  uint32_t  heapFragPct;
  uint32_t  heapMinFree;
  uint32_t  heapMaxAlloc;
  uint32_t  nowMs;                    // TASK-1910: millis() once, so a time-based class cannot change between window passes
  bool      wifiConnected;
  int32_t   rssi;
  float     roomTemp;
  float     outsideTemp;
  char      ip[16];
  char      ssid[33];
  char      hwMode[16];
  char      netMode[16];
  char      boilerStatus[20];
  char      manufacturer[12];
  // SAT settings that change without a user: thermostat, MQTT, MsgID 15 of the boiler, self-tune
  bool      satEnabled     = settings.sat.bEnabled;
  bool      satSimulation  = settings.sat.bSimulation;
  float     targetTemp     = settings.sat.fTargetTemp;
  float     curveCoeff     = settings.sat.fHeatingCurveCoeff;
  float     boilerCapacity = settings.sat.fBoilerCapacity;
  float     boilerMinPower = settings.sat.fBoilerMinPower;
  uint32_t  heatingMode    = settings.sat.iHeatingMode;
};

#if defined(_VERSION_PRERELEASE)
#include <esp_heap_caps.h>
#include <cbuf.h>
// TASK-3104 parts A to C, prerelease builds only (restGateDiag.h has the pure helpers and the host tests).
// Called from restSlotRelease() (the disconnect callback): the end of the life of a request. The sample is only taken for a request that
// ran alone from its admission to here; the IDF heap monitor is global, so it is stopped here in every case.
static void restGateReleaseNote()
{
  if (!g_restMonitorOn) { g_restPendingRow = -1; return; }
  const uint32_t minFree = platformHeapWindowMin();   // window minimum of OUR window (g_restMonitorOn = we opened it)
  platformHeapWindowStop();                           // the shim keeps the since-boot minimum for hd_min_free_heap
  g_restMonitorOn = false;
  if (g_restAlone && restInFlight == 0 && g_restPendingRow >= 0) {
    const uint32_t rmax = (g_restAdmFree > minFree) ? (g_restAdmFree - minFree) : 0;
    if (g_restRows) restRowRecordSample(g_restRows[(uint8_t)g_restPendingRow], rmax, (uint32_t)(millis() - g_restAdmMs));
    g_restRmaxN1Last = restClamp16(rmax);
  }
  g_restPendingRow = -1;
  g_restAlone = false;
}

// Why a request was refused (counted per reason; the telnet line and /api/v2/debug/restgate show them).
static void restGateCountRefusal()
{
  RestGateReason why = RGR_CAP;
  const uint32_t mb = platformMaxFreeBlock();
  if (g_restKnobs.rule == 1) {
    const RestGateReason v = restRuleVerdict(mb, platformFreeHeap(), g_restKnobs.rmax);
    if (v != RGR_NONE) why = v;
  } else if (mb < 16000) {
    why = RGR_FLOOR;
  }
  g_restRefused[why]++;
}

// Called after a request was admitted: it runs "alone" when it is the only REST request in flight and no file stream runs. The free
// heap at admission is the base of the Rmax sample (admission minus the lowest free heap seen until the handler returned).
static void restGateAdmitNote()
{
  g_restPendingRow = -1;
  if (restInFlight == 1 && webFileInFlight == 0) {
    g_restAlone = true;
    g_restAdmFree = platformFreeHeap();   // ADR-300: the admission free value through the platform shim, as in restEffectiveInflightCap()
    g_restAdmMs = millis();
    if (g_restMonitorOn) { platformHeapWindowStop(); g_restMonitorOn = false; }         // a window of ours left open: close it first
    // Same pattern as MQTTstuff.ino (sSatTraceOwnWindow): open the shared window only when nobody else has one open.
    g_restMonitorOn = !platformHeapWindowActive() && platformHeapWindowStart();
    if (!g_restMonitorOn) g_restAlone = false;                                           // no sample for this request
  } else {
    g_restAlone = false;
  }
}

// Called when the routed handler returned: the handler duration counts; the Rmax and life sample waits for the slot release.
static void restGateDone(const char words[][API_WORD_LEN], uint8_t wc, uint32_t durMs)
{
  if (!g_restRows) { if (g_restAlone) g_restPendingRow = 0; return; }   // no table: still take the sample for rmax_n1_last
  const uint8_t idx = restRowFor(g_restRows, (wc > 3) ? words[3] : "", (wc > 4) ? words[4] : "");
  restRowRecordHandler(g_restRows[idx], durMs);
  if (g_restAlone) g_restPendingRow = (int8_t)idx;   // the sample is taken at the slot release
}

static uint32_t restGatePsramFree() { return (uint32_t)heap_caps_get_free_size(MALLOC_CAP_SPIRAM); }

// One telnet line per second while "restlog" = 1 (off at boot). The sweep reads this line, never a REST request: a REST request
// competes for the cap it measures. The sequence number lets the analysis count lines the telnet link dropped.
void restGateLogTick()
{
  if (g_restKnobs.log != 1) return;
  static uint32_t lastMs = 0;
  const uint32_t now = millis();
  if (lastMs != 0 && (uint32_t)(now - lastMs) < 1000) return;
  lastMs = now ? now : 1;
  const uint32_t fh = platformFreeHeap();
  DebugTf(PSTR("[restgate] seq=%lu cap_eff=%u inflight=%u freeheap=%lu maxblock=%lu psram_free=%lu rest503=%lu webconn503=%lu rule=%u restcap=%u "
               "txcap=%u rmax_cfg=%u gate_floor=%lu gate_block=%lu gate_free=%lu gate_cap=%lu gate_tx=%lu gate_lowheap=%lu rmax_n1=%u parse_refused=%lu\r\n"),
          (unsigned long)(++g_restGateSeq), (unsigned)restEffectiveInflightCap(), (unsigned)restInFlight, (unsigned long)fh,
          (unsigned long)platformMaxFreeBlock(), (unsigned long)restGatePsramFree(),
          (unsigned long)state.heapdiag.iRest503Count, (unsigned long)state.heapdiag.iWebConn503Count,
          (unsigned)g_restKnobs.rule, (unsigned)state.debug.iRestCap, (unsigned)g_restKnobs.txcap, (unsigned)g_restKnobs.rmax,
          (unsigned long)g_restRefused[RGR_FLOOR], (unsigned long)g_restRefused[RGR_BLOCK], (unsigned long)g_restRefused[RGR_FREE],
          (unsigned long)g_restRefused[RGR_CAP], (unsigned long)g_restRefused[RGR_TX], (unsigned long)g_restRefused[RGR_LOWHEAP], (unsigned)g_restRmaxN1Last,
          (unsigned long)otgw_asyncws_parse_refused);
}

// GET /api/v2/debug/restgate: the same numbers plus the per-endpoint table. For idle checks only, never during a load arm.
// The table only exists after the first GET (TASK-3755): that answer has no rows, and counting starts there. A
// bench that needs the rows asks once before its load.
static void handleDebugRestGate(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method)
{
  (void)words; (void)wc;
  if (!checkHttpAuth()) return;
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (!g_restRows) g_restRows = (RestGateRow*)calloc(REST_ROWS, sizeof(RestGateRow));
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.beginObject(F("restgate"));
    je.field(F("cap_eff"), (uint32_t)restEffectiveInflightCap());
    je.field(F("inflight"), (uint32_t)restInFlight);
    je.field(F("webfiles"), (uint32_t)webFileInFlight);                  // TASK-3235: 0 at rest, or a place for a page file is lost
    je.field(F("freeheap"), (uint32_t)platformFreeHeap());
    je.field(F("maxblock"), (uint32_t)platformMaxFreeBlock());
    je.field(F("boot_blk_prewifi"), state.heapdiag.iBootBlkPreWifi);     // TASK-3652: readable on a boot where device/info is 503
    je.field(F("boot_blk_setupend"), state.heapdiag.iBootBlkSetupEnd);
    je.field(F("psram_free"), restGatePsramFree());
    je.field(F("dram_free"), platformFreeDram());                        // without RTC RAM, diagnostics only
    je.field(F("dram_maxblk"), platformMaxFreeDramBlock());
    je.field(F("rest503"), (uint32_t)state.heapdiag.iRest503Count);
    je.field(F("webconn503"), (uint32_t)state.heapdiag.iWebConn503Count);
    je.field(F("restrule"), (uint32_t)g_restKnobs.rule);
    je.field(F("restcap"), (uint32_t)state.debug.iRestCap);
    je.field(F("txcap"), (uint32_t)g_restKnobs.txcap);
    je.field(F("restrmax"), (uint32_t)g_restKnobs.rmax);
    je.field(F("gate_floor"), g_restRefused[RGR_FLOOR]);
    je.field(F("gate_block"), g_restRefused[RGR_BLOCK]);
    je.field(F("gate_free"), g_restRefused[RGR_FREE]);
    je.field(F("gate_cap"), g_restRefused[RGR_CAP]);
    je.field(F("gate_tx"), g_restRefused[RGR_TX]);
    je.field(F("gate_lowheap"), g_restRefused[RGR_LOWHEAP]);
    je.field(F("rmax_n1_last"), (uint32_t)g_restRmaxN1Last);
    je.field(F("parse_refused"), (uint32_t)otgw_asyncws_parse_refused);
    je.beginArray(F("rows"));
    for (uint8_t i = 0; g_restRows && i < REST_ROWS; i++) {
      const RestGateRow& r = g_restRows[i];
      if (r.name[0] == '\0') continue;
      je.beginObject();
      je.field(F("name"), r.name);
      je.field(F("n"), (uint32_t)r.n);
      je.field(F("rmax_n1_samples"), (uint32_t)r.rn);
      je.field(F("rmax_n1_max"), (uint32_t)r.rmaxMax);
      je.field(F("dur_max_ms"), (uint32_t)r.durMax);
      je.field(F("life_max_ms"), (uint32_t)r.lifeMax);
      je.endObject();
    }
    je.endArray();
    je.endObject();
    je.endObject();
  }
  restFinalize();
}

// POST /api/v2/debug/cbufprobe: once, no load: where does a 8192 B cbuf come from, the internal heap or PSRAM? Free internal heap and
// free PSRAM before the allocation, with it held, and after the free.
static void handleDebugCbufProbe(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method)
{
  (void)words; (void)wc;
  if (!checkHttpAuth()) return;
  if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
  const uint32_t i0 = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), p0 = restGatePsramFree();
  cbuf* c = new (std::nothrow) cbuf(8192);
  const bool ok = (c != nullptr) && (c->size() >= 8192);
  const uint32_t i1 = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), p1 = restGatePsramFree();
  delete c;
  const uint32_t i2 = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), p2 = restGatePsramFree();
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.beginObject(F("cbufprobe"));
    je.field(F("size"), (uint32_t)8192);
    je.field(F("allocated"), ok);
    je.field(F("internal_before"), i0);
    je.field(F("internal_held"), i1);
    je.field(F("internal_after"), i2);
    je.field(F("psram_before"), p0);
    je.field(F("psram_held"), p1);
    je.field(F("psram_after"), p2);
    je.endObject();
    je.endObject();
  }
  restFinalize();
}

// TASK-3429: POST /api/v2/debug/psramhold, prerelease builds only. Holds memory so the bench can force the TLS allocator into its
// refusal path (TASK-3001 AC3): ?leave=N holds PSRAM until at most N bytes stay free, ?leave=N&caps=internal does the same for
// internal RAM (floor 18432 B, one block of 16384 B stays free), ?release=1 frees both pools. A reboot frees them too. No timer.
// Held blocks form a singly linked list through the blocks themselves, so the bookkeeping needs no heap.
// TASK-3429 hold core begin (the host test cuts this region out and compiles it as it is)
struct RestHoldPool { void* head; uint32_t blocks; uint32_t bytes; };
static RestHoldPool g_holdPsram = { nullptr, 0, 0 };
static RestHoldPool g_holdInt   = { nullptr, 0, 0 };
static const uint32_t REST_HOLD_PSRAM_MIN_LEAVE = 1024;    // PSRAM that stays for other users while held
static const uint32_t REST_HOLD_INT_FLOOR       = 18432;   // ADR-030 critical 3072 + REST_RMAX 14336 + 1024: one request fits while held
static const uint32_t REST_HOLD_INT_RESERVE     = 16384;   // internal block that stays free: below 4096 REST answers nothing (REST_BUSY_MIN_MAXBLOCK)
static const uint32_t REST_HOLD_SLACK           = 32;      // allocator header allowance: free ends in [leave, leave + 2 * slack + header]
enum RestHoldResult { REST_HOLD_OK = 0, REST_HOLD_LEAVE_TOO_LOW = 1, REST_HOLD_NO_RESERVE = 2 };
// The functions below take a pool INDEX and return a plain integer, not RestHoldPool& or RestHoldResult: the Arduino .ino prototype
// generator hoists a declaration of every function above the type definitions (see rateLimitTryAdmit), so a user type in a signature
// breaks the build. Pool 0 is PSRAM, pool 1 is internal RAM.
#define REST_HOLD_POOL(which) ((which) ? g_holdInt : g_holdPsram)

static inline uint32_t restHoldCaps(bool internal)
{
  return internal ? (uint32_t)(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT) : (uint32_t)(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
}

// Allocates the largest block that still leaves 'target' free (halves the chunk when the allocator refuses), until free is at most
// target + slack. The first bytes of each block hold the link.
static void restHoldFillTo(uint8_t which, uint32_t caps, uint32_t target)
{
  RestHoldPool& pool = REST_HOLD_POOL(which);
  for (uint16_t guard = 0; guard < 4096; guard++) {
    const uint32_t freeNow = (uint32_t)heap_caps_get_free_size(caps);
    if (freeNow <= target + 2 * REST_HOLD_SLACK) return;
    uint32_t chunk = freeNow - target - REST_HOLD_SLACK;
    const uint32_t big = (uint32_t)heap_caps_get_largest_free_block(caps);
    if (chunk > big) chunk = big;
    void* b = nullptr;
    while (chunk >= 64 && (b = heap_caps_malloc(chunk, caps)) == nullptr) chunk /= 2;
    if (!b) return;
    *(void**)b = pool.head;
    pool.head = b; pool.blocks++; pool.bytes += chunk;
  }
}

static uint8_t restHoldFill(bool internal, uint32_t leave)   // returns a RestHoldResult value
{
  const uint32_t caps = restHoldCaps(internal);
  const uint8_t which = internal ? 1 : 0;
  if (leave < (internal ? REST_HOLD_INT_FLOOR : REST_HOLD_PSRAM_MIN_LEAVE)) return REST_HOLD_LEAVE_TOO_LOW;
  if ((uint32_t)heap_caps_get_free_size(caps) <= leave) return REST_HOLD_OK;     // nothing to hold
  if (!internal) { restHoldFillTo(which, caps, leave); return REST_HOLD_OK; }
  if ((uint32_t)heap_caps_get_largest_free_block(caps) < REST_HOLD_INT_RESERVE) return REST_HOLD_NO_RESERVE;
  void* reserve = heap_caps_malloc(REST_HOLD_INT_RESERVE, caps);                  // taken first: freed last, so it coalesces
  if (!reserve) return REST_HOLD_NO_RESERVE;
  restHoldFillTo(which, caps, leave - REST_HOLD_INT_RESERVE);
  heap_caps_free(reserve);
  return REST_HOLD_OK;
}

static void restHoldRelease(uint8_t which)
{
  RestHoldPool& pool = REST_HOLD_POOL(which);
  while (pool.head) { void* next = *(void**)pool.head; heap_caps_free(pool.head); pool.head = next; }
  pool.blocks = 0; pool.bytes = 0;
}
// TASK-3429 hold core end

// POST /api/v2/debug/psramhold?leave=N[&caps=internal] or ?release=1. Admin route. The answer stream is opened BEFORE the hold,
// because the answer buffer may want PSRAM and must exist before PSRAM is taken.
static void handleDebugPsramHold(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method)
{
  (void)words; (void)wc;
  if (!checkHttpAuth()) return;
  if (method != HTTP_POST) { sendApiMethodNotAllowed(F("POST")); return; }
  const bool rel = hasArgCompat("release");
  const bool hasLeave = hasArgCompat("leave");
  if (rel == hasLeave) { sendApiError(400, F("Give leave=N or release=1")); return; }
  bool internal = false;
  if (hasArgCompat("caps")) {
    String c = argCompat("caps");
    if (c.equalsIgnoreCase("internal")) internal = true;
    else if (!c.equalsIgnoreCase("psram")) { sendApiError(400, F("caps must be psram or internal")); return; }
  }
  uint32_t leave = 0;
  if (hasLeave) {
    String l = argCompat("leave");
    if (l.length() == 0 || l.length() > 9) { sendApiError(400, F("leave must be a number of bytes")); return; }
    for (uint8_t i = 0; i < l.length(); i++) if (l[i] < '0' || l[i] > '9') { sendApiError(400, F("leave must be a number of bytes")); return; }
    leave = (uint32_t)l.toInt();
  }
  if (hasLeave && leave < (internal ? REST_HOLD_INT_FLOOR : REST_HOLD_PSRAM_MIN_LEAVE)) { sendApiError(400, F("leave is under the floor of this pool")); return; }
  AsyncResponseStream* strm = restBeginStream("application/json");   // owned by the compat layer, sent once by restFinalize()
  const uint32_t caps = restHoldCaps(internal);
  const uint32_t f0 = (uint32_t)heap_caps_get_free_size(caps), m0 = (uint32_t)heap_caps_get_largest_free_block(caps);
  uint8_t res = REST_HOLD_OK;
  if (rel) { restHoldRelease(0); restHoldRelease(1); }
  else res = restHoldFill(internal, leave);
  const uint32_t f1 = (uint32_t)heap_caps_get_free_size(caps), m1 = (uint32_t)heap_caps_get_largest_free_block(caps);
  DebugTf(PSTR("REST: debug psramhold %s leave=%lu held=%lu/%lu res=%u\r\n"), rel ? "release" : (internal ? "hold-internal" : "hold-psram"),
          (unsigned long)leave, (unsigned long)g_holdPsram.blocks, (unsigned long)g_holdInt.blocks, (unsigned)res);
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.beginObject(F("psramhold"));
    je.field(F("action"), rel ? F("release") : F("hold"));
    je.field(F("result"), res == REST_HOLD_OK ? F("ok") : F("no_reserve_block"));   // internal hold only: no free block of 16384 B, nothing held
    je.field(F("caps"), internal ? F("internal") : F("psram"));
    je.field(F("leave"), leave);
    je.field(F("free_before"), f0);
    je.field(F("free_after"), f1);
    je.field(F("maxblk_before"), m0);
    je.field(F("maxblk_after"), m1);
    je.field(F("held_blocks_psram"), g_holdPsram.blocks);
    je.field(F("held_bytes_psram"), g_holdPsram.bytes);
    je.field(F("held_blocks_internal"), g_holdInt.blocks);
    je.field(F("held_bytes_internal"), g_holdInt.bytes);
    je.endObject();
    je.endObject();
  }
  restFinalize();
}
#endif  // _VERSION_PRERELEASE (TASK-3104)

// TASK-1561: /api/v2/debug/flags. GET lists the telnet debug log flags by name; POST sets one explicitly (idempotent),
// body {"name":"sat","value":true} (the POST /api/v2/settings shape) or the path form /api/v2/debug/flags/<name>/<on|off>.
// The names come from the table the telnet keys use (debugFlags.h). Transient state, not saved. Admin route (ADR-056).
static void handleDebugFlags(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method)
{
  if (!checkHttpAuth()) return;
  if (method == HTTP_POST || method == HTTP_PUT) {
    char name[16] = {0};
    char value[8] = {0};
    if (wc > 6) {
      strlcpy(name, words[5], sizeof(name));
      strlcpy(value, words[6], sizeof(value));
    } else {
      const char* body = bodyCompat();
      if (body[0] != '{' || !extractJsonField(body, F("name"), name, sizeof(name))
          || !extractJsonField(body, F("value"), value, sizeof(value))) {
        sendApiError(400, F("Expected {\"name\":\"<flag>\",\"value\":true|false}"));
        return;
      }
    }
    int err = 0;
    bool restCapSet = false;
#if defined(_VERSION_PRERELEASE)
    // TASK-3091: the one integer knob, the REST in-flight cap override (2..8, RAM only, prerelease builds only)
    if (debugFlagIEq(name, "restcap")) {
      const uint8_t n = debugRestCapParse(value);
      if (n == 0) { sendApiError(400, F("restcap must be a number from 2 to 8")); return; }
      state.debug.iRestCap = n;
      restCapSet = true;
      DebugTf(PSTR("REST: debug restcap = %u\r\n"), (unsigned)n);
    }
    // TASK-3104 parts A and B: restrule, restlog, restrmax, txcap (restGateDiag.h), RAM only
    if (!restCapSet) {
      const int k = restKnobSet(g_restKnobs, name, value);
      if (k < 0) { sendApiError(400, F("Value out of range (restrule 0|1, restlog 0|1, restrmax 4096..20480, txcap 4..10, restcut 0..20000)")); return; }
      if (k > 0) { restCapSet = true; DebugTf(PSTR("REST: debug %s = %s\r\n"), name, value); }
    }
#endif
    if (!restCapSet) {
      if (debugFlagSet(state.debug, name, value, &err) == nullptr) {
        if (err == 1) sendApiError(400, F("Unknown debug flag name"));
        else          sendApiError(400, F("Value must be true or false"));
        return;
      }
      DebugTf(PSTR("REST: debug flag %s = %s\r\n"), name, CBOOLEAN(debugFlagParseBool(value) == 1));
    }
  } else if (method != HTTP_GET) {
    sendApiMethodNotAllowed(F("GET, POST, PUT"));
    return;
  }
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.beginObject(F("flags"));
    for (size_t i = 0; i < kDebugFlagCount; i++) je.field(kDebugFlags[i].name, state.debug.*(kDebugFlags[i].member));
    je.endObject();
#if defined(_VERSION_PRERELEASE)
    je.field(F("restcap"), (uint32_t)state.debug.iRestCap);   // TASK-3091: the REST in-flight cap override, next to the bool flags
    je.field(F("restrule"), (uint32_t)g_restKnobs.rule);       // TASK-3104: the requirement rule, 0 = the shipped rule
    je.field(F("restlog"),  (uint32_t)g_restKnobs.log);        // TASK-3104: the one-line-per-second telnet sampler
    je.field(F("restrmax"), (uint32_t)g_restKnobs.rmax);       // TASK-3104: Rmax the requirement rule assumes
    je.field(F("txcap"),    (uint32_t)g_restKnobs.txcap);      // TASK-3104: the ADR-188 send cap
    je.field(F("restcut"),  (uint32_t)g_restKnobs.cut);        // TASK-3710: the forced cut that is still waiting for an answer, 0 = none
#endif
    je.endObject();
  }
  restFinalize();
}

static void handleDebugDump(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)
{
  (void)originalURI;
  if (wc > 4 && strcasecmp_P(words[4], PSTR("flags")) == 0) { handleDebugFlags(words, wc, method); return; }
#if defined(_VERSION_PRERELEASE)
  if (wc > 4 && strcasecmp_P(words[4], PSTR("restgate")) == 0)  { handleDebugRestGate(words, wc, method); return; }    // TASK-3104
  if (wc > 4 && strcasecmp_P(words[4], PSTR("cbufprobe")) == 0) { handleDebugCbufProbe(words, wc, method); return; }   // TASK-3104
  if (wc > 4 && strcasecmp_P(words[4], PSTR("psramhold")) == 0) { handleDebugPsramHold(words, wc, method); return; }    // TASK-3429
#endif
#if defined(_VERSION_PRERELEASE) && HAS_DIRECT_OT
  if (wc > 4 && strcasecmp_P(words[4], PSTR("ottiming")) == 0)  { handleDebugOtTiming(method); return; }                // TASK-3522
#endif
#if defined(OTGW_HOLD_TRACE)
  if (wc > 4 && strcasecmp_P(words[4], PSTR("othold")) == 0)    { handleDebugOtHold(method); return; }                  // TASK-3920
#endif
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }
  if (!checkHttpAuth()) return;
  // The chunked path allocates only the small fixed snapshot (no whole-response
  // cbuf), but guard the snapshot alloc itself against a fragmented heap (mirrors
  // sendDeviceInfoV2's >=8 KB block guard).
  if (platformMaxFreeBlock() < 8192) { sendApiBusyLowHeap(); return; }

  // Freeze every volatile input ONCE (see DebugDumpSnap above); the closure owns
  // it via shared_ptr so every window re-run reads identical bytes.
  auto snap = std::make_shared<DebugDumpSnap>();
  snap->st           = state;                          // en-bloc freeze of all state.*
  snap->heapFree     = platformFreeHeap();
  snap->heapFragPct  = platformHeapFragmentation();
  snap->heapMinFree  = platformMinFreeHeap();
  snap->heapMaxAlloc = platformMaxFreeBlock();
  snap->nowMs        = millis();
  snap->wifiConnected = (WiFi.status() == WL_CONNECTED);
  snap->rssi         = WiFi.RSSI();
  snap->roomTemp     = satGetRoomTemp();
  snap->outsideTemp  = satGetOutsideTemp();
  debugFormatLocalIp(snap->ip, sizeof(snap->ip));
  strlcpy(snap->ssid, WiFi.SSID().c_str(), sizeof(snap->ssid));
  snprintf_P(snap->hwMode,  sizeof(snap->hwMode),  PSTR("%S"), (PGM_P)hardwareModeName());
  snprintf_P(snap->netMode, sizeof(snap->netMode), PSTR("%S"), (PGM_P)networkModeName());
  satGetBoilerStatusName(snap->boilerStatus, sizeof(snap->boilerStatus));
  satGetManufacturerName(snap->manufacturer, sizeof(snap->manufacturer));

  // DETERMINISM GATE (TASK-883): closure reads ONLY snap->*, settings.* that only
  // a user changes, and build constants. The JSON KEYS are F("state.*"/"runtime.*") literals (not reads). No
  // live state.* value read, heap/RSSI/WiFi/satGet*() — those would shift a field's
  // text width between window passes and corrupt the wire JSON.
  restSendChunked("application/json", [snap](JsonEmit& je) {
    je.beginObject();                 // root {
    je.beginObject(F("debug"));       // "debug":{

    je.field(F("build.version"), _VERSION);
    je.field(F("build.number"), (int32_t)_VERSION_BUILD);
    je.field(F("build.githash"), _VERSION_GITHASH);
    je.field(F("build.date"), _VERSION_DATE);

    je.field(F("runtime.heap_free"), (uint32_t)snap->heapFree);
    je.field(F("runtime.heap_frag_pct"), (uint32_t)snap->heapFragPct);
    je.field(F("runtime.heap_min_free"), (uint32_t)snap->heapMinFree);
    je.field(F("runtime.heap_max_alloc"), (uint32_t)snap->heapMaxAlloc);
    je.field(F("runtime.uptime_sec"), (uint32_t)snap->st.uptime.iSeconds);
    je.field(F("runtime.reboots"), (uint32_t)snap->st.uptime.iRebootCount);
    je.field(F("runtime.wifi_connected"), snap->wifiConnected);
    je.field(F("runtime.wifi_rssi"), (int32_t)snap->rssi);
    je.field(F("runtime.wifi_ip"), snap->ip);
    je.field(F("runtime.wifi_ssid"), snap->ssid);
    je.field(F("runtime.hw_mode"), snap->hwMode);
    je.field(F("runtime.net_mode"), snap->netMode);

    je.field(F("settings.hostname"), settings.sHostname);
    je.field(F("settings.http_passwd"), settings.sHTTPpasswd[0] ? "***" : "(not set)");
    je.field(F("settings.led_blink"), settings.bLEDblink);
    je.field(F("settings.dark_theme"), settings.bDarkTheme);
    je.field(F("settings.mydebug"), settings.bMyDEBUG);
    je.field(F("settings.nightly_restart"), settings.bNightlyRestart);
    je.field(F("settings.telnet_enabled"), settings.bTelnetEnabled);
    je.field(F("settings.restart_hour"), (uint32_t)settings.iRestartHour);

    je.field(F("settings.mqtt.enabled"), settings.mqtt.bEnable);
    je.field(F("settings.mqtt.broker"), settings.mqtt.sBroker);
    je.field(F("settings.mqtt.port"), (uint32_t)settings.mqtt.iBrokerPort);
    je.field(F("settings.mqtt.user"), settings.mqtt.sUser);
    je.field(F("settings.mqtt.passwd"), settings.mqtt.sPasswd[0] ? "***" : "(not set)");
    je.field(F("settings.mqtt.ha_prefix"), settings.mqtt.sHaprefix);
    je.field(F("settings.mqtt.top_topic"), settings.mqtt.sTopTopic);
    je.field(F("settings.mqtt.unique_id"), settings.mqtt.sUniqueid);
    je.field(F("settings.mqtt.ot_message"), settings.mqtt.bOTmessage);
    je.field(F("settings.mqtt.on_change"), settings.mqtt.bOnChangePublishing);
    je.field(F("settings.mqtt.interval"), (uint32_t)settings.mqtt.iInterval);
    je.field(F("settings.mqtt.sep_sources"), settings.mqtt.bSeparateSources);
    je.field(F("settings.mqtt.disc_verify"), settings.mqtt.bDiscoveryAutoVerify);
    je.field(F("settings.mqtt.use_legacy_topics"), settings.mqtt.bUseLegacyOtTopics);
    je.field(F("settings.mqtt.ha_reboot"), settings.mqtt.bHaRebootDetect);
    je.field(F("settings.mqtt.ha_force_update"), settings.mqtt.bHaForceUpdate);   // TASK-3581
    je.field(F("settings.legacy.port25238"), settings.mqtt.bLegacyPort25238Enabled);

    je.field(F("settings.ntp.enabled"), settings.ntp.bEnable);
    je.field(F("settings.ntp.timezone"), settings.ntp.sTimezone);
    je.field(F("settings.ntp.hostname"), settings.ntp.sHostname);
    je.field(F("settings.ntp.sendtime"), settings.ntp.bSendtime);

    je.field(F("settings.sensors.enabled"), settings.sensors.bEnabled);
    je.field(F("settings.sensors.pin"), (int32_t)settings.sensors.iPin);
    je.field(F("settings.sensors.interval"), (int32_t)settings.sensors.iInterval);

    je.field(F("settings.s0.enabled"), settings.s0.bEnabled);
    je.field(F("settings.s0.pin"), (int32_t)settings.s0.iPin);   // TASK-3120: -1 = not set
    je.field(F("settings.s0.debounce_ms"), (uint32_t)settings.s0.iDebounceTime);
    je.field(F("settings.s0.pulse_kw"), (uint32_t)settings.s0.iPulsekw);
    je.field(F("settings.s0.interval"), (uint32_t)settings.s0.iInterval);

    je.field(F("settings.outputs.enabled"), settings.outputs.bEnabled);
    je.field(F("settings.outputs.pin"), (int32_t)settings.outputs.iPin);
    je.field(F("settings.outputs.trigger_bit"), (int32_t)settings.outputs.iTriggerBit);

    je.field(F("settings.sat.enabled"), snap->satEnabled);
    je.field(F("settings.sat.heating_system"), (uint32_t)settings.sat.iHeatingSystem);
    je.field(F("settings.sat.heating_source"), (uint32_t)settings.sat.iHeatingSource);
    je.field(F("settings.sat.hp_cycle_seconds"), (uint32_t)settings.sat.iHpCycleSeconds);
    je.field(F("settings.sat.target_temp"), snap->targetTemp);
    je.field(F("settings.sat.curve_coeff"), snap->curveCoeff);
    je.field(F("settings.sat.control_interval"), (uint32_t)settings.sat.iControlInterval);
    je.field(F("settings.sat.use_external_temp"), settings.sat.bUseExternalTemp);
    je.field(F("settings.sat.max_rel_mod"), (uint32_t)settings.sat.iMaxRelModulation);
    je.field(F("settings.sat.pwm_switch_margin"), settings.sat.fPwmSwitchMargin);   // TASK-1888
    je.field(F("settings.sat.overshoot_protection"), settings.sat.bOvershootProtection);
    je.field(F("settings.sat.follow_thermostat"), settings.sat.bFollowThermostat);
    je.field(F("settings.sat.curve_self_tune"), settings.sat.bCurveSelfTune);   // TASK-1525
    je.field(F("settings.sat.fireplace_mode"), settings.sat.bFireplaceMode);
    je.field(F("settings.sat.mqtt_fallback"), settings.sat.bMqttFallback);
    je.field(F("settings.sat.dhw_setpoint"), settings.sat.fDhwSetpoint);
    je.field(F("settings.sat.user_max_setpoint"), settings.sat.fMaxTSetUser);
    je.field(F("settings.sat.min_start_setpoint"), settings.sat.fMinStartSetpoint);   // TASK-3269
    je.field(F("settings.sat.dhw_enabled"), settings.sat.bDhwEnabled);
    je.field(F("settings.sat.dhw_enable"), settings.sat.bDhwEnable);
    je.field(F("settings.sat.window_detection"), settings.sat.bWindowDetection);
    je.field(F("settings.sat.weather_enable"), settings.sat.bWeatherEnable);
    je.field(F("settings.sat.boiler_capacity"), snap->boilerCapacity);
    je.field(F("settings.sat.dhw_capacity"), settings.sat.fDhwCapacity);
    je.field(F("settings.sat.boiler_min_power"), snap->boilerMinPower);
    je.field(F("settings.sat.simulation"), snap->satSimulation);
    je.field(F("settings.sat.solar_gain_enable"), settings.sat.bSolarGainEnable);
    je.field(F("settings.sat.summer_simmer"), settings.sat.bSummerSimmer);
    je.field(F("settings.sat.multi_area"), settings.sat.bMultiArea);
    je.field(F("settings.sat.max_setpoint"), settings.sat.fMaxSetpoint);
    je.field(F("settings.sat.sensor_max_age"), (uint32_t)settings.sat.iSensorMaxAgeS);
    je.field(F("settings.sat.pv_surplus_max_age"), (uint32_t)settings.sat.iPvSurplusMaxAgeS);
    je.field(F("settings.sat.error_monitoring"), settings.sat.bErrorMonitoring);
    je.field(F("settings.sat.heating_mode"), snap->heatingMode);
    je.field(F("settings.sat.cycles_per_hour"), (uint32_t)settings.sat.iCyclesPerHour);
    je.field(F("settings.sat.after_stop"), (uint32_t)settings.sat.iAfterStop);   // TASK-3738
    je.field(F("settings.sat.valve_offset"), settings.sat.fValveOffset);
    je.field(F("settings.sat.solar_freeze_i"), settings.sat.bSolarFreezeIntegral);
    je.field(F("settings.sat.flush_threshold_h"), (uint32_t)settings.sat.iSatFlushThresholdH);
    je.field(F("settings.sat.zone_count"), (uint32_t)settings.sat.iZoneCount);
    je.field(F("settings.sat.zone_timeout_s"), (uint32_t)settings.sat.iZoneTimeoutS);

#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
    je.field(F("settings.otd.mode"), (uint32_t)settings.otd.iMode);
    je.field(F("settings.otd.auto_detect"), settings.otd.bAutoDetect);
    je.field(F("settings.otd.setback_temp"), settings.otd.fSetbackTemp);
    je.field(F("settings.otd.enable_slave"), settings.otd.bEnableSlave);
    je.field(F("settings.otd.summer_mode"), settings.otd.bSummerMode);
    je.field(F("settings.otd.fail_safe"), settings.otd.bFailSafe);
    je.field(F("settings.otd.msg_interval"), (uint32_t)settings.otd.iMsgInterval);
    je.field(F("settings.otd.has_bypass_relay"), settings.otd.bHasBypassRelay);
#endif

    je.field(F("state.mqtt.connected"), snap->st.mqtt.bConnected);
    je.field(F("state.pic.available"), snap->st.pic.bAvailable);
    je.field(F("state.pic.device_id"), snap->st.pic.sDeviceid);
    je.field(F("state.pic.type"), snap->st.pic.sType);
    je.field(F("state.pic.fw_version"), snap->st.pic.sFwversion);

    je.field(F("state.otbus.online"), snap->st.otBus.bOnline);
    je.field(F("state.otbus.gateway_mode"), snap->st.otBus.bGatewayMode);
    je.field(F("state.otbus.gateway_known"), snap->st.otBus.bGatewayModeKnown);
    je.field(F("state.otbus.boiler_state"), snap->st.otBus.bBoilerState);
    je.field(F("state.otbus.thermostat_state"), snap->st.otBus.bThermostatState);
    je.field(F("state.otbus.ps_mode"), snap->st.otBus.bPSmode);

    je.field(F("state.debug.ot_msg"), snap->st.debug.bOTmsg);
    je.field(F("state.debug.rest_api"), snap->st.debug.bRestAPI);
    je.field(F("state.debug.mqtt"), snap->st.debug.bMQTT);
    je.field(F("state.debug.mqtt_gate"), snap->st.debug.bMQTTGate);
    je.field(F("state.debug.sensors"), snap->st.debug.bSensors);
    je.field(F("state.debug.ntp"), snap->st.debug.bNTP);
    je.field(F("state.debug.sensor_sim"), snap->st.debug.bSensorSim);
    je.field(F("state.debug.otgw_sim"), snap->st.debug.bOTGWSimulation);
    je.field(F("state.debug.sat"), snap->st.debug.bSAT);
    je.field(F("state.debug.sat_trace"), snap->st.debug.bSATTrace);
    je.field(F("state.debug.otdirect"), snap->st.debug.bOTDirect);
#if HAS_SAT_BLE
    je.field(F("state.debug.sat_ble"), snap->st.debug.bSATBLE);
#endif

    je.field(F("state.heap.ws_drops"), (uint32_t)snap->st.heapdiag.iWsDropsTotal);
    je.field(F("state.heap.mqtt_drops"), (uint32_t)snap->st.heapdiag.iMqttDropsTotal);
    je.field(F("state.heap.entered_low"), (uint32_t)snap->st.heapdiag.iEnteredLowCount);
    je.field(F("state.heap.entered_warn"), (uint32_t)snap->st.heapdiag.iEnteredWarningCount);
    je.field(F("state.heap.entered_crit"), (uint32_t)snap->st.heapdiag.iEnteredCriticalCount);
    je.field(F("state.heap.entered_from_watermark"), (uint32_t)snap->st.heapdiag.iEnteredFromWatermark);
    je.field(F("state.heap.drip_slow"), (uint32_t)snap->st.heapdiag.iDripSlowModeCount);

    je.field(F("state.disco.published"), (uint32_t)snap->st.discovery.iPublishedTopicCount);
    je.field(F("state.disco.verify_runs"), (uint32_t)snap->st.discovery.iVerifyRunCount);
    je.field(F("state.disco.republishes"), (uint32_t)snap->st.discovery.iRepublishTriggeredCount);
    je.field(F("state.disco.last_missing"), (uint32_t)snap->st.discovery.iLastMissingCount);
    je.field(F("state.disco.last_orphan"), (uint32_t)snap->st.discovery.iLastOrphanCount);
    je.field(F("state.disco.last_epoch"), (uint32_t)snap->st.discovery.iLastVerifyEpoch);

    je.field(F("state.sat.boiler_status"), snap->boilerStatus);
    je.field(F("state.sat.manufacturer"), snap->manufacturer);
    je.field(F("state.sat.active"), snap->st.sat.bActive);
    je.field(F("state.sat.control_mode"), (int32_t)snap->st.sat.eControlMode);
    je.field(F("state.sat.room_temp"), snap->roomTemp);
    je.field(F("state.sat.outside_temp"), snap->outsideTemp);
    je.field(F("state.sat.heating_curve"), snap->st.sat.fHeatingCurveValue);
    je.field(F("state.sat.pid_output"), snap->st.sat.fPidOutput);
    je.field(F("state.sat.final_setpoint"), snap->st.sat.fFinalSetpoint);
    je.field(F("state.sat.error"), snap->st.sat.fError);
    je.field(F("state.sat.pid_p"), snap->st.sat.fPidP);
    je.field(F("state.sat.pid_i"), snap->st.sat.fPidI);
    je.field(F("state.sat.pid_d"), snap->st.sat.fPidD);
    je.field(F("state.sat.cycle_count"), (uint32_t)snap->st.sat.iCycleCount);
    je.field(F("state.sat.last_cycle_class"), (int32_t)satReportedLastCycleClass(snap->st.sat, snap->nowMs));
    je.field(F("state.sat.duty_ratio"), snap->st.sat.fDutyRatio);
    je.field(F("state.sat.pwm_duty"), snap->st.sat.fPwmDutyCycle);
    je.field(F("state.sat.active_preset"), (int32_t)snap->st.sat.eActivePreset);
    je.field(F("state.sat.mod_suppressed"), snap->st.sat.bModSuppressed);
    je.field(F("state.sat.dhw_active"), snap->st.sat.bDhwActive);
    je.field(F("state.sat.fallback_active"), snap->st.sat.bFallbackActive);
    je.field(F("state.sat.fallback_reason"), (int32_t)snap->st.sat.eFallbackReason);
    je.field(F("state.sat.current_mod"), (int32_t)snap->st.sat.iCurrentModulation);
    je.field(F("state.sat.source_detected"), (int32_t)snap->st.sat.iDetectedHeatingSource);
    je.field(F("state.sat.weather_valid"), snap->st.sat.weather.bValid);
    je.field(F("state.sat.weather_temp"), snap->st.sat.weather.fTemperature);
    je.field(F("state.sat.weather_humidity"), snap->st.sat.weather.fHumidity);
    je.field(F("state.sat.weather_wind"), snap->st.sat.weather.fWindSpeed);
    je.field(F("state.sat.weather_cloud"), snap->st.sat.weather.fCloudCover);
#if HAS_WEATHER_FORECAST
    je.field(F("state.sat.weather_pressure"), snap->st.sat.weather.fPressureMsl);
    je.field(F("state.sat.weather_is_day"), snap->st.sat.weather.bIsDay);
#endif
    je.field(F("state.sat.current_power"), snap->st.sat.fCurrentPower);
    je.field(F("state.sat.energy_total"), snap->st.sat.fEnergyTotal);
    je.field(F("state.sat.energy_est"), snap->st.sat.fEnergyEstimatedKWh);
    je.field(F("state.sat.thermal_valid"), snap->st.sat.bThermalModelValid);
    je.field(F("state.sat.thermal_drop"), snap->st.sat.fThermalDropRate);
    je.field(F("state.sat.solar_gain"), snap->st.sat.bSolarGainActive);
    je.field(F("state.sat.summer_active"), snap->st.sat.bSummerActive);
    je.field(F("state.sat.area0_temp"), snap->st.sat.fAreaTemp[0]);
    je.field(F("state.sat.area1_temp"), snap->st.sat.fAreaTemp[1]);
    je.field(F("state.sat.area2_temp"), snap->st.sat.fAreaTemp[2]);
    je.field(F("state.sat.area3_temp"), snap->st.sat.fAreaTemp[3]);
#if HAS_SAT_BLE
    je.field(F("state.sat.ble_temp"), snap->st.sat.fBleTemp);
    je.field(F("state.sat.ble_humidity"), snap->st.sat.fBleHumidity);
    je.field(F("state.sat.ble_valid"), snap->st.sat.bBleTempValid);
    je.field(F("state.sat.ble_count"), (uint32_t)snap->st.sat.iBleSensorCount);
    if (snap->st.sat.iBleBattery != BLE_BATT_NONE) je.field(F("state.sat.ble_battery"), (uint32_t)snap->st.sat.iBleBattery);   // TASK-3864
    je.field(F("state.sat.ble_rssi"), (int32_t)snap->st.sat.iBleRssi);
#endif

#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
    je.field(F("state.otd.schedule_total"), (uint32_t)snap->st.otd.iScheduleTotal);
    je.field(F("state.otd.schedule_active"), (uint32_t)snap->st.otd.iScheduleActive);
    je.field(F("state.otd.schedule_disabled"), (uint32_t)snap->st.otd.iScheduleDisabled);
    je.field(F("state.otd.override_count"), (uint32_t)snap->st.otd.iOverrideCount);
    je.field(F("state.otd.bypass_active"), snap->st.otd.bBypassActive);
    je.field(F("state.otd.stepup_enabled"), snap->st.otd.bStepUpEnabled);
    je.field(F("state.otd.monitor_mode"), snap->st.otd.bMonitorMode);
    je.field(F("state.otd.mode"), (int32_t)snap->st.otd.eMode);
    je.field(F("state.otd.master_mode"), snap->st.otd.bMasterMode);
    je.field(F("state.otd.thermostat_connected"), snap->st.otd.bThermostatConnected);
    je.field(F("state.otd.override_mode"), (int32_t)snap->st.otd.eOverrideMode);
    je.field(F("state.otd.override_f88"), (uint32_t)snap->st.otd.iOverrideF88);
#endif

    je.endObject();                   // close "debug"
    je.endObject();                   // close root
  });
}

// TASK-585: WiFi network scan
// GET /api/v2/network/scan — async WiFi scan
//   First call: starts scan, returns {"status":"scanning"}
//   Subsequent calls: returns {"status":"ready","networks":[...]} once done
//   Each network: {"ssid":"...","rssi":-60,"channel":6,"secured":true,"connected":true}
// Guard: refuses scan during OTA or PIC flash operations.
static bool    _wifiScanStarted = false;

static void handleNetwork(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)
{
  if (wc < 5 || strcasecmp_P(words[4], PSTR("scan")) != 0) {
    sendApiError(404, F("Unknown network sub-resource (try /scan)"));
    return;
  }
  if (method != HTTP_GET) { sendApiMethodNotAllowed(F("GET")); return; }

  // Guard: no scan during PIC flash (WiFi scan uses significant CPU)
  if (state.flash.bPICactive) {
    sendApiError(503, F("Scan unavailable during PIC flash"));
    return;
  }

  // Read current scan state
  int16_t scanResult = WiFi.scanComplete();

  if (scanResult == WIFI_SCAN_RUNNING) {
    // Scan in progress — report scanning
    webSend(200, F("application/json"), F("{\"status\":\"scanning\"}"));
    return;
  }

  if (scanResult == WIFI_SCAN_FAILED || !_wifiScanStarted) {
    // Start async scan (non-blocking)
    wifiRadioOn();   // TASK-3718: on the cable the radio is stopped, a scan needs it running
    WiFi.scanNetworks(true /*async*/);
    _wifiScanStarted = true;
    webSend(200, F("application/json"), F("{\"status\":\"scanning\"}"));
    return;
  }

  // scanResult >= 0: scan complete, scanResult = number of networks
  _wifiScanStarted = false;
  // ADR-141 / TASK-885: streaming JsonEmit. Bounded array (visible AP count). The
  // SSID is still sanitised in place ('"'/'\\' -> '_') before emission to preserve
  // the prior value semantics; jsonEscapeTo also escapes any remaining specials.
  char connectedSsid[33];
  strlcpy(connectedSsid, WiFi.SSID().c_str(), sizeof(connectedSsid));

  webPushHeader(F("Cache-Control"), F("no-cache"));

  {
    AsyncResponseStream* strm = restBeginStream("application/json");
    if (strm) {
      JsonEmit je(*strm);
      je.beginObject();                 // root {
      je.field(F("status"), F("ready"));
      je.field(F("count"),  (int32_t)scanResult);
      je.beginArray(F("networks"));     // "networks":[
      for (int16_t i = 0; i < scanResult; i++) {
        char ssidBuf[33];
        strlcpy(ssidBuf, WiFi.SSID(i).c_str(), sizeof(ssidBuf));
        // Sanitise quotes/backslash in SSID (kept from the hand-rolled version)
        for (char* p = ssidBuf; *p; p++) { if (*p == '"' || *p == '\\') *p = '_'; }
        bool isConn = (strcmp(ssidBuf, connectedSsid) == 0);
        bool secured = platformWiFiIsEncrypted(i);
        je.beginObject();
        je.field(F("ssid"),      ssidBuf);
        je.field(F("rssi"),      (int32_t)WiFi.RSSI(i));
        je.field(F("channel"),   (int32_t)WiFi.channel(i));
        je.field(F("secured"),   secured);
        je.field(F("connected"), isConn);
        je.endObject();
      }
      je.endArray();                    // close "networks"
      je.endObject();                   // close root
    }
    restFinalize();
  }

  // Release scan memory
  WiFi.scanDelete();
}

//=== Route dispatch table (ADR-050) ===
// Adding a new v2 resource: (1) write handler function above, (2) add entry below.
typedef void (*ApiResourceHandler)(const char[][API_WORD_LEN], uint8_t, HTTPMethod, const char*);

struct ApiRoute {
  PGM_P              segment;
  ApiResourceHandler handler;
};

static const char kRouteHealth[]     PROGMEM = "health";
static const char kRouteSettings[]   PROGMEM = "settings";
static const char kRouteSensors[]    PROGMEM = "sensors";
static const char kRouteDevice[]     PROGMEM = "device";
static const char kRouteFlash[]      PROGMEM = "flash";
static const char kRoutePic[]        PROGMEM = "pic";
static const char kRouteFirmware[]   PROGMEM = "firmware";
static const char kRouteFilesystem[] PROGMEM = "filesystem";
static const char kRouteSimulate[]   PROGMEM = "simulate";
static const char kRouteOtgw[]       PROGMEM = "otgw";
static const char kRouteWebhook[]    PROGMEM = "webhook";
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
static const char kRouteOtdirect[]   PROGMEM = "otdirect";
#endif
static const char kRouteSat[]        PROGMEM = "sat";
static const char kRouteDiscovery[]  PROGMEM = "discovery";
static const char kRouteDebugDump[]  PROGMEM = "debug";
static const char kRouteGraph[]      PROGMEM = "graph";    // TASK-1296: Monitor graph history
static const char kRouteNetwork[]    PROGMEM = "network";  // TASK-585
static const char kRouteMqtt[]       PROGMEM = "mqtt";     // TASK-936: OT-value republish
static const char kRouteDiag[]       PROGMEM = "diag";     // TASK-1666: diagnostic recording

// Dispatch table placed in PROGMEM so the ~136 B of {segment, handler}
// rows live in flash, not DRAM. Same pattern as kSatMqttCmds in
// MQTTstuff.ino. The segment string pointers reference named PROGMEM
// constants (kRouteHealth[] PROGMEM = "health", etc.) so they remain
// usable with strcmp_P after the row is memcpy_P'd into a stack-local.
static const ApiRoute kV2Routes[] PROGMEM = {
  { kRouteHealth,     handleHealth },
  { kRouteSettings,   handleSettings },
  { kRouteSensors,    handleSensors },
  { kRouteDevice,     handleDevice },
  { kRouteFlash,      handleFlash },
  { kRoutePic,        handlePic },
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  { kRouteOtdirect,   handleOTDirect },
#endif
  { kRouteFirmware,   handleFirmware },
  { kRouteFilesystem, handleFilesystem },
  { kRouteSimulate,   handleSimulate },
  { kRouteOtgw,       handleOtgw },
  { kRouteWebhook,    handleWebhook },
  { kRouteSat,        handleSAT },
  { kRouteDiscovery,  handleDiscovery },
  { kRouteDebugDump,  handleDebugDump },
  { kRouteGraph,      handleGraph },    // TASK-1296: GET /api/v2/graph/history
  { kRouteNetwork,    handleNetwork },  // TASK-585: WiFi scan
  { kRouteMqtt,       handleMqtt },     // TASK-936: POST /api/v2/mqtt/republish
  { kRouteDiag,       handleDiag },     // TASK-1666: /api/v2/diag/recording (appended last: route ids in a recording stay stable)
  { nullptr,          nullptr }  // sentinel
};

//=======================================================================
// Poll rate limit (ADR-172) on the endpoints the web UI drives from timers.
//
// Every open dashboard costs the gateway its poll rate forever, whether or not
// anyone is looking at it. A field capture (1.x TASK-1037) recorded two pages
// sustaining 242 req/min for an hour until the device died. The firmware had no
// way to say "slow down", so it says it here.
//
// The budget is per ENDPOINT and GLOBAL, not per client: capping aggregate load
// is the whole point, and a per-client budget would let N clients each poll at
// the full rate.
//
// The otmonitor window sits at 75% of the interval the v2 UI polls at
// (OTMON_POLL_MS in data/v2.js). setInterval is not exact — background
// throttling and GC shift ticks — so a window equal to the client interval
// would hand 429s to a well-behaved client for no reason. The device/time
// window is a fixed budget for Telegraf and scripts: v2 asks for device/time
// only for its PS=1 check, at most once per DEVTIME_POLL_MS (10 s), so the
// window only has to stay below that. The 4000 ms value dates from the
// removed classic UI, which polled device/time every 5 s.
// The coupling is enforced by evaluate.py::check_poll_window_coupling.
//=======================================================================
static const char kSubOtmonitor[] PROGMEM = "otmonitor";
static const char kSubTelegraf[]  PROGMEM = "telegraf";
static const char kSubTime[]      PROGMEM = "time";

enum : uint8_t { RL_BUDGET_OTMONITOR = 0, RL_BUDGET_DEVICE_TIME, RL_BUDGET_COUNT };

// Route -> budget index. /otgw/otmonitor and /otgw/telegraf are ALIASES: one
// branch in handleOtgw() calls the same sendOTmonitorV2() and emits the same
// bytes. They MUST share a budget — giving each its own row would let a caller
// halve the device's protection just by alternating the two paths.
// Enforced by evaluate.py::check_api_rate_limit_alias_coverage.
struct ApiRateLimitRoute { PGM_P resource; PGM_P subresource; uint8_t budget; };
static const ApiRateLimitRoute kApiRateLimitRoutes[] PROGMEM = {
  { kRouteOtgw,   kSubOtmonitor, RL_BUDGET_OTMONITOR   },
  { kRouteOtgw,   kSubTelegraf,  RL_BUDGET_OTMONITOR   },
  { kRouteDevice, kSubTime,      RL_BUDGET_DEVICE_TIME },
};

// GCRA (leaky bucket as a virtual clock). Sustained rate is exactly 1 per
// windowMs with burstTokens of slack.
//
// burst 2, not 1, for three reasons:
//  - a burst-1 window starves the telegraf alias: an agent arriving at a random
//    phase against one dashboard is refused ~75% of the time (1500/2000) and
//    Telegraf's inputs.http does not retry. A limiter that includes telegraf
//    only by making it unusable has not solved anything.
//  - it is the server half of the anti-starvation fix: two dashboards at the
//    shipped interval both get served, so the client phase-lock never arms.
//  - it is sized for two consumers, said in the time domain: two dashboards at the shipped interval.
//    It stays 2 when REST_MAX_INFLIGHT is 4 (ADR-300): the in-flight cap bounds memory, the burst
//    bounds how often one client may ask, and the two are independent.
// A flat-out attacker still gets only 40 req/min here (vs the 242 that killed
// the field device), so the sustained protection is unchanged from 1.x.
struct ApiRateLimitBudget { uint32_t windowMs; uint32_t tat; uint8_t burstTokens; bool primed; };
static ApiRateLimitBudget gApiRateLimitBudgets[RL_BUDGET_COUNT] = {
  { 1500UL, 0, 2, false },   // otmonitor + telegraf  (v2 polls at OTMON_POLL_MS   = 2000)
  { 4000UL, 0, 2, false },   // device/time           (v2 polls at most every DEVTIME_POLL_MS = 10000)
};

// RFC 9457 problem+json. 429 (RFC 6585) rather than the heap gate's 503: the
// caller exceeded a quota while the service itself is fine, and an operator
// reading a log must be able to tell those apart.
//
// Stages 4 headers + CORS = 5 of WEB_MAX_PENDING_HEADERS. webPushHeader() drops
// silently past the cap (webServerCompat.h), so 5 of 6 — DO NOT ADD A SIXTH.
static_assert(WEB_MAX_PENDING_HEADERS >= 5,
  "sendApiRateLimited stages 4 headers + CORS; webPushHeader drops silently past the cap (ADR-172)");

static void sendApiRateLimited(uint32_t retryAfterSec, uint32_t windowSec, uint8_t burst) {
  restResponseStatus = 429;
  char jsonBuff[360];
  // retry_after is repeated in the BODY on purpose: Retry-After is not a
  // CORS-safelisted response header, so headers.get('Retry-After') returns null
  // for any cross-origin client — exactly the population sendCorsOriginHeader()
  // exists for. RFC 9457 s3.2 permits extension members.
  snprintf_P(jsonBuff, sizeof(jsonBuff),
    PSTR("{\"type\":\"https://github.com/rvdbreemen/OTGW-firmware/problems/rate-limit-exceeded\","
         "\"title\":\"Rate limit exceeded\",\"status\":429,\"retry_after\":%lu,"
         "\"detail\":\"This endpoint serves at most 1 request per %lu second(s) "
         "(burst %u). Retry after %lu second(s).\"}"),
    (unsigned long)retryAfterSec, (unsigned long)windowSec, (unsigned)burst,
    (unsigned long)retryAfterSec);

  char hdrBuff[64];
  snprintf_P(hdrBuff, sizeof(hdrBuff), PSTR("%lu"), (unsigned long)retryAfterSec);
  webPushHeader(F("Retry-After"), hdrBuff);
  webPushHeader(F("Cache-Control"), F("no-store"));
  // RateLimit / RateLimit-Policy are an IETF httpapi Internet-Draft, not a
  // standard, as of July 2026. Sent as extra signal; Retry-After is the part
  // clients can be relied upon to honour.
  snprintf_P(hdrBuff, sizeof(hdrBuff), PSTR("\"poll\";r=0;t=%lu"), (unsigned long)retryAfterSec);
  webPushHeader(F("RateLimit"), hdrBuff);
  snprintf_P(hdrBuff, sizeof(hdrBuff), PSTR("\"poll\";q=%u;w=%lu"), (unsigned)burst, (unsigned long)windowSec);
  webPushHeader(F("RateLimit-Policy"), hdrBuff);
  sendCorsOriginHeader();
  webSend(429, F("application/problem+json"), jsonBuff);
}

// Returns 0 when admitted, else milliseconds until the next token.
//
// The arithmetic is unsigned, so it runs straight through the 49-day millis()
// rollover. An admitted request leaves tat at most burst * window ahead of now,
// and a refusal does not move it. A larger lead therefore means tat lies in the
// past, however long ago, and the budget is full again. A signed difference got
// this wrong: after an idle gap over 2^31 ms (24.86 days) it read tat as far in
// the future and refused requests for up to 24.86 more days (TASK-1037).
// One blind spot remains. An idle gap that ends within burst * window of a
// multiple of 2^32 ms (49.7 days) reads as a legitimate lead. It costs at most
// one window of refusals.
// `primed` replaces 1.x's `lastServedMs != 0` sentinel, which granted one free
// request if a stamp ever landed on millis() == 0.
//
// Takes the budget INDEX, not a reference. The Arduino .ino prototype generator
// hoists a declaration of every .ino function to the top of the combined
// translation unit, ahead of this file's type definitions — so a user-defined
// type in the signature produces a prototype referencing an undeclared type and
// the build fails with "redeclared as different kind of entity". Builtin
// parameter types keep the generated prototype valid.
static uint32_t rateLimitTryAdmit(uint8_t budgetIdx, uint32_t now) {
  ApiRateLimitBudget& b = gApiRateLimitBudgets[budgetIdx];
  if (!b.primed || (uint32_t)(b.tat - now) > (uint32_t)b.burstTokens * b.windowMs) {
    b.primed = true;
    b.tat = now;
  }
  const uint32_t ahead     = b.tat - now;   // 0 .. burst * window
  const uint32_t tolerance = (uint32_t)(b.burstTokens - 1) * b.windowMs;
  if (ahead > tolerance) return ahead - tolerance;
  b.tat += b.windowMs;
  return 0;
}

// Returns false and answers with 429 when the caller is over budget.
// Only GET is limited: a mutation must never share a budget with a poll.
static bool checkApiRateLimit(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method) {
  if (method != HTTP_GET || wc <= 4) return true;

  const uint32_t now = millis();
  for (size_t i = 0; i < (sizeof(kApiRateLimitRoutes) / sizeof(kApiRateLimitRoutes[0])); i++) {
    ApiRateLimitRoute rt;
    memcpy_P(&rt, &kApiRateLimitRoutes[i], sizeof(rt));   // same pattern as kV2Routes
    if (strcmp_P(words[3], rt.resource)    != 0) continue;
    if (strcmp_P(words[4], rt.subresource) != 0) continue;

    const uint32_t waitMs = rateLimitTryAdmit(rt.budget, now);
    if (waitMs == 0) return true;
    const ApiRateLimitBudget& b = gApiRateLimitBudgets[rt.budget];
    // Round up so Retry-After never says 0, which would invite an immediate retry.
    sendApiRateLimited((waitMs + 999UL) / 1000UL,
                       (b.windowMs + 999UL) / 1000UL,
                       b.burstTokens);
    return false;
  }
  return true;
}

//=======================================================================
// TASK-1450: a REST request proves that the LAN carries traffic, so the WiFi dead-link
// check takes no action while requests arrive. Written on the async_tcp task, read on the
// loop task: one aligned 32-bit store and load, which the Xtensa core does atomically.
static volatile uint32_t g_lastRestRequestMs = 0;

uint32_t restLastRequestMs() { return g_lastRestRequestMs; }   // TASK-3628: 0 = no request since boot

bool restRequestWithin(uint32_t ms)
{
  const uint32_t last = g_lastRestRequestMs;
  return last != 0 && (uint32_t)(millis() - last) < ms;
}

//=======================================================================
// TASK-2038 (ADR-330): something was handled: a web request whose answer was sent, or an MQTT message that came in. With a starved
// heap the WiFi dead-link check accepts only this (and a byte on port 25238), because a request that arrives proves nothing there.
// Written on the async_tcp and MQTT tasks, read on the loop task: one aligned 32-bit store and load.
static volatile uint32_t g_appProgressMs = 0;   // 0 = nothing since boot

void appProgressNote()
{
  const uint32_t now = millis();
  g_appProgressMs = now ? now : 1;
}

bool appProgressWithin(uint32_t ms)
{
  const uint32_t last = g_appProgressMs;
  return last != 0 && (uint32_t)(millis() - last) < ms;
}

// The end of a request that held a REST slot. "Finished" in the library means that the last byte was given to TCP, not that it arrived:
// a short answer that never left is finished too. That one ends in the ACK timeout of webBeginRequest(), which leaves its mark on the connection.
// Every answer that was sent counts, also an error: at doubt no restart. Not counted: a refusal by the gates above the slot; with a
// block under 4 KB that one is a closed connection without an answer (sendApiBusy()).
void restAnswerEnded(AsyncWebServerRequest* req)
{
  AsyncClient* c = req->client();
  const bool cut = c && c->getRxTimeout() == WEB_RX_ACK_ABORTED;
  const AsyncWebServerResponse* r = req->getResponse();
  if (!cut && r && r->_finished() && !r->_failed()) appProgressNote();
}

// TASK-1665: the recorder takes non-GET requests only, one record per request that reached its handler; the body
// is redacted in the codec (diagRedactBody). TASK-2984 (ADR-268): the remote telemetry recorder is the only one.
static void diagCaptureRest(uint8_t routeIdx, const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method)
{
  if (method != HTTP_POST && method != HTTP_PUT && method != HTTP_PATCH && method != HTTP_DELETE) return;
  const char* segment = words[3];
  // Both SAT BLE provisioning endpoints can carry a bind key in their body.
  const bool bleProvisioning = strcmp_P(segment, PSTR("sat")) == 0 && wc > 5 &&
                               strcasecmp_P(words[4], PSTR("ble")) == 0 &&
                               (strcasecmp_P(words[5], PSTR("bindkey")) == 0 ||
                                strcasecmp_P(words[5], PSTR("roster")) == 0);
  const bool skipBody = bleProvisioning || strcasecmp_P(segment, PSTR("settings")) == 0 ||
                        diagNameIsSecret(segment, strlen(segment));
  const char* body = (!skipBody && hasArgCompat(F("plain"))) ? argCompat(F("plain")) : "";
#if HAS_REMOTE_TELEMETRY
  remoteTelemetryEvRestIn(routeIdx, (uint8_t)method, body, strlen(body));
#else
  (void)routeIdx; (void)body;
#endif
}

void processAPI(AsyncWebServerRequest *request)
{
  // TASK-1450: first, before the 503 gates: a request that gets a busy reply still crossed the LAN.
  g_lastRestRequestMs = millis();
#if defined(OTGW_HOLD_TRACE)
  OtHoldHandlerScope holdScope(OT_HOLD_H_API);   // TASK-3920, bench build only
#endif

  // Bind the per-request context. processAPI is reached from the /api route AND
  // the onNotFound catch-all (which already bound it); rebinding is idempotent.
  webBeginRequest(request);
  if (request->isSent()) return;   // webCaptureBody() had no memory for the body and broke the connection off: do nothing

  // TASK-884: backpressure. Reject excess concurrent requests with a cheap 503
  // BEFORE building any JSON, so the device can never be driven out of memory by
  // abusive concurrency (which otherwise aborts on bad_alloc in addHeader once the
  // chunked responses pile up). The server sends "Connection: close" and closes
  // after every response (no keep-alive), so the request's disconnect callback fires
  // exactly once. The library keeps ONE such callback per request, so the REST
  // slot is armed through webArmSlotRelease().
  // File responses independently own their file slot. The diagnostic logs
  // the heap at the cap so we can tell transient concurrency from a real leak.
  if (webConnCapExceeded()) {
    sendApiBusy(F("Server busy: too many connections, please retry"));
    return;
  }
  const uint8_t effectiveCap = restEffectiveInflightCap();
  if (restInFlight >= effectiveCap) {
    // ADR-300: say why. The rule admits another request while maxblock >= REST_RULE_BNEED and freeheap >= REST_RULE_FNEED_BASE + rmax.
#if defined(_VERSION_PRERELEASE)
    const uint32_t needRmax = g_restKnobs.rmax;
#else
    const uint32_t needRmax = REST_RMAX;
#endif
    RESTDebugTf(PSTR("REST BUSY: %u in flight, cap %u (base %u) => 503 (maxblock=%u need>=%u, freeheap=%u need>=%u)\r\n"),
                restInFlight, effectiveCap, restCapBase(), platformMaxFreeBlock(), (unsigned)REST_RULE_BNEED,
                platformFreeHeap(), (unsigned)(REST_RULE_FNEED_BASE + needRmax));
    state.heapdiag.iRest503Count++;  // TASK-1017: load-test instrumentation
#if defined(_VERSION_PRERELEASE)
    restGateCountRefusal();
#endif
    sendApiBusy(F("Server busy: too many concurrent requests, please retry"));
    return;
  }
  restInFlight++;
  if (restInFlight > state.heapdiag.iRestInflightHwm) state.heapdiag.iRestInflightHwm = restInFlight;  // TASK-1017
#if defined(_VERSION_PRERELEASE)
  restGateAdmitNote();
#endif
  g_restSlotHeld = true;
  webArmSlotRelease();

  // Static buffers save ~356 bytes of stack. Safe under ESPAsyncWebServer's
  // single-task (async_tcp) handler serialization — no concurrent re-entry.
  static char URI[50];
  static char words[API_MAX_WORDS][API_WORD_LEN];
  static char originalURI[sizeof(URI)];
  URI[0] = '\0';
  memset(words, 0, sizeof(words));

  const HTTPMethod method = methodCompat();
  const unsigned long startMs = millis();
  const size_t uriLen = strlcpy(URI, uriCompat(), sizeof(URI));
  strlcpy(originalURI, URI, sizeof(originalURI));

  if (uriLen >= sizeof(URI)) {
    RESTDebugTf(PSTR("REST %s %s => 414 URI too long\r\n"), httpMethodToStr(method), originalURI);
    webSendP(414, PSTR("text/plain"), PSTR("414: URI too long\r\n"));
    return;
  }

  if (platformFreeHeap() < 4096) {
    RESTDebugTf(PSTR("REST %s %s => 500 low heap (%u)\r\n"), httpMethodToStr(method), originalURI, platformFreeHeap());
    webSendP(500, PSTR("text/plain"), PSTR("500: internal server error (low heap)\r\n"));
    return;
  }

  // Parse URI into words[] tokens
  uint8_t wc = 0;
  {
    char *savePtr = nullptr;
    if (URI[0] == '/' && wc < API_MAX_WORDS) { words[wc][0] = '\0'; wc++; }
    for (char *token = strtok_r(URI, "/", &savePtr); token && wc < API_MAX_WORDS; token = strtok_r(nullptr, "/", &savePtr)) {
      strlcpy(words[wc], token, API_WORD_LEN);
      wc++;
    }
  }

  // Route: /api/v2/{resource}/...
  if (wc > 1 && strcmp_P(words[1], PSTR("api")) == 0) {
    if (wc > 2 && strcmp_P(words[2], PSTR("v2")) == 0) {
      // OPTIONS preflight for all v2 endpoints (CORS)
      if (method == HTTP_OPTIONS) {
        sendApiOptions();
        RESTDebugTf(PSTR("REST OPTIONS %s => 204 preflight %lums\r\n"), originalURI, millis() - startMs);
        return;
      }

      // H5: Centralized auth check — all mutating methods require auth.
      // (TASK-925: widened from POST/PUT to also cover PATCH/DELETE; previously
      // those were guarded only incidentally inside handleSAT.)
      if (method == HTTP_POST || method == HTTP_PUT || method == HTTP_PATCH || method == HTTP_DELETE) {
        if (!checkHttpAuth()) return;
      }

      // Dispatch via route table (table is PROGMEM; copy row into stack-local before reading)
      if (wc > 3) {
        for (size_t i = 0; ; i++) {
          ApiRoute r;
          memcpy_P(&r, &kV2Routes[i], sizeof(ApiRoute));
          if (r.segment == nullptr) break;  // sentinel
          if (strcmp_P(words[3], r.segment) == 0) {
            restResponseStatus = 200; // default; overwritten by sendApiError if handler fails
            // ADR-172: poll budget for the UI-driven endpoints; answers 429 itself.
            // Placed after restInFlight++ and webArmSlotRelease() above, so
            // the in-flight counter stays balanced on this early return (same shape as
            // the 414 / 500 early returns).
            if (!checkApiRateLimit(words, wc, method)) {
              RESTDebugTf(PSTR("REST %s %s => 429 rate-limited %lums\r\n"),
                          httpMethodToStr(method), originalURI, millis() - startMs);
#if HAS_REMOTE_TELEMETRY
              remoteTelemetryEvRest((uint8_t)i, (uint8_t)method, 429);   // TASK-1473
#endif
              return;
            }
            diagCaptureRest((uint8_t)i, words, wc, method);
            r.handler(words, wc, method, originalURI);
#if HAS_REMOTE_TELEMETRY
            remoteTelemetryEvRest((uint8_t)i, (uint8_t)method, restResponseStatus);   // TASK-1473: GET 200s are counted
#endif
#if defined(_VERSION_PRERELEASE)
            restGateDone(words, wc, millis() - startMs);
#endif
            RESTDebugTf(PSTR("REST %s %s => %d v2/%S %lums\r\n"), httpMethodToStr(method), originalURI, restResponseStatus, r.segment, millis() - startMs);
            return;
          }
        }
      }
      sendApiNotFound(originalURI);
      RESTDebugTf(PSTR("REST %s %s => %d not found %lums\r\n"), httpMethodToStr(method), originalURI, restResponseStatus, millis() - startMs);
    } else if (wc > 2 && (strcmp_P(words[2], PSTR("v0")) == 0 || strcmp_P(words[2], PSTR("v1")) == 0)) {
      sendApiError(410, F("API version removed; use /api/v2"));
      RESTDebugTf(PSTR("REST %s %s => %d deprecated %lums\r\n"), httpMethodToStr(method), originalURI, restResponseStatus, millis() - startMs);
    } else {
      sendApiNotFound(originalURI);
      RESTDebugTf(PSTR("REST %s %s => %d %lums\r\n"), httpMethodToStr(method), originalURI, restResponseStatus, millis() - startMs);
    }
  } else {
    sendApiNotFound(originalURI);
    RESTDebugTf(PSTR("REST %s %s => %d non-api %lums\r\n"), httpMethodToStr(method), originalURI, restResponseStatus, millis() - startMs);
  }
} // processAPI()


//====[ implementing REST API ]====
void sendOTValue(int msgid){
  if (msgid < 0 || msgid > OT_MSGID_MAX) {
    AsyncResponseStream* strm = restBeginStream("application/json");
    if (strm) { JsonEmit je(*strm); je.beginObject(); je.field(F("error"), F("message id: out of range")); je.endObject(); }
    restFinalize();
    return;
  }
  PROGMEM_readAnything (&OTmap[msgid], OTlookupitem);
  if (OTlookupitem.type == ot_undef) {
    AsyncResponseStream* strm = restBeginStream("application/json");
    if (strm) { JsonEmit je(*strm); je.beginObject(); je.field(F("error"), F("message undefined: reserved for future use")); je.endObject(); }
    restFinalize();
    return;
  }
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.field(F("label"), OTlookupitem.label);
    if (OTlookupitem.type == ot_f88) {
      je.field(F("value"), (float)atof(getOTGWValue(msgid)));
    } else {
      je.field(F("value"), (int32_t)atoi(getOTGWValue(msgid)));
    }
    je.field(F("unit"), OTlookupitem.unit);
    // TASK-1871: what the boiler answered last for this ID this boot, and how long ago.
    je.field(F("status"), FPSTR(boilerAnswerStatus((uint8_t)msgid)));
    je.field(F("last_seen_age_s"), boilerAnswerAgeS((uint8_t)msgid, millis()));
    // TASK-1965: where the served value came from; status above is the boiler's last answer only.
    je.field(F("source"), FPSTR(valueSourceName((uint8_t)msgid)));
    je.endObject();                   // close root
  }
  restFinalize();
}

void sendOTLabel(const char *msglabel){
  uint_fast8_t msgid;
  for (msgid = 0; msgid <= OT_MSGID_MAX; msgid++){
    PROGMEM_readAnything(&OTmap[msgid], OTlookupitem);
    if (strcasecmp(OTlookupitem.label, msglabel) == 0) break;
  }
  if (msgid > OT_MSGID_MAX){
    AsyncResponseStream* strm = restBeginStream("application/json");
    if (strm) { JsonEmit je(*strm); je.beginObject(); je.field(F("error"), F("message id: reserved for future use")); je.endObject(); }
    restFinalize();
    return;
  }
  if (OTlookupitem.type == ot_undef) {
    AsyncResponseStream* strm = restBeginStream("application/json");
    if (strm) { JsonEmit je(*strm); je.beginObject(); je.field(F("error"), F("message undefined: reserved for future use")); je.endObject(); }
    restFinalize();
    return;
  }
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.field(F("label"), OTlookupitem.label);
    if (OTlookupitem.type == ot_f88) {
      je.field(F("value"), (float)atof(getOTGWValue(msgid)));
    } else {
      je.field(F("value"), (int32_t)atoi(getOTGWValue(msgid)));
    }
    je.field(F("unit"), OTlookupitem.unit);
    // TASK-1871: what the boiler answered last for this ID this boot, and how long ago.
    je.field(F("status"), FPSTR(boilerAnswerStatus((uint8_t)msgid)));
    je.field(F("last_seen_age_s"), boilerAnswerAgeS((uint8_t)msgid, millis()));
    // TASK-1965: where the served value came from; status above is the boiler's last answer only.
    je.field(F("source"), FPSTR(valueSourceName((uint8_t)msgid)));
    je.endObject();                   // close root
  }
  restFinalize();
}

//=======================================================================
// (ADR-141) The F()-keyed sendJsonOTmonMapEntry / sendStartJsonMap /
// sendEndJsonMap wrapper overloads that used to live here were removed when
// sendOTmonitorV2() was migrated to ArduinoJson v7. Their only caller was
// sendOTmonitorV2(); the base char* overloads in jsonStuff.ino are untouched.
//=======================================================================

//=======================================================================
// TASK-1736: called from restFinalize() (webServerCompat.h) for every presized
// endpoint response. Logs the measured body length once per class per boot, and
// on every overflow of a presized buffer, so the bench can check kRestPresize.
// cap=1460 in the line means the heap was too tight to presize (fallback).
// An overflow of the default 1460 B start is not logged, so a stuck heap does
// not add a debug line to every 2 s poll.
//=======================================================================
void restStreamSizeReport(uint8_t cls, size_t cap, size_t len)
{
  static const char* const kNames[REST_SIZE_COUNT] = { "none", "otmonitor", "ble", "weather" };
  static uint8_t loggedMask = 0;    // bit per class: first body already logged this boot
  if (cls >= REST_SIZE_COUNT) return;
  const bool    overflow = cap > RESPONSE_STREAM_BUFFER_SIZE && len > cap;
  const uint8_t bit      = (uint8_t)(1u << cls);
  if (!overflow && (loggedMask & bit)) return;
  loggedMask |= bit;
  RESTDebugTf(PSTR("REST stream size: class=%s len=%u cap=%u presize=%u%s maxblock=%u\r\n"),
              kNames[cls], (unsigned)len, (unsigned)cap, (unsigned)kRestPresize[cls],
              overflow ? " OVERFLOW" : "", (unsigned)platformMaxFreeBlock());
}

// One value of the otmonitor answer: "name":{"value":V,"unit":"U","epoch":E}. V keeps its own type (CONOFF() text, number, bool).
template<typename V>
static void otmonValue(JsonEmit& je, const __FlashStringHelper* name, V value, const __FlashStringHelper* unit, uint32_t epoch)
{
  je.beginObject(name);
  je.field(F("value"), value);
  je.field(F("unit"),  unit);
  je.field(F("epoch"), epoch);
  je.endObject();
}

static const uint16_t OTMON_DALLAS_FIRST = 38;                                     // the entries before it are the cases below
static const uint16_t OTMON_TAIL         = OTMON_DALLAS_FIRST + MAXDALLASDEVICES;

// TASK-3788: entry n of the otmonitor answer, for restSendEntries() (jsonChunked.h). An entry whose value is not there writes nothing.
// The numbers are fixed: every Dallas place has its own, also an empty one, so a value or sensor that comes or goes between two pieces
// of one answer never moves the other entries or the tail. Returns false past the tail.
static bool otmonEntry(Print& out, uint16_t n)
{
  if (n > OTMON_TAIL) return false;
  if (n == OTMON_TAIL) { out.print(F("}}")); return true; }
  const uint32_t now = (uint32_t)time(nullptr);
  RestEntryComma sep(out, n > 0);   // writes the comma in front of an entry that does write something
  JsonEmit je(sep);
  switch (n) {
    case 0: out.print(F("{\"otmonitor\":{")); otmonValue(je, F("flamestatus"), CONOFF(isFlameStatus()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 1: otmonValue(je, F("chmodus"), CONOFF(isCentralHeatingActive()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 2: otmonValue(je, F("chenable"), CONOFF(isCentralHeatingEnabled()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 3: otmonValue(je, F("ch2modus"), CONOFF(isCentralHeating2Active()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 4: otmonValue(je, F("ch2enable"), CONOFF(isCentralHeating2enabled()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 5: otmonValue(je, F("dhwmode"), CONOFF(isDomesticHotWaterActive()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 6: otmonValue(je, F("dhwenable"), CONOFF(isDomesticHotWaterEnabled()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 7: otmonValue(je, F("diagnosticindicator"), CONOFF(isDiagnosticIndicator()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 8: otmonValue(je, F("faultindicator"), CONOFF(isFaultIndicator()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 9: otmonValue(je, F("coolingmodus"), CONOFF(isCoolingEnabled()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 10: otmonValue(je, F("coolingactive"), CONOFF(isCoolingActive()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 11: otmonValue(je, F("otcactive"), CONOFF(isOutsideTemperatureCompensationActive()), F(""), getMsgLastUpdated(OT_Statusflags)); break;
    case 12: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("servicerequest"), CONOFF(isServiceRequest()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 13: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("lockoutreset"), CONOFF(isLockoutReset()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 14: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("lowwaterpressure"), CONOFF(isLowWaterPressure()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 15: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("gasflamefault"), CONOFF(isGasFlameFault()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 16: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("airtemp"), CONOFF(isAirTemperature()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 17: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("waterovertemperature"), CONOFF(isWaterOverTemperature()), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 18: if (getMsgLastUpdated(OT_ASFflags)) otmonValue(je, F("oemfaultcode"), (int32_t)(OTcurrentSystemState.ASFflags & 0xFF), F(""), getMsgLastUpdated(OT_ASFflags)); break;
    case 19: if (getMsgLastUpdated(OT_Toutside)) otmonValue(je, F("outsidetemperature"), OTcurrentSystemState.Toutside, F("°C"), getMsgLastUpdated(OT_Toutside)); break;
    case 20: if (getMsgLastUpdated(OT_Tr)) otmonValue(je, F("roomtemperature"), OTcurrentSystemState.Tr, F("°C"), getMsgLastUpdated(OT_Tr)); break;
    case 21: if (getMsgLastUpdated(OT_TrSet)) otmonValue(je, F("roomsetpoint"), OTcurrentSystemState.TrSet, F("°C"), getMsgLastUpdated(OT_TrSet)); break;
    case 22: if (getMsgLastUpdated(OT_TrOverride)) otmonValue(je, F("remoteroomsetpoint"), OTcurrentSystemState.TrOverride, F("°C"), getMsgLastUpdated(OT_TrOverride)); break;
    case 23: if (getMsgLastUpdated(OT_TSet)) otmonValue(je, F("controlsetpoint"), OTcurrentSystemState.TSet, F("°C"), getMsgLastUpdated(OT_TSet)); break;
    case 24: if (getMsgLastUpdated(OT_RelModLevel)) otmonValue(je, F("relmodlvl"), OTcurrentSystemState.RelModLevel, F("%"), getMsgLastUpdated(OT_RelModLevel)); break;
    case 25: if (getMsgLastUpdated(OT_MaxRelModLevelSetting)) otmonValue(je, F("maxrelmodlvl"), OTcurrentSystemState.MaxRelModLevelSetting, F("%"), getMsgLastUpdated(OT_MaxRelModLevelSetting)); break;
    case 26: if (getMsgLastUpdated(OT_Tboiler)) otmonValue(je, F("boilertemperature"), OTcurrentSystemState.Tboiler, F("°C"), getMsgLastUpdated(OT_Tboiler)); break;
    case 27: if (getMsgLastUpdated(OT_Tret)) otmonValue(je, F("returnwatertemperature"), OTcurrentSystemState.Tret, F("°C"), getMsgLastUpdated(OT_Tret)); break;
    case 28: if (getMsgLastUpdated(OT_Tdhw)) otmonValue(je, F("dhwtemperature"), OTcurrentSystemState.Tdhw, F("°C"), getMsgLastUpdated(OT_Tdhw)); break;
    case 29: if (getMsgLastUpdated(OT_TdhwSet)) otmonValue(je, F("dhwsetpoint"), OTcurrentSystemState.TdhwSet, F("°C"), getMsgLastUpdated(OT_TdhwSet)); break;
    case 30: if (getMsgLastUpdated(OT_MaxTSet)) otmonValue(je, F("maxchwatersetpoint"), OTcurrentSystemState.MaxTSet, F("°C"), getMsgLastUpdated(OT_MaxTSet)); break;
    case 31: if (getMsgLastUpdated(OT_CHPressure)) otmonValue(je, F("chwaterpressure"), OTcurrentSystemState.CHPressure, F("bar"), getMsgLastUpdated(OT_CHPressure)); break;
    case 32: if (getMsgLastUpdated(OT_OEMDiagnosticCode)) otmonValue(je, F("oemdiagnosticcode"), OTcurrentSystemState.OEMDiagnosticCode, F(""), getMsgLastUpdated(OT_OEMDiagnosticCode)); break;
    case 33: if (settings.s0.bEnabled) otmonValue(je, F("s0powerkw"), OTGWs0powerkw, F("kW"), OTGWs0lasttime); break;
    case 34: if (settings.s0.bEnabled) otmonValue(je, F("s0intervalcount"), OTGWs0pulseCount, F(""), OTGWs0lasttime); break;
    case 35: if (settings.s0.bEnabled) otmonValue(je, F("s0totalcount"), OTGWs0pulseCountTot, F(""), OTGWs0lasttime); break;
    case 36: otmonValue(je, F("sensorsimulation"), state.debug.bSensorSim, F(""), now); break;
    case 37: if (settings.sensors.bEnabled || state.debug.bSensorSim) otmonValue(je, F("numberofsensors"), DallasrealDeviceCount, F(""), now); break;
    default: {
      const int i = n - OTMON_DALLAS_FIRST;
      if (!(settings.sensors.bEnabled || state.debug.bSensorSim) || i >= DallasrealDeviceCount) break;
      const char* strDeviceAddress = getDallasAddress(DallasrealDevice[i].addr);   // a shared static buffer: used at once
      if (!strDeviceAddress) break;
      je.beginObject(strDeviceAddress);
      je.field(F("value"), DallasrealDevice[i].tempC);
      je.field(F("unit"),  F("°C"));
      je.field(F("type"),  F("dallas"));
      je.field(F("epoch"), (uint32_t)DallasrealDevice[i].lasttime);
      je.endObject();
      // Labels are managed by the web UI via /dallas_labels.ini (not sent in the API)
    }
  }
  return true;
}

// Held while one piece of the answer is written, never between two pieces. This is the cross-task reader of OTcurrentSystemState
// (TASK-865.5); the wait is bounded, because this runs on the async_tcp task and the writer holds the lock across per-frame I/O
// (TASK-879). On a timeout the values are read without the lock: a torn read is cosmetic, a stalled web server is not.
struct OtmonPieceLock {
  OTStateLock lock{OT_STATE_READ_LOCK_MS};
};

void sendOTmonitorV2()
{
  restSendEntries<otmonEntry, OtmonPieceLock>("application/json");
}

//=======================================================================
// Sends device info as JSON map (v2 format)
// Returns: {"device":{"author":"...","fwversion":"...",...}}
//
// Field ordering contract:
// The Debug page (data/v2.js renderDebugGroups) shows curated groups first,
// then every other field in JSON insertion order (Object.keys), bucketed by
// prefix. For those fields the emit order below IS the on-screen order.
// Fields are grouped semantically
// (firmware, platform, network, time, connections, chip, RAM, flash,
// drops, discovery). When adding a new field, place it inside the
// matching group rather than appending at the end, so related metrics
// stay adjacent on the page. JSON object order is not an API guarantee
// for REST consumers - they should parse by key.
// C: the minimum contiguous heap block to stream this response is DEVICE_INFO_MIN_HEAP_BLOCK, defined after DeviceInfoSnap below
// from the real allocations (TASK-3652, restGateDiag.h deviceInfoFloor). Below it the handler answers 503.

// TASK-883: per-response snapshot for the chunked /v2/device/info emit.
// jsonChunked.h re-runs the emit closure once per TCP window; those passes can
// span many ms-to-seconds under a flood (filler callbacks interleave as windows
// ACK). The DETERMINISM CONTRACT requires byte-identical output every pass, so
// every AUTONOMOUS value (heap, uptime, RSSI, perf/drop/discovery counters, all
// state.* that the OT/MQTT tasks mutate on their own) is FROZEN here once. The
// full OTGWState copy freezes them en bloc so the closure can read snap->st.*
// uniformly. Captured strings replace String-returning live APIs and the shared
// cMsg scratch (a concurrency/determinism hazard if touched inside the closure).
// Event-driven values (settings.* that only a user changes, board identity, set-once eMode/pic) stay live.
struct DeviceInfoSnap {
  OTGWState st;                       // frozen copy of every state.* the emit reads
  CmdQueueSnap cq;                    // TASK-1573: PIC command queue, frozen once under its lock
  bool      picEnabled;
  bool      otDirectEnabled;
  bool      hasOtCmd;
  bool      gatewayFirmware;
  uint32_t  freeHeap;
  uint32_t  maxFreeBlock;
  uint32_t  heapMinFree;         // TASK-1017: platformMinFreeHeap(), frozen (was a live read the closure would need)
  int32_t   psramFree;           // TASK-1910: the three heap reads were live in the closure; a value that gained a
  int32_t   internalFree;        // digit between window passes repeated the closing '}' (DETERMINISM CONTRACT,
  int32_t   internalMaxBlk;      // jsonChunked.h)
  uint32_t  dramFree;            // internal free without RTC RAM, diagnostics only
  int32_t   ipc0StackMin;        // TASK-1865: ipc0 / ipc1 stack free at its low point since boot, bytes (-1 = not found)
  int32_t   ipc1StackMin;
  uint8_t   fragPct;
  bool      webhookTaskFailed;   // TASK-3690, in the padding byte before pendingDiscoveryIds
  uint16_t  pendingDiscoveryIds;
  int32_t   rssi;
  uint32_t  cpuFreq;
  const __FlashStringHelper* boardNm;
  const __FlashStringHelper* hwTypeName;
  const __FlashStringHelper* hwModeName;
  const __FlashStringHelper* netModeName;
  char      compiled[40];
  char      chipid[12];
  char      uptimeStr[32];
  char      ip[40];
  char      mac[20];
  char      ssid[33];
  char      subnet[16];
  char      gateway[16];
  char      dns1[16];
  char      dns2[16];
  WifiLinkRecord wifiLink;            // TASK-1444: WiFi link record, copied once under its lock
  uint32_t  wifiDropAgoSec;           // now - wifiLink.iDropStartMs, frozen here (no millis() in the closure)
  WsClientSnap wsClients[4];          // TASK-3017: the /ws clients, frozen here
  uint8_t   wsClientCount;
  char      wifiApBssid[18];
  char      wifiDropBssid[18];
  const char* wifiDropReasonName;     // rodata names from wifiReasonName(), "" before the first drop
  const char* wifiDropLastReasonName;
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  char      ethSubnet[16];
  char      ethGateway[16];
  char      ethDns[16];
  uint16_t  ethBegins;            // TASK-3641: counters since boot (Ethernet.ino)
  uint16_t  ethDnsRenews;
  uint16_t  ethDnsLostAtSwitch;
  uint16_t  ethLinkBlips;
  uint16_t  ethDnsFromGotIp;      // TASK-3649
  uint32_t  ethDnsRestoreMs;
  bool      ethDeadArmed;         // TASK-3628: the dead-link check of the wire is armed (its gateway answered ping)
  uint8_t   ethChipResets;        // TASK-3740: resets of the network chip since boot; these four fill padding (TASK-3652)
  uint8_t   ethChipResetsOk;
  LinkDeadRecord ethDead;         // TASK-3628: all zero = no dead verdict on record
  bool      ethWireHeld;          // TASK-3628: no return to the wire until the cable is replugged
  uint8_t   ethDeadRestarts;
  uint8_t   ethChipTrigger;       // TASK-3740: ETH_RESET_BY_* of the last one, 0 = none
  uint8_t   ethChipBad;           // TASK-3740: ETH_CHIP_BAD_* of the last detection
#endif
};

// [device-info-live:begin]
// Values the other tasks change on their own, read ONCE per answer. Read live in the closure, a counter that went from 9 to
// 10 between two pieces moved the rest of the answer one byte (JSON broken at byte 5609, .76, beta.787). A small block of its
// own because DeviceInfoSnap has no room left under its limit of 7168 B (TASK-3652).
struct DeviceInfoLive {   // each field is const with its source next to it: it cannot be forgotten, and not be read again
  const uint32_t parseRefused   = otgw_asyncws_parse_refused;
  const uint32_t paceSatNo      = satPaceNoCount();
  const uint32_t paceSatLive    = satPaceLiveCount();
  const uint32_t paceDripNo     = dripPaceNoCount();
  const uint32_t paceDripLive   = dripPaceLiveCount();
  const uint32_t paceConnNo     = connPaceNoCount();
  const uint32_t paceConnLive   = connPaceLiveCount();
  const uint32_t paceOvrNo      = ovrPaceNoCount();
  const uint32_t paceOvrLive    = ovrPaceLiveCount();
  const uint32_t paceStatsNo    = statsPaceNoCount();
  const uint32_t paceStatsLive  = statsPaceLiveCount();
  const bool     settingsReboot = settingsRebootPending();
  const bool     powerCut       = restartNeedsPowerCut();
  const bool     wifiStored     = wifiNetworkStored();
  const bool     fsIncomplete   = LittleFSupdateIncomplete;
  const bool     outputPin      = boardHasOutputPin();   // follows settings.iBoardMode at once, before the restart
};
// [device-info-live:end]

// TASK-3652: the snapshot plus the send buffer plus DEVICE_INFO_FLOOR_MARGIN (3128 + 2872 + 1024 = 7024 B in beta.705).
#ifndef ASYNC_RESPONCE_BUFF_SIZE
#error "ASYNC_RESPONCE_BUFF_SIZE (ESPAsyncWebServer WebResponseImpl.h) is the send buffer the device/info floor must hold"
#endif
static constexpr uint32_t DEVICE_INFO_MIN_HEAP_BLOCK = deviceInfoFloor((uint32_t)sizeof(DeviceInfoSnap), (uint32_t)ASYNC_RESPONCE_BUFF_SIZE);
static_assert(DEVICE_INFO_MIN_HEAP_BLOCK >= sizeof(DeviceInfoSnap) + ASYNC_RESPONCE_BUFF_SIZE, "the floor must hold the snapshot and the send buffer");
static_assert(DEVICE_INFO_MIN_HEAP_BLOCK <= 7168, "device/info floor grew past 7168 B: boots whose largest block is the 7668 B region would answer 503 again (TASK-3652)");

void sendDeviceInfoV2()
{
  if (!deviceInfoAdmit(platformMaxFreeBlock(), DEVICE_INFO_MIN_HEAP_BLOCK)) {
    sendApiBusyLowHeap();
    return;
  }
  const uint32_t startMs = millis();
  restPerfBegin(REST_PERF_DEVICE_INFO);

  // Freeze every volatile input ONCE (see DeviceInfoSnap above). Allocation rides
  // under the DEVICE_INFO_MIN_HEAP_BLOCK entry guard (snapshot + send buffer, TASK-3652) so it cannot fail the
  // way the old contiguous cbuf could; the closure owns it via shared_ptr.
  auto snap = std::make_shared<DeviceInfoSnap>();
  auto live = std::make_shared<const DeviceInfoLive>();
  snap->st              = state;                         // en-bloc freeze of all state.*
  snap->wsClientCount   = webSocketSnapshotClients(snap->wsClients, 4, millis());   // TASK-3017
  snap->picEnabled      = isPICEnabled();
  snap->otDirectEnabled = isOTDirectEnabled();
  snap->hasOtCmd        = hasOTCommandInterface();
  snap->gatewayFirmware = isGatewayFirmware();
  snap->freeHeap        = platformFreeHeap();
  cmdQueueSnapshot(&snap->cq);
  snap->maxFreeBlock    = platformMaxFreeBlock();
  snap->heapMinFree     = platformMinFreeHeap();  // TASK-1017
  snap->ipc0StackMin    = platformIpcStackHighWater("ipc0");  // TASK-1865: bytes free at the low point, -1 = not found
  snap->ipc1StackMin    = platformIpcStackHighWater("ipc1");
  snap->psramFree       = (int32_t)ESP.getFreePsram();
  snap->internalFree    = (int32_t)heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
  snap->internalMaxBlk  = (int32_t)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL);
  snap->dramFree        = platformFreeDram();
  snap->fragPct         = getHeapFragmentation();
  snap->webhookTaskFailed = webhookTaskStartFailed();
  snap->pendingDiscoveryIds = countPendingDiscoveryIds();
  snap->rssi            = WiFi.RSSI();
  snap->cpuFreq         = platformCpuFreqMHz();
  snap->boardNm         = boardName();
  snap->hwTypeName      = hardwareTypeName();
  snap->hwModeName      = hardwareModeName();
  snap->netModeName     = networkModeName();
  snprintf_P(snap->compiled, sizeof(snap->compiled), PSTR("%s %s"), __DATE__, __TIME__);
  snprintf_P(snap->chipid,   sizeof(snap->chipid),   PSTR("%06X"), (unsigned int)platformChipId());
  strlcpy(snap->uptimeStr, upTime().c_str(),                 sizeof(snap->uptimeStr));
  strlcpy(snap->ip,        getActiveIP().c_str(),            sizeof(snap->ip));
  strlcpy(snap->mac,       getActiveMAC().c_str(),           sizeof(snap->mac));
  strlcpy(snap->ssid,      WiFi.SSID().c_str(),              sizeof(snap->ssid));
  strlcpy(snap->subnet,    WiFi.subnetMask().toString().c_str(),  sizeof(snap->subnet));
  strlcpy(snap->gateway,   WiFi.gatewayIP().toString().c_str(),   sizeof(snap->gateway));
  strlcpy(snap->dns1,      WiFi.dnsIP(0).toString().c_str(),      sizeof(snap->dns1));
  strlcpy(snap->dns2,      WiFi.dnsIP(1).toString().c_str(),      sizeof(snap->dns2));
  // TASK-1444: one consistent copy of the WiFi link record (event task writes it).
  wifiLinkSnapshot(&snap->wifiLink);
  {
    const WifiLinkRecord& wl = snap->wifiLink;
    wifiFormatBssid(snap->wifiApBssid, sizeof(snap->wifiApBssid), wl.joinedBssid);
    if (wl.bDropValid) {
      wifiFormatBssid(snap->wifiDropBssid, sizeof(snap->wifiDropBssid), wl.dropBssid);
      snap->wifiDropAgoSec         = (millis() - wl.iDropStartMs) / 1000;
      snap->wifiDropReasonName     = wifiReasonName(wl.iDropFirstReason);
      snap->wifiDropLastReasonName = wifiReasonName(wl.iDropLastReason);
    } else {
      snap->wifiDropBssid[0]       = '\0';
      snap->wifiDropAgoSec         = 0;
      snap->wifiDropReasonName     = "";
      snap->wifiDropLastReasonName = "";
    }
  }
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  strlcpy(snap->ethSubnet,  Ethernet.subnetMask().toString().c_str(),    sizeof(snap->ethSubnet));
  strlcpy(snap->ethGateway, Ethernet.gatewayIP().toString().c_str(),     sizeof(snap->ethGateway));
  strlcpy(snap->ethDns,     Ethernet.dnsServerIP().toString().c_str(),   sizeof(snap->ethDns));
  snap->ethBegins = ethBeginCalls;
  snap->ethDnsRenews = ethDnsRenewsTotal;
  snap->ethDnsLostAtSwitch = ethDnsLostAtSwitch;
  snap->ethLinkBlips = ethLinkBlips;
  snap->ethDnsFromGotIp = ethDnsFromGotIp;
  snap->ethDnsRestoreMs = ethDnsRestoreMs;
  snap->ethDeadArmed = linkDeadCheckArmed();
  linkDeadRecordSnapshot(&snap->ethDead);
  snap->ethWireHeld     = ethWireIsHeld();
  snap->ethDeadRestarts = ethDeadRestartCount();
  EthResetInfo chip;              // TASK-3740
  ethResetInfo(&chip);
  snap->ethChipResets   = chip.resets;
  snap->ethChipResetsOk = chip.succeeded;
  snap->ethChipTrigger  = chip.lastTrigger;
  snap->ethChipBad      = chip.badRegisters;
  // Its own small block, only on a unit with the chip: DeviceInfoSnap has no room left under its limit of 7168 B (TASK-3652).
  auto ethLog = std::make_shared<EthLog>();
  if (!ethLogCopy(ethLog.get())) ethLog.reset();
#else
  std::shared_ptr<int> ethLog;
#endif

  // DETERMINISM GATE (TASK-883): this closure MUST read ONLY snap->*, live->*, settings.* that only a user changes
  // (not the boiler power, which follows MsgID 15 of the boiler),
  // F()/PSTR literals, the set-once boot globals (sBootFlash/lastReset/flashMode),
  // chip-constant platform getters (platformCoreVersion/SdkVersion), and PURE
  // helpers fed frozen inputs (signal_quality_perc_quad/dBmtoQuality/
  // verifyOutcomeLabel/CCONOFF). NO live state.*, heap/uptime/RSSI/millis, WiFi.*/
  // Ethernet.*, countPendingDiscoveryIds, isPICEnabled, or cMsg — those would
  // shift a field's text width between window passes and corrupt the wire JSON.
  restSendChunked("application/json", [snap, live, ethLog](JsonEmit& je) {
    je.beginObject();                 // root {
    je.beginObject(F("device"));      // "device":{

    // --- Firmware & build identity ---
    je.field(F("author"), F("Robert van den Breemen"));
    je.field(F("fwversion"), _SEMVER_FULL);
    je.field(F("appelfsha256"), platformRunningAppSha());   // TASK-1983: constant per boot, so the chunked passes stay equal
    je.field(F("compiled"), snap->compiled);
    // ADR-113 stage 2 (TASK-754): picavailable removed; UI selects on hardware_type.
    if (snap->picEnabled) {
      je.field(F("picfwversion"), snap->st.pic.sFwversion);
      je.field(F("picdeviceid"), snap->st.pic.sDeviceid);
      je.field(F("picfwtype"), snap->st.pic.sType);
    }
    je.field(F("otdirectavailable"), snap->otDirectEnabled);
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
    if (snap->otDirectEnabled) {
      {
        const char* modeStr = "gateway";
        if (snap->st.otd.eMode == OTD_MODE_MONITOR) modeStr = "monitor";
        else if (snap->st.otd.eMode == OTD_MODE_BYPASS) modeStr = "bypass";
        else if (snap->st.otd.eMode == OTD_MODE_MASTER) modeStr = "master";
        else if (snap->st.otd.eMode == OTD_MODE_LOOPBACK) modeStr = "loopback";
        je.field(F("otdmode"), modeStr);
      }
      je.field(F("otdbypass"), snap->st.otd.bBypassActive);
      je.field(F("otdmonitor"), snap->st.otd.bMonitorMode);
      je.field(F("otdmaster"), snap->st.otd.bMasterMode);
      je.field(F("otdstepup"), snap->st.otd.bStepUpEnabled);
      je.field(F("otdthermostat"), snap->st.otd.bThermostatConnected);
      je.field(F("otdschedtotal"), snap->st.otd.iScheduleTotal);
      je.field(F("otdschedactive"), snap->st.otd.iScheduleActive);
      je.field(F("otdscheddisabled"), snap->st.otd.iScheduleDisabled);
      je.field(F("otdoverrides"), snap->st.otd.iOverrideCount);
      // TASK-1966: boiler line health (a request in flight, commands refused by a full ring)
      je.field(F("otdrequestactive"), snap->st.otd.bMasterRequestActive);
      je.field(F("otdcmdringdropped"), snap->st.otd.iCmdRingDropped);
      // TASK-1860: the PIC command set OT-Direct implements (also PR=X and the PR=A banner); absent on a PIC board,
      // where picfwversion is the real PIC's version.
      je.field(F("otdpiccompat"), otdPicCompatVersion());
    }
#endif

    // --- Platform & hardware identity ---
    je.field(F("platform"), F(PLATFORM_NAME));
    je.field(F("board"), snap->boardNm);
    je.field(F("hardware_type"), snap->hwTypeName);  // ADR-113: static board class for codepath selection
    je.field(F("has_output_pin"), live->outputPin);   // TASK-3120: false on the OTGW32 (no pad), the web UI hides the GPIO outputs
    je.field(F("hardwaremode"), snap->hwModeName);
    je.field(F("networkmode"), snap->netModeName);
    je.field(F("oledpresent"), snap->st.hw.bOLEDPresent);
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
    je.field(F("ethernetpresent"), snap->st.hw.bEthernetPresent);
    je.field(F("ethernetlink"), snap->st.net.bEthernetLink);
#endif

    // --- Network identity ---
    je.field(F("hostname"), settings.sHostname);
    je.field(F("ipaddress"), snap->ip);
    je.field(F("macaddress"), snap->mac);
    // Current WiFi network parameters (for DHCP-prefill in the UI). Available
    // on both ESP8266 and ESP32 via the standard WiFi API.
    je.field(F("wifi_current_subnet"),  snap->subnet);
    je.field(F("wifi_current_gateway"), snap->gateway);
    je.field(F("wifi_current_dns1"),    snap->dns1);
    je.field(F("wifi_current_dns2"),    snap->dns2);
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
    // Current Ethernet network parameters (for DHCP-prefill in the UI). Reported
    // via the EthernetESP32 library (frozen into the snapshot above).
    je.field(F("eth_current_subnet"),  snap->ethSubnet);
    je.field(F("eth_current_gateway"), snap->ethGateway);
    je.field(F("eth_current_dns"),     snap->ethDns);
    // TASK-3641: what the boot did with DHCP and DNS, readable without telnet (counters since boot).
    je.field(F("eth_begins"), snap->ethBegins);
    je.field(F("eth_dns_renews"), snap->ethDnsRenews);
    je.field(F("eth_dns_lost_at_switch"), snap->ethDnsLostAtSwitch);
    je.field(F("eth_link_blips"), snap->ethLinkBlips);
    je.field(F("eth_dns_from_gotip"), snap->ethDnsFromGotIp);   // TASK-3649
    je.field(F("eth_dns_restore_ms"), snap->ethDnsRestoreMs);
    // TASK-3628: dead verdicts on the wire, kept over a power cycle. With check "off" no verdict is possible: the
    // unit is not on the wire, or the gateway has not answered ping yet.
    je.field(F("eth_dead_check"), snap->ethDeadArmed ? F("armed") : F("off"));
    je.field(F("eth_wire_held"), snap->ethWireHeld);
    je.field(F("eth_dead_restarts"), snap->ethDeadRestarts);
    je.field(F("eth_chip_resets"), snap->ethChipResets);        // TASK-3740
    je.field(F("eth_chip_resets_ok"), snap->ethChipResetsOk);
    je.field(F("eth_chip_reset_trigger"), snap->ethChipTrigger);
    je.field(F("eth_chip_bad"), snap->ethChipBad);
    {
      char dead[LINK_DEAD_TEXT_SIZE] = "none";
      const bool have = linkDeadRecordValid(snap->ethDead);
      if (have) linkDeadEntryText(dead, sizeof(dead), snap->ethDead.first);
      je.field(F("eth_dead_first"), (const char *)dead);
      if (have) linkDeadEntryText(dead, sizeof(dead), snap->ethDead.latest);
      je.field(F("eth_dead_latest"), (const char *)dead);
      if (have && snap->ethDead.chip.state != LINK_CHIP_NONE) linkDeadChipText(dead, sizeof(dead), snap->ethDead.chip);
      else strlcpy(dead, "none", sizeof(dead));
      je.field(F("eth_dead_chip"), (const char *)dead);
    }
    if (ethLog) {   // TASK-3740 (ADR-382)
      char text[ETH_LOG_TEXT_SIZE];
      ethLogLinkText(text, sizeof(text), *ethLog);
      je.field(F("eth_link_log"), (const char *)text);
      ethLogRegisterText(text, sizeof(text), *ethLog);
      je.field(F("eth_chip_log"), (const char *)text);
      ethLogCableText(text, sizeof(text), *ethLog);   // TASK-3831
      je.field(F("eth_cable_log"), (const char *)text);
      ethLogTrafficText(text, sizeof(text), *ethLog);   // TASK-3790
      je.field(F("eth_traffic_log"), (const char *)text);
    }
#endif
    if (snap->st.net.bAPFallback) {   // TASK-2931: AP fallback in prerelease and stable builds
      je.field(F("ssid"), snap->st.net.sAPSSID);
      je.field(F("wifirssi"), 0);
      je.field(F("wifiquality"), 0);
      je.field(F("wifiquality_text"), F("AP Mode"));
      je.field(F("apfallback"), true);
    } else
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
    if (snap->st.net.eMode == NET_ETHERNET) {
      je.field(F("ssid"), F("Wired"));
      je.field(F("wifirssi"), 0);
      je.field(F("wifiquality"), 100);
      je.field(F("wifiquality_text"), F("Wired"));
    } else
#endif
    {
      je.field(F("ssid"), snap->ssid);
      je.field(F("wifirssi"), snap->rssi);
      je.field(F("wifiquality"), signal_quality_perc_quad(snap->rssi));
      je.field(F("wifiquality_text"), dBmtoQuality(snap->rssi));
    }
    // WiFi link record (TASK-1444, GH #682): always present, also while wired or in AP
    // fallback. The drop fields describe the last drop, field or self-caused
    // (wifi_drop_self); they stay 0, "" or false until the first drop. wifi_outages
    // counts field outages only.
    {
      const WifiLinkRecord& wl = snap->wifiLink;
      const bool dropped = wl.bDropValid;
      je.field(F("wifi_ap_bssid"),              snap->wifiApBssid);
      je.field(F("wifi_ap_channel"),            (uint32_t)wl.iJoinedChannel);
      je.field(F("wifi_outages"),               (uint32_t)wl.iOutages);
      je.field(F("wifi_disconnect_events"),     (uint32_t)wl.iDisconnectEvents);
      je.field(F("wifi_drop_bssid"),            snap->wifiDropBssid);
      je.field(F("wifi_drop_channel"),          (uint32_t)(dropped ? wl.iDropChannel : 0));
      je.field(F("wifi_drop_reason"),           (uint32_t)(dropped ? wl.iDropFirstReason : 0));
      je.field(F("wifi_drop_reason_name"),      snap->wifiDropReasonName);
      je.field(F("wifi_drop_last_reason"),      (uint32_t)(dropped ? wl.iDropLastReason : 0));
      je.field(F("wifi_drop_last_reason_name"), snap->wifiDropLastReasonName);
      je.field(F("wifi_drop_events"),           (uint32_t)(dropped ? wl.iDropEvents : 0));
      je.field(F("wifi_drop_down_sec"),         (uint32_t)(dropped ? wl.iDropDurationMs / 1000 : 0));
      je.field(F("wifi_drop_ago_sec"),          snap->wifiDropAgoSec);
      je.field(F("wifi_drop_self"),             dropped && wl.eDropSelf != WIFI_SELF_NONE);
    }

    // --- Time, NTP & uptime ---
    je.field(F("ntpenable"), settings.ntp.bEnable);
    je.field(F("ntptimezone"), settings.ntp.sTimezone);
    je.field(F("uptime"), snap->uptimeStr);
    je.field(F("lastreset"), lastReset);
    je.field(F("resetraw"), lastResetRaw);   // TASK-1904: "0xNN/0xNN" core 0 / core 1
    je.field(F("resetrawlabel"), platformResetRawLabel(platformResetRawCode(0)));
    je.field(F("extwdreset"), g_extWdResetAtBoot);   // TASK-1904: the external 0x26 watchdog reset this boot
    je.field(F("bootcount"), snap->st.uptime.iRebootCount);
    je.field(F("fsupdateincomplete"), live->fsIncomplete);  // TASK-1899: flag from the loop task, no LittleFS on async_tcp  // TASK-1495: last filesystem update interrupted: formatted and restored, web UI files missing until uploaded again

    // --- Connection status (MQTT, OTGW, thermostat, boiler) ---
    je.field(F("mqttconnected"), snap->st.mqtt.bConnected);
    // "otcommandinterface" names which OT interface is active, always one or the other, never both.
    if (snap->picEnabled)           je.field(F("otcommandinterface"), F("PIC"));
    else if (snap->otDirectEnabled) je.field(F("otcommandinterface"), F("OT-Direct"));
    else                            je.field(F("otcommandinterface"), F("None"));
    if (snap->hasOtCmd) {
      je.field(F("thermostatconnected"), snap->st.otBus.bThermostatState);
      je.field(F("boilerconnected"), snap->st.otBus.bBoilerState);
      je.field(F("otgwconnected"), snap->st.otBus.bOnline);
    }
    if (snap->picEnabled) {
      je.field(F("otgwmode"), !snap->gatewayFirmware ? "N/A" : snap->st.otBus.bGatewayModeKnown ? CCONOFF(snap->st.otBus.bGatewayMode) : "detecting");
    }
    je.field(F("otgwsimulation"), snap->st.debug.bOTGWSimulation);

    // --- Chip & CPU ---
    je.field(F("chipid"), snap->chipid);
    je.field(F("coreversion"), platformCoreVersion());
    je.field(F("sdkversion"),  platformSdkVersion());
    je.field(F("cpufreq"), snap->cpuFreq);

    // --- RAM / heap (free heap, largest block, fragmentation, tier transitions) ---
    je.field(F("freeheap"), snap->freeHeap);
    je.field(F("maxfreeblock"), snap->maxFreeBlock);
    // TASK-995: chip capabilities for the Debug screen — PSRAM presence + amount,
    // flash amount, internal-vs-PSRAM heap split, and a best-effort ESP32-S3 package
    // part number extrapolated from flash+PSRAM (FH<flash>R<psram> when PSRAM is
    // present = in-package flash + quad PSRAM; FN<flash> when absent). Labeled "est".
    je.field(F("psram_found"),    (int32_t)(psramFound() ? 1 : 0));
#if HAS_STATUS_PIXEL
    je.field(F("status_pixel_gpio"), (int32_t)statusPixelGpio());  // TASK-1221: 0 = no LOLIN pixel driven
#endif
    je.field(F("psram_size"),     (int32_t)ESP.getPsramSize());
    je.field(F("psram_free"),     snap->psramFree);
    je.field(F("flash_size"),     (int32_t)ESP.getFlashChipSize());
    je.field(F("internal_free"),  snap->internalFree);
    je.field(F("internal_maxblk"),snap->internalMaxBlk);
    je.field(F("dram_free"),      snap->dramFree);
    je.field(F("webhook_task_failed"), snap->webhookTaskFailed);   // TASK-3690: webhook or weather is on, its task could not start
    {
      const uint32_t flashMB = ESP.getFlashChipSize() / (1024UL * 1024UL);
      const uint32_t psramMB = ESP.getPsramSize()    / (1024UL * 1024UL);
      char chipEst[32];
      // ADR-357 item 8 (TASK-3529): the eFuse part name when the eFuse is known, else the size heuristic below.
      platformModuleName(chipEst, sizeof(chipEst));
      if (strcmp_P(chipEst, PSTR("unknown")) != 0) { /* eFuse value */ }
      else if (psramMB > 0) snprintf_P(chipEst, sizeof(chipEst), PSTR("ESP32-S3FH%luR%lu"), (unsigned long)flashMB, (unsigned long)psramMB);
      else             snprintf_P(chipEst, sizeof(chipEst), PSTR("ESP32-S3FN%lu"),     (unsigned long)flashMB);
      je.field(F("chip_model_est"), chipEst);
    }
    {
      // TASK-3529 (ADR-357 item 8): what the chip's eFuse says is inside its package. Unlike chip_model_est this
      // tells a WROOM module with external flash (ESP32-S3 / ESP32-S3R8) from in-package flash (S3FN8 / S3FH4R2).
      const PlatformModuleEfuse ef = platformReadModuleEfuse();
      char chipModel[24];
      platformModuleNameFrom(ef, chipModel, sizeof(chipModel));
      je.field(F("chip_model"),         chipModel);
      je.field(F("module_kind"),        platformModuleKindSlug(platformModuleKindFrom(ef)));
      je.field(F("efuse_pkg"),          (int32_t)ef.pkg);
      je.field(F("efuse_flash_cap"),    (int32_t)ef.flashCap);
      je.field(F("efuse_flash_vendor"), (int32_t)ef.flashVendor);
      je.field(F("efuse_psram_cap"),    (int32_t)ef.psramCap);
      je.field(F("efuse_psram_vendor"), (int32_t)ef.psramVendor);
    }
    je.field(F("hd_fragmentation_pct"), snap->fragPct);
    je.field(F("hd_enter_low"),        snap->st.heapdiag.iEnteredLowCount);
    je.field(F("hd_enter_warning"),    snap->st.heapdiag.iEnteredWarningCount);
    je.field(F("hd_enter_critical"),   snap->st.heapdiag.iEnteredCriticalCount);
    // TASK-1017: load-test instrumentation. min_max_block/min_free_heap/max_loop_gap_ms
    // already existed (telnet banner + dumpDebugInfo); mirrored here for the REST harness.
    // rest/webfile_inflight_hwm, tcp_active_pcbs, rest/webfile_503 are new counters,
    // reset alongside the other heapdiag fields by telnet 'z' (resetHeapWatermark).
    je.field(F("hd_min_max_block"),        snap->st.heapdiag.iMinMaxBlock);
    je.field(F("hd_parse_refused"),        live->parseRefused);   // TASK-3285
    je.field(F("hd_min_free_heap"),        snap->heapMinFree);
    je.field(F("hd_max_loop_gap_ms"),      snap->st.heapdiag.iMaxLoopGapMs);
    je.field(F("hd_rest_inflight_hwm"),    (uint32_t)snap->st.heapdiag.iRestInflightHwm);
    je.field(F("hd_webfile_inflight_hwm"), (uint32_t)snap->st.heapdiag.iWebfileInflightHwm);
    je.field(F("hd_webfile_queued"),       snap->st.heapdiag.iWebfileQueued);
    je.field(F("hd_webfile_admitted"),     snap->st.heapdiag.iWebfileAdmitted);
    je.field(F("hd_webfile_cancelled"),    snap->st.heapdiag.iWebfileCancelled);
    je.field(F("hd_webfile_timeout"),      snap->st.heapdiag.iWebfileTimeout);
    je.field(F("hd_webfile_max_wait_ms"),  snap->st.heapdiag.iWebfileMaxWaitMs);
    je.field(F("hd_webfile_pending"),      (uint32_t)snap->st.heapdiag.iWebfilePending);
    je.field(F("hd_webfile_pending_hwm"),  (uint32_t)snap->st.heapdiag.iWebfilePendingHwm);
    je.field(F("hd_tcp_active_pcbs"),      (uint32_t)snap->st.heapdiag.iTcpActivePcbs);
    je.field(F("hd_dip_free_heap"),        snap->st.heapdiag.iDipFreeHeap == 0xFFFFFFFF ? 0u : snap->st.heapdiag.iDipFreeHeap);
    je.field(F("hd_dip_max_block"),        snap->st.heapdiag.iDipMaxBlock);
    je.field(F("hd_boot_blk_prewifi"),     snap->st.heapdiag.iBootBlkPreWifi);    // TASK-3652
    je.field(F("hd_boot_blk_setupend"),    snap->st.heapdiag.iBootBlkSetupEnd);
    je.field(F("hd_dip_tx_bytes"),         snap->st.heapdiag.iDipTxBytes);
    je.field(F("hd_dip_tx_pcbs"),          (uint32_t)snap->st.heapdiag.iDipTxPcbs);
    je.field(F("hd_dip_active_pcbs"),      (uint32_t)snap->st.heapdiag.iDipActivePcbs);
    je.field(F("hd_dip_timewait_pcbs"),    (uint32_t)snap->st.heapdiag.iDipTimeWaitPcbs);
    je.field(F("hd_dip_files"),            (uint32_t)snap->st.heapdiag.iDipFiles);
    je.field(F("hd_dip_rest"),             (uint32_t)snap->st.heapdiag.iDipRest);
    je.field(F("hd_dip_ws"),               (uint32_t)snap->st.heapdiag.iDipWs);
    je.field(F("hd_dip_mqtt_queue"),       (uint32_t)snap->st.heapdiag.iDipMqttQueue);
    je.field(F("hd_dip_mqtt_tx_bytes"),    (uint32_t)snap->st.heapdiag.iDipMqttTxBytes);
    je.field(F("hd_mqtt_queue_hwm"),       (uint32_t)snap->st.heapdiag.iMqttQueueHwm);
    je.field(F("hd_pace_sat_no"),          live->paceSatNo);     // ADR-265 cut 1 counters since boot: refusals by the pacer (including the forced ones),
    je.field(F("hd_pace_sat_live"),        live->paceSatLive);   // and only the publishes the liveness bound let through anyway
    je.field(F("hd_pace_drip_no"),         live->paceDripNo);    // ADR-265 cut 2: discovery drip ticks the pacer made wait,
    je.field(F("hd_pace_drip_live"),       live->paceDripLive);  // and ticks the liveness bound let through anyway
    je.field(F("hd_pace_conn_no"),         live->paceConnNo);    // ADR-265 cut 3: connect portions the pacer refused (once per portion),
    je.field(F("hd_pace_conn_live"),       live->paceConnLive);  // and portions the 5 s bound let go without a yes
    je.field(F("hd_pace_ovr_no"),          live->paceOvrNo);     // ADR-265 cut 4: override sweep steps and hourly stats the pacer refused
    je.field(F("hd_pace_ovr_live"),        live->paceOvrLive);   // at least once (no), and the ones the 5 s bound let go (live)
    je.field(F("hd_pace_stats_no"),        live->paceStatsNo);
    je.field(F("hd_pace_stats_live"),      live->paceStatsLive);
    je.field(F("hd_ipc0_stack_min"),       snap->ipc0StackMin);   // TASK-1865 / ADR-225: IPC stack headroom
    je.field(F("hd_ipc1_stack_min"),       snap->ipc1StackMin);
    je.field(F("hd_ipc0_stack_min_hwdetect"), snap->st.heapdiag.iIpc0StackMinHwDetect);  // TASK-1870.1: boot phase
    je.field(F("hd_ipc1_stack_min_hwdetect"), snap->st.heapdiag.iIpc1StackMinHwDetect);
    je.field(F("hd_ack_low_min"),          snap->st.heapdiag.iAckLowMin == 0xFFFFFFFF ? 0u : snap->st.heapdiag.iAckLowMin);
    je.field(F("hd_ack_low_free_before"),  snap->st.heapdiag.iAckLowFreeBefore);
    je.field(F("hd_ack_low_hits"),         snap->st.heapdiag.iAckLowHits);
    je.field(F("hd_ack_low_files"),        (uint32_t)snap->st.heapdiag.iAckLowFiles);
    je.field(F("hd_rest_503"),             snap->st.heapdiag.iRest503Count);
    je.field(F("hd_rest_lowheap"),         snap->st.heapdiag.iRestLowHeapCount);
    je.field(F("hd_rest_lowheap_min_block"),  (uint32_t)(snap->st.heapdiag.iRestLowHeapCount ? snap->st.heapdiag.iRestLowHeapMinBlock : 0));
    je.field(F("hd_rest_lowheap_last_block"), (uint32_t)snap->st.heapdiag.iRestLowHeapLastBlock);
    je.field(F("hd_web_cut"),                 (uint32_t)snap->st.heapdiag.iWebCutCount);   // TASK-3710: answers that did not fit in memory
    je.field(F("hd_web_cut_last_free"),       (uint32_t)snap->st.heapdiag.iWebCutLastFree);
    je.field(F("hd_web_cut_last_dram_block"), (uint32_t)snap->st.heapdiag.iWebCutLastDramBlock);
    je.field(F("hd_webfile_503"),          snap->st.heapdiag.iWebfile503Count);
    je.field(F("hd_webconn_503"),          snap->st.heapdiag.iWebConn503Count);
    je.field(F("hd_weback_abort"),         snap->st.heapdiag.iWebAckAbortCount);

    // --- Flash, sketch & filesystem storage (values cached at boot by cacheBootFlashInfo) ---
    je.field(F("sketchsize"),       sBootFlash.sketchSize);
    je.field(F("freesketchspace"),  sBootFlash.freeSketchSpace);
    je.field(F("flashchipid"),      sBootFlash.flashChipId);
    je.field(F("flashchipsize"),    sBootFlash.flashChipSizeMB);
    je.field(F("flashchiprealsize"),sBootFlash.flashChipRealSizeMB);
    je.field(F("flashchipspeed"),   sBootFlash.flashChipSpeedMHz);
    je.field(F("flashchipmode"),    flashMode[sBootFlash.flashChipModeIdx < 4 ? sBootFlash.flashChipModeIdx : 4]);
    je.field(F("LittleFSsize"),     sBootFlash.littleFSSizeMB);
    // Firmware update path (TASK-1819): "direct" | "safeboot" | "usb", see
    // firmwareOtaPath(). The two flags below are its inputs and stay for the
    // /update page and scripts: app_ota_available = the running firmware takes
    // a firmware image itself (a spare OTA slot; false on every 4MB table, also
    // when firmware OTA works through safeboot), safeboot_available = the
    // ADR-191 safeboot updater is installed (firmware OTA via POST /safeboot).
    je.field(F("firmware_ota"),       firmwareOtaPath());
    je.field(F("partition_layout"),          partitionLayout());           // ADR-298: legacy | safeboot | safeboot2 | safeboot3 | unknown
    je.field(F("partition_layout_expected"), partitionLayoutExpected());
    je.field(F("settings_reboot_pending"), live->settingsReboot);   // TASK-3195: a settings.ini upload waits for a reboot
    je.field(F("app_ota_available"),  hasSpareAppOtaSlot());
    je.field(F("safeboot_available"), hasSafeboot());
    je.field(F("restart_needs_power_cut"), live->powerCut);   // TASK-3709: no restart or web update from the page
    je.field(F("wifi_stored"), live->wifiStored);   // TASK-3791: yes or no only, never the name

    // --- Reliability drops (heap-pressure side effects) ---
    je.field(F("hd_ws_drops"),         snap->st.heapdiag.iWsDropsTotal);
    je.field(F("hd_ws_alloc_fail"),   snap->st.heapdiag.iWsAllocFail);   // TASK-3119: broadcasts dropped on std::bad_alloc
    // TASK-3017: per /ws client (status connected / disconnecting / disconnected, queue length, seconds in that
    // status, seconds since connect) and the disconnect count; AsyncTCP's rx timeout closes a stuck client.
    je.field(F("hd_ws_disconnects"),   snap->st.heapdiag.iWsDisconnects);
    je.field(F("hd_ws_ack_abort"),     snap->st.heapdiag.iWsAckAbortCount);
    je.field(F("hd_ws_recovery_abort"), snap->st.heapdiag.iWsRecoveryAborts);   // TASK-3025, ADR-295: /ws connections aborted by the heap recovery (the ack-timeout aborts of ADR-189: hd_weback_abort)
    je.beginArray(F("ws_clients"));
    for (uint8_t i = 0; i < snap->wsClientCount; i++) {
      je.beginObject();
      je.field(F("id"),           snap->wsClients[i].id);
      je.field(F("status"),       snap->wsClients[i].status);
      if (snap->wsClients[i].queueLen != 0xFFFF) je.field(F("queue_len"), (uint32_t)snap->wsClients[i].queueLen);
      je.field(F("status_age_s"), snap->wsClients[i].statusAgeS);
      je.field(F("age_s"),        snap->wsClients[i].ageS);
      je.endObject();
    }
    je.endArray();
    je.field(F("hd_mqtt_drops"),       snap->st.heapdiag.iMqttDropsTotal);
    // TASK-1439: PIC commands dropped after OTGW_CMD_RETRY tries.
    je.field(F("cmd_dropped"),         snap->st.pic.iCmdDropped);
    // TASK-1573: the PIC command queue (rule 6). cmdq_valid=false when its lock was busy for this request.
    je.field(F("cmdq_valid"),          snap->cq.valid);
    je.field(F("cmdq_depth"),          (uint32_t)snap->cq.depth);
    je.field(F("cmdq_oldest"),         snap->cq.oldest);
    je.field(F("cmdq_oldest_age_ms"),  snap->cq.oldestAgeMs);
    je.field(F("cmdq_inflight"),       snap->cq.inflight);
    je.field(F("cmdq_prio_slot"),      (int32_t)(snap->cq.prioSlot == 0xFF ? -1 : snap->cq.prioSlot));
    je.field(F("cmdq_sent"),           snap->cq.sent);
    je.field(F("cmdq_retried"),        snap->cq.retried);
    je.field(F("cmdq_rejected"),       snap->cq.rejected);
    je.field(F("cmdq_prio_timeouts"),  snap->cq.prioTimeouts);
    // TASK-1571 measurement: echo latency of the outstanding command (ms buckets <10,<20,<50,<100,<200,<500,<1000,timeout)
    je.field(F("cmdq_echo_count"),     snap->cq.echo.count);
    je.field(F("cmdq_echo_timeouts"),  snap->cq.echo.timeouts);
    je.field(F("cmdq_echo_min_ms"),    snap->cq.echo.minMs);
    je.field(F("cmdq_echo_max_ms"),    snap->cq.echo.maxMs);
    je.field(F("cmdq_echo_avg_ms"),    snap->cq.echo.count ? snap->cq.echo.sumMs / snap->cq.echo.count : 0u);
    je.beginArray(F("cmdq_echo_hist"));
    for (int b = 0; b < 8; b++) je.value(snap->cq.echo.hist[b]);
    je.endArray();

    // --- MQTT Discovery telemetry (ADR-062 / TASK-349 / TASK-361) ---
    je.field(F("disc_published_topics"),     snap->st.discovery.iPublishedTopicCount);
    je.field(F("disc_pending_ids"),          (uint32_t)snap->pendingDiscoveryIds);
    je.field(F("disc_verify_runs"),          snap->st.discovery.iVerifyRunCount);
    je.field(F("disc_republish_triggered"),  snap->st.discovery.iRepublishTriggeredCount);
    je.field(F("disc_last_missing"),         (uint32_t)snap->st.discovery.iLastMissingCount);
    je.field(F("disc_last_orphan"),          (uint32_t)snap->st.discovery.iLastOrphanCount);
    je.field(F("disc_last_outcome"),         verifyOutcomeLabel(snap->st.discovery.eLastOutcome));
    je.field(F("hd_drip_burst_skip"),        snap->st.heapdiag.iDripActiveBurstSkipCount);
    je.field(F("hd_drip_cooldown_skip"),     snap->st.heapdiag.iDripCooldownSkipCount);
    je.field(F("hd_drip_slowmode"),          snap->st.heapdiag.iDripSlowModeCount);
    je.field(F("perf_sat_status_total_ms"),     snap->st.restperf.satStatus.iLastTotalMs);
    je.field(F("perf_sat_status_send_ms"),      snap->st.restperf.satStatus.iLastSendMs);
    je.field(F("perf_sat_status_render_ms"),    snap->st.restperf.satStatus.iLastRenderMs);
    je.field(F("perf_sat_status_chunks"),       snap->st.restperf.satStatus.iLastChunkCount);
    je.field(F("perf_device_info_total_ms"),    snap->st.restperf.deviceInfo.iLastTotalMs);
    je.field(F("perf_device_info_send_ms"),     snap->st.restperf.deviceInfo.iLastSendMs);
    je.field(F("perf_device_info_render_ms"),   snap->st.restperf.deviceInfo.iLastRenderMs);
    je.field(F("perf_device_info_chunks"),      snap->st.restperf.deviceInfo.iLastChunkCount);
    je.field(F("perf_device_info_max_ms"),      snap->st.restperf.deviceInfo.iMaxTotalMs);
    je.field(F("perf_device_info_samples"),     snap->st.restperf.deviceInfo.iSampleCount);
    je.field(F("perf_settings_total_ms"),       snap->st.restperf.settings.iLastTotalMs);
    je.field(F("perf_settings_send_ms"),        snap->st.restperf.settings.iLastSendMs);
    je.field(F("perf_settings_render_ms"),      snap->st.restperf.settings.iLastRenderMs);
    je.field(F("perf_settings_chunks"),         snap->st.restperf.settings.iLastChunkCount);

    je.endObject();                   // close "device"
    je.endObject();                   // close root
  });
  const uint32_t totalMs = millis() - startMs;
  restPerfCommit(REST_PERF_DEVICE_INFO, totalMs);
  RESTDebugTf(PSTR("REST PERF device/info total=%lums send=%lums render=%lums chunks=%lu\r\n"),
              (unsigned long)state.restperf.deviceInfo.iLastTotalMs,
              (unsigned long)state.restperf.deviceInfo.iLastSendMs,
              (unsigned long)state.restperf.deviceInfo.iLastRenderMs,
              (unsigned long)state.restperf.deviceInfo.iLastChunkCount);

} // sendDeviceInfoV2()

//=======================================================================
// Sends health status as JSON object (map format)
// Returns: {"health": {"status": "UP", "uptime": "...", ...}}
void sendHealth()
{
  // TASK-1865: no filesystem access here. The mount check and the write probe run on the loop task
  // (loopLittleFSStatus(), helperStuff.ino); this handler runs on async_tcp and only reports the result.

  // ADR-141 / TASK-885: streaming JsonEmit replaces the JsonDocument path.
  // Booleans emit as real JSON booleans (the old hand-rolled map quoted them
  // via CBOOLEAN). uptime/networkmode copy into the sink immediately.
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.beginObject(F("health"));      // "health":{
    je.field(F("status"),         (LittleFSmounted && !fsWriterWriteFailed()) ? "UP" : "DEGRADED");   // TASK-2020: a failed write too
    je.field(F("uptime"),         upTime());
    je.field(F("heap"),           platformFreeHeap());
    je.field(F("psram_maxblk"),   (uint32_t)(platformHasPsram() ? heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM) : 0));   // TASK-3429, ADR-313 verification 4: largest free PSRAM block, 0 without PSRAM
    je.field(F("rest_max_inflight"), (uint32_t)restAdvertisedInflight());   // ADR-300 B2 (TASK-3230): how many API calls the web UI may keep in flight right now: the base cap (a prerelease build: its restcap override) while the memory rule admits, else 1
    je.field(F("networkmode"),    networkModeName());
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
    je.field(F("wifirssi"),       (int32_t)((state.net.eMode == NET_ETHERNET) ? 0 : WiFi.RSSI()));
#else
    je.field(F("wifirssi"),       (int32_t)WiFi.RSSI());
#endif
    je.field(F("mqttconnected"),  state.mqtt.bConnected);
    je.field(F("otgwconnected"),  state.otBus.bOnline);
    // Two-link OT model + gateway MODE for the v2 connectivity map. Mirror of the
    // already-proven /api/v2/device/info emitter (sendDeviceInfoV2): the UI needs
    // thermostat and boiler as INDEPENDENT links (bOnline alone can't tell "boiler
    // not answering" from "thermostat not asking"), the active OT interface so it
    // can pick the two-link (PIC) vs single-bus (OT-Direct) presentation, and the
    // gateway/monitor MODE which is a setting, not a health state.
    if (hasOTCommandInterface()) {
      je.field(F("thermostatconnected"), state.otBus.bThermostatState);
      je.field(F("boilerconnected"),     state.otBus.bBoilerState);
      // Per-link recency for the v2 connectivity degraded/stale state (ADR-155):
      // seconds since the last frame from each side, -1 when never seen since boot.
      // Only the PIC/OT-frame parser stamps these; on OT-Direct they stay -1 and the
      // UI keeps its bOnline two-link fallback (additive fields per ADR-019).
      time_t otNow = time(nullptr);   // epoch source used across the firmware (NTP-set system clock); now() is TimeLib, not in scope here
      je.field(F("thermostat_age_s"), state.otBus.tThermostatLastSeen ? (int32_t)(otNow - state.otBus.tThermostatLastSeen) : (int32_t)-1);
      je.field(F("boiler_age_s"),     state.otBus.tBoilerLastSeen     ? (int32_t)(otNow - state.otBus.tBoilerLastSeen)     : (int32_t)-1);
    }
    if (isPICEnabled())           je.field(F("otcommandinterface"), F("PIC"));
    else if (isOTDirectEnabled()) je.field(F("otcommandinterface"), F("OT-Direct"));
    else                          je.field(F("otcommandinterface"), F("None"));
    if (isPICEnabled()) {
      je.field(F("otgwmode"), !isGatewayFirmware() ? "N/A" : state.otBus.bGatewayModeKnown ? CCONOFF(state.otBus.bGatewayMode) : "detecting");
      // TASK-1128: the web interface selects the diagnose screen on this value,
      // and device/info is fetched once per page load. Riding along on the 15 s
      // health poll is what lets a PIC reflash be noticed without a reload, and
      // it costs no extra request, which matters under ADR-165's parallelism cap.
      je.field(F("picfwtype"), state.pic.sType);
    }
    je.field(F("ntpenable"),      settings.ntp.bEnable);
    // TASK-1915: the SIMULATION badge reads these from this poll instead of a /api/v2/simulate call after every
    // health poll. Same values as sendSimulationStatus(); the file flag is kept by the loop task (TASK-1899).
    je.field(F("simulation_active"), state.debug.bOTGWSimulation);
    je.field(F("simulation_source"), LittleFSsimFilePresent ? "file" : "builtin");
    je.field(F("littlefsMounted"), LittleFSmounted.load());
#if HAS_REMOTE_TELEMETRY
    {   // TASK-2901 poc.21: this poll still answers when telnet and device/info do not
      RemoteTelemetryHealth rt;
      remoteTelemetryHealthRead(rt);
      je.beginObject(F("remote_telemetry"));
      je.field(F("enabled"), rt.enabled);
      je.field(F("svc"), (uint32_t)rt.svc);
      je.field(F("capturing"), rt.capturing);
      je.field(F("connects"), rt.connects);
      je.field(F("connect_fails"), rt.connectFails);
      je.field(F("heap_skips"), rt.heapSkips);
      je.field(F("sent"), rt.sent);
      je.field(F("failed"), rt.failed);
      je.field(F("duplicates"), rt.duplicates);
      je.field(F("last_status"), rt.lastStatus);
      je.field(F("conn_heap"), rt.connHeap);
      je.field(F("conn_block"), rt.connBlock);
      je.field(F("conn_psram"), rt.connPsram);
      je.field(F("fail_heap"), rt.failHeap);
      je.field(F("fail_block"), rt.failBlock);
      je.field(F("evicted"), rt.evicted);
      je.field(F("dropped"), rt.dropped);                  // TASK-2937
      je.field(F("store_stack_free"), rt.storeStackFree);  // ADR-417: 0 = no store task, staging waits for the uploads
      je.field(F("store_max_us"), rt.storeMaxUs);
      je.field(F("refused_lost"), rt.refusedLost);         // TASK-3363
      je.field(F("tls_refused"), rt.tlsRefused);           // TASK-3001
      je.field(F("id"), (const char *)rt.id);               // TASK-3010: the telemetry ID
      je.field(F("ring_bytes"), rt.ringCap);                // ADR-315: the one outage buffer (replaces queue_slots)
      je.field(F("ring_entries"), rt.ringEntries);
      je.field(F("stopped"), rt.stopped);                  // TASK-3213: stopped by the collection point
      je.field(F("blocked"), rt.blocked);                  // ADR-317: blocked (403 otgw-blocked) wins over stopped in the UI
      je.field(F("poll_minutes"), rt.pollMinutes);         // ADR-317: the asking period of a paused, blocked or stopped unit
      je.field(F("ring_refused"), (uint32_t)rt.ringWhy);   // ADR-315 decision 9: 0 ok, 1 below the 256 KB floor, 2 allocation failed
      je.field(F("ring_unsent"), rt.ringUnsent);
      je.field(F("optin"), (uint32_t)rt.optin);        // TASK-2937: 0 off, 1 on, 2 never asked
      je.field(F("ask"), rt.ask);                      // TASK-3092 (ADR-299): the web UI shows the consent dialog
      je.field(F("consent_ver"), (uint32_t)rt.consentVer);   // ADR-302 decision 1: the consent text version agreed to, 0 = never
      je.field(F("consent_at"), rt.consentAt);               // unix seconds of that Yes, 0 = unknown
      je.field(F("state"), !rt.enabled ? "off" : rt.svc == 1 ? "connected" : (rt.svc == 2 || rt.svc == 3) ? "error" : "connecting");
      je.field(F("lost_lock"), rt.lostLock);          // TASK-3092: lost items by reason since boot
      je.field(F("lost_full"), rt.lostFull);
      je.field(F("lost_cut"), rt.lostCut);
      je.field(F("loc_sync_fail"), rt.locSyncFail);   // TASK-3341 (ADR-337)
      je.field(F("psram"), rt.psram);
      je.field(F("maxblock"), platformMaxFreeBlock());
      je.field(F("min_free"), platformMinFreeHeap());
      je.endObject();
    }
#endif
    je.endObject();                   // close "health"
    je.endObject();                   // close root
  }
  restFinalize();

} // sendHealth()

//=======================================================================
// Sends latest stored abnormal reboot/crash diagnostics if available.
// Returns: {"crashlog":{"available":true,"summary":"...","details":"..."}}
void sendDeviceCrashLog()
{
  char crashSummary[160] = {0};
  char crashDetails[REBOOT_LOG_LINE_MAX] = {0};   // a 16-frame core-dump line (TASK-1538)
  // TASK-3168: from the RAM cache; reading /reboot_log.txt here would be a flash read on the async_tcp task
  bool hasCrashLog = crashLogCacheGet(crashSummary, sizeof(crashSummary), crashDetails, sizeof(crashDetails));

  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.beginObject(F("crashlog"));    // "crashlog":{
    je.field(F("available"), hasCrashLog);
    je.field(F("summary"),   hasCrashLog ? crashSummary : "");
    je.field(F("details"),   hasCrashLog ? crashDetails : "");
    je.endObject();                   // close "crashlog"
    je.endObject();                   // close root
  }
  restFinalize();
}

//=======================================================================
// GET /api/v2/device/coredump (TASK-1560, ADR-210). Admin route (ADR-056): the dump holds task
// stacks and heap fragments, so it sits behind the same checkHttpAuth() as the other admin routes.
// Streams the stored ESP32 core dump (ELF; decode offline with esp-coredump against the matching
// .elf) as an attachment. The body is read from flash by the response filler in the chunk sizes the
// server asks for, never buffered: no copy of the 64 KB partition exists in RAM.
// The attachment is named after the dump's own app ELF SHA256 (otgw-coredump-app-<first 9 hex>.bin) and
// the full string the dump carries goes in X-Coredump-App-Sha256: the stored dump is usually from an
// older build than the running one, so the running githash would name the wrong .elf. Without a
// readable summary the name is plain otgw-coredump.bin.
// 404 when no valid dump is stored.
void sendDeviceCoreDump()
{
  if (!checkHttpAuth()) return;
  const size_t dumpSize = platformCoreDumpSize();
  if (dumpSize == 0) { sendApiError(404, F("No core dump stored")); return; }
  if (!currentRequest || g_responseSent) return;

  char appSha[65];   // 64 hex digits + NUL: the longest SHA-256 the summary could hold
  const bool haveSha = platformCoreDumpAppSha(appSha, sizeof(appSha));
  char disp[WEB_HEADER_VALUE_LEN];
  if (haveSha) snprintf_P(disp, sizeof(disp), PSTR("attachment; filename=\"otgw-coredump-app-%.9s.bin\""), appSha);
  else         strlcpy_P(disp, PSTR("attachment; filename=\"otgw-coredump.bin\""), sizeof(disp));
  webPushHeader(F("Content-Disposition"), disp);
  webPushHeader(F("Cache-Control"), F("no-store"));
  if (haveSha) webPushHeader(F("X-Coredump-App-Sha256"), appSha);
  webPushHeader(F("X-Running-App-Sha256"), platformRunningAppSha());   // TASK-1983: same prefix = a dump of this build

  AsyncWebServerResponse* resp = currentRequest->beginResponse(
      String(F("application/octet-stream")), dumpSize,
      [](uint8_t* buf, size_t maxLen, size_t index) -> size_t {
        return platformCoreDumpRead(index, buf, maxLen);   // 0 at the end of the image ends the body
      });
  if (!resp) { sendApiBusyLowHeap(); return; }
  webApplyHeaders(resp);
  currentRequest->send(resp);
  g_responseSent = true;
}


//=======================================================================
// TASK-1666: local diagnostic recording routes (TASK-2984, ADR-268: from the remote telemetry recorder's ring).
//
// {"recording":{"state":"recording|stopped|refused","enabled":b,"active":b,"reason":"","psram":b,"format":"otgwmix1",
//   "block_size":n,"ring_blocks":n,"ring_bytes":n,"has_data":b,"oldest_seq":"n","newest_seq":"n","dropped":n,"exact":b}}
// From the remote telemetry recorder's local ring (TASK-2907, ADR-268): block = a record, seq = the record seq (as
// text: 64 bit). enabled = the persisted DiagRecordingOn flag (resumes at boot); active = the ring is being written;
// reason is set when the last start was refused; exact is false when the ring's lock was busy.
#if HAS_REMOTE_TELEMETRY
static void diagEmitStatus(JsonEmit& je)
{
  RemoteTelemetryLocalStatus c;
  remoteTelemetryLocalStatusRead(c);
  const bool refused = !c.active && c.lastStart != DIAG_START_OK && c.lastStart != DIAG_START_ALREADY;
  je.beginObject(F("recording"));
  je.field(F("state"),       c.active ? "recording" : (refused ? "refused" : "stopped"));
  je.field(F("enabled"),     settings.diag.bRecordingOn);
  je.field(F("active"),      c.active);
  je.field(F("reason"),      refused ? diagStartReasonText((DiagStartResult)c.lastStart) : "");
  je.field(F("psram"),       c.psram);
  je.field(F("format"),      "otgwmix1");
  je.field(F("block_size"),  (uint32_t)rtel::REC_MAX_BYTES);
  je.field(F("ring_blocks"), c.entries);
  je.field(F("ring_bytes"),  c.capBytes);
  je.field(F("has_data"),    c.hasData);
  char so[24], sn[24];                          // seq is 64-bit (boot epoch << 20): as text, so no client rounds it
  snprintf_P(so, sizeof(so), PSTR("%llu"), (unsigned long long)c.oldest);
  snprintf_P(sn, sizeof(sn), PSTR("%llu"), (unsigned long long)c.newest);
  je.field(F("oldest_seq"),  (const char*)so);
  je.field(F("newest_seq"),  (const char*)sn);
  je.field(F("dropped"),     c.dropped);
  je.field(F("exact"),       c.exact);
  je.endObject();
}

void sendDiagRecordingStatus()
{
  sendCorsOriginHeader();
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    diagEmitStatus(je);
    je.endObject();
  }
  restFinalize();
}

// POST/PUT /api/v2/diag/recording/start|stop -> {"ok":b,"result":"started|already_running|refused|stopped|lock_busy",
// "reason":"","recording":{...status...}}. A refused start is HTTP 200 with ok:false: the refusal is
// a normal answer of the start rule (free heap below 5120 B), not a request error.
void sendDiagRecordingControl(bool start)
{
  bool ok;
  const char* result;
  const char* reason = "";
  if (start) {
    const DiagStartResult r = recordingStart();
    ok = (r == DIAG_START_OK || r == DIAG_START_ALREADY);
    result = (r == DIAG_START_OK) ? "started" : (r == DIAG_START_ALREADY) ? "already_running" : "refused";
    if (!ok) reason = diagStartReasonText(r);
  } else {
    ok = recordingStop();
    result = ok ? "stopped" : "lock_busy";
  }
  sendCorsOriginHeader();
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.field(F("ok"),     ok);
    je.field(F("result"), result);
    je.field(F("reason"), reason);
    diagEmitStatus(je);
    je.endObject();
  }
  restFinalize();
}

// TASK-2907: GET /api/v2/diag/recording in this env: the "OTGWMIX1" file of RecRing.h, chunked (its length is not
// known up front while records keep arriving). The header first, then the ring's records oldest first; a fill never
// waits for the ring's lock. ?since=<seq> starts at the first record at or after seq.
static void sendRemoteTelemetryDownload(uint64_t since)
{
  // The ring tracks one partially streamed entry. Hold the download slot for
  // the lifetime of the response, including errors and client disconnects.
  static std::atomic<bool> downloading{false};
  if (downloading.exchange(true)) { sendApiBusy(F("recording download already in progress")); return; }
  struct Dl {
    ~Dl() { downloading.store(false); }
    rtel::RingCursor cur;
    uint8_t hdr[200];
    size_t hdrLen = 0, hdrSent = 0;
  };
  auto dl = std::make_shared<Dl>();
  dl->cur.nextSeq = since;
  uint8_t* h = dl->hdr;
  size_t n = 0;
  memcpy(h, "OTGWMIX1", 8); n = 8;
  h[n++] = 1; h[n++] = 0;                         // version 1
  n += 2;                                         // header length, patched below
  const char* texts[3] = {_SEMVER_FULL, _VERSION_GITHASH, remoteTelemetryUidText()};
  for (const char* t : texts) {
    size_t l = strlen(t);
    if (l > 60) l = 60;
    h[n++] = (uint8_t)l;
    memcpy(h + n, t, l);
    n += l;
  }
  h[10] = (uint8_t)n; h[11] = (uint8_t)(n >> 8);
  dl->hdrLen = n;
  sendCorsOriginHeader();
  webPushHeader(F("Content-Disposition"), F("attachment; filename=\"otgw-recording.otgwmix\""));
  webPushHeader(F("Cache-Control"), F("no-store"));
  AsyncWebServerResponse* resp = currentRequest->beginChunkedResponse(
      String(F("application/octet-stream")),
      [dl](uint8_t* buf, size_t maxLen, size_t) -> size_t {
        if (dl->hdrSent < dl->hdrLen) {
          size_t k = dl->hdrLen - dl->hdrSent;
          if (k > maxLen) k = maxLen;
          memcpy(buf, dl->hdr + dl->hdrSent, k);
          dl->hdrSent += k;
          return k;
        }
        return remoteTelemetryLocalFill(dl->cur, buf, maxLen);   // DIAG_FILL_TRY_AGAIN when busy, 0 at the end
      });
  if (!resp) { sendApiBusyLowHeap(); return; }
  webApplyHeaders(resp);
  currentRequest->send(resp);
  g_responseSent = true;
}

// GET /api/v2/diag/recording[?since=<seq>]. A recorder that never ran or is empty gives a valid file without records.
void sendDiagRecordingDownload()
{
  if (!currentRequest || g_responseSent) return;
  uint64_t since = 0;
  if (hasArgCompat("since")) since = strtoull(argCompat("since"), nullptr, 10);
  if (platformMaxFreeBlock() < 8192) { sendApiBusyLowHeap(); return; }
  sendRemoteTelemetryDownload(since);
}
#endif   // HAS_REMOTE_TELEMETRY: the recording routes (TASK-2984, ADR-268)

//=======================================================================
// GET /api/v2/pic/settings
// Returns the cached PIC settings last queried via PR= commands.
// Triggers a new readout cycle (one PR= every 3s, ~45s full cycle).
// Empty string means "not yet queried" (or not supported by this firmware version).
// Source: Schelte Bron's OTGW firmware docs (https://otgw.tclcode.com/firmware.html)
void sendPICsettings()
{
  requestPICsettingsReadout();  // re-read all settings from PIC, also with a port 25238 client connected
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                   // root {
    je.beginObject(F("pic_settings"));  // "pic_settings":{
    // Active settings
    je.field(F("setpoint_override"),   state.picSettings.sSetpointOverride);
    je.field(F("setback"),             state.picSettings.sSetback);
    je.field(F("dhw_override"),        state.picSettings.sDhwOverride);
    // Hardware configuration
    je.field(F("gpio"),                state.picSettings.sGpio);
    je.field(F("gpio_states"),         state.picSettings.sGpioStates);
    je.field(F("led"),                 state.picSettings.sLed);
    je.field(F("tweaks"),              state.picSettings.sTweaks);
    je.field(F("temp_sensor"),         state.picSettings.sTempSensor);
    je.field(F("smart_power"),         state.picSettings.sSmartPower);
    je.field(F("thermostat_detect"),   state.picSettings.sThermostatDetect);
    // Diagnostics
    je.field(F("builddate"),           state.picSettings.sBuilddate);
    je.field(F("clock_mhz"),           state.picSettings.sClockMHz);
    je.field(F("reset_cause"),         state.picSettings.sResetCause);
    je.field(F("standalone_interval"), state.picSettings.sStandaloneInterval);
    je.field(F("voltage_ref"),         state.picSettings.sVoltageRef);
    je.endObject();                     // close "pic_settings"
    je.endObject();                     // close root
  }
  restFinalize();
} // sendPICsettings()

#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
//=======================================================================
// Sends OT-direct (OTGW32) runtime status as JSON map.
// Parallel to sendPICsettings() — exposes OTGW32-specific diagnostics.
// Returns: {"otdirect_status":{"bypass":false,"stepup":true,...}}
void sendOTDirectStatus()
{
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                     // root {
    je.beginObject(F("otdirect_status")); // "otdirect_status":{
    // Operating mode
    {
      const char* modeStr = "gateway";
      if (state.otd.eMode == OTD_MODE_MONITOR) modeStr = "monitor";
      else if (state.otd.eMode == OTD_MODE_BYPASS) modeStr = "bypass";
      else if (state.otd.eMode == OTD_MODE_MASTER) modeStr = "master";
      else if (state.otd.eMode == OTD_MODE_LOOPBACK) modeStr = "loopback";
      je.field(F("mode"), modeStr);
    }
    // Hardware state
    je.field(F("bypass"),       state.otd.bBypassActive);
    je.field(F("stepup"),       state.otd.bStepUpEnabled);
    je.field(F("monitor_mode"), state.otd.bMonitorMode);
    je.field(F("master_mode"),  state.otd.bMasterMode);
    // Thermostat connectivity
    je.field(F("thermostat_connected"), state.otd.bThermostatConnected);
    // Schedule statistics
    je.field(F("schedule_total"),    state.otd.iScheduleTotal);
    je.field(F("schedule_active"),   state.otd.iScheduleActive);
    je.field(F("schedule_disabled"), state.otd.iScheduleDisabled);
    // Override status
    je.field(F("overrides_active"), state.otd.iOverrideCount);
    // OT bus state
    je.field(F("ot_online"),   state.otBus.bOnline);
    je.field(F("thermostat"),  state.otBus.bThermostatState);
    je.field(F("boiler"),      state.otBus.bBoilerState);
    // TASK-184: flame ratio metrics
    je.field(F("flame_duty_pct"), (int32_t)getFlameRatioDuty());
    {
      char freqBuf[8];
      dtostrf(getFlameRatioFreq(), 1, 1, freqBuf);
      je.field(F("flame_cycles_per_hour"), freqBuf);  // kept as a quoted string (dtostrf output)
    }
    je.endObject();                       // close "otdirect_status"
    je.endObject();                       // close root
  }
  restFinalize();
} // sendOTDirectStatus()
#endif

//=======================================================================
void sendPICFlashStatus()
{
  // Minimal PIC flash status endpoint for polling during flash
  // Returns: {"flashstatus":{"flashing":true|false,"progress":0-100,"filename":"...","error":"..."}}
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                  // root {
    je.beginObject(F("flashstatus"));  // "flashstatus":{
    je.field(F("flashing"), state.flash.bPICactive);
    je.field(F("progress"), state.flash.iPICprogress);
    je.field(F("filename"), state.flash.sPICfile);
    je.field(F("error"),    state.flash.sError);
    je.endObject();                    // close "flashstatus"
    je.endObject();                    // close root
  }
  restFinalize();
} // sendPICFlashStatus()

//=======================================================================
void sendPICUpdateCheck()
{
  // On-demand PIC firmware update check.
  // Only called when the user opens the PIC firmware tab — never on a timer.
  //
  // TASK-865.14: the outbound HTTP HEAD to otgw.tclcode.com is BLOCKING and this
  // handler runs on the AsyncTCP task (ADR-132). Running it here froze all HTTP +
  // the ADR-133 WebSocket for the request's duration. Instead this endpoint is a
  // pure STATUS QUERY: it kicks a fresh check only from the IDLE state and returns
  // the cached result + a status flag. The loop()-context worker
  // (handlePendingPicHttp) performs the outbound HTTP. The frontend re-polls while
  // status=="checking".
  //
  // The result is sticky for the rest of this boot once it lands (READY/ERROR), so
  // a plain poll never re-hits the server. To force a fresh outbound check (the
  // original "re-check on every tab open" behaviour) the caller passes ?recheck=1,
  // which resets the cache to IDLE so the kick below re-queues exactly one check.
  bool havePic = (strcmp_P(state.pic.sDeviceid, PSTR("unknown")) != 0 && state.pic.sDeviceid[0] != '\0');

  if (havePic && hasArgCompat("recheck") && state.pic.iUpdateCheck != PIC_UPDATE_CHECKING) {
    state.pic.iUpdateCheck = PIC_UPDATE_IDLE;   // explicit re-check request
  }

  // Kick off a fresh check only from IDLE. queuePicUpdateCheck() flips the state to
  // CHECKING (and is a no-op returning false if a PIC HTTP job is already pending),
  // so READY and ERROR are both stable and reportable below — no re-queue per poll.
  if (havePic && state.pic.iUpdateCheck == PIC_UPDATE_IDLE) {
    queuePicUpdateCheck();
  }

  const char *latest = (state.pic.iUpdateCheck == PIC_UPDATE_READY) ? state.pic.sLatestFw : "";
  bool updateAvailable = (state.pic.iUpdateCheck == PIC_UPDATE_READY &&
                          latest[0] != '\0' &&
                          strcmp(latest, state.pic.sFwversion) != 0);

  // status: "ready" | "checking" | "error" | "unavailable"
  const char *status;
  if (!havePic)                                         status = "unavailable";
  else if (state.pic.iUpdateCheck == PIC_UPDATE_READY)  status = "ready";
  else if (state.pic.iUpdateCheck == PIC_UPDATE_ERROR)  status = "error";
  else                                                  status = "checking";

  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.beginObject(F("pic_update"));  // "pic_update":{
    je.field(F("current"),          state.pic.sFwversion);
    je.field(F("latest"),           latest);
    je.field(F("update_available"), updateAvailable);
    je.field(F("status"),           status);
    je.endObject();                   // close "pic_update"
    je.endObject();                   // close root
  }
  restFinalize();
} // sendPICUpdateCheck()

//=======================================================================
void sendFilesystemHashCheck()
{
  // Read the hash stored in LittleFS and compare with the compiled-in firmware hash.
  // Uses the cached getFilesystemHash() — safe to call from an HTTP handler.
  const char* fsHash = getFilesystemHash();
  bool match = (fsHash[0] != '\0' &&
                strcasecmp(fsHash, _VERSION_GITHASH) == 0);
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                       // root {
    je.beginObject(F("filesystem_check"));  // "filesystem_check":{
    je.field(F("match"),   match);
    je.field(F("fw_hash"), _VERSION_GITHASH);
    je.field(F("fs_hash"), fsHash);
    je.endObject();                         // close "filesystem_check"
    je.endObject();                         // close root
  }
  restFinalize();
} // sendFilesystemHashCheck()

//=======================================================================
void sendFlashStatus()
{
  // Unified flash status endpoint - minimal response with only fields used by frontend
  // Returns: {"flashstatus":{"flashing":bool,"pic_flashing":bool,"pic_progress":0-100,"pic_filename":"...","pic_error":"..."}}
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                  // root {
    je.beginObject(F("flashstatus"));  // "flashstatus":{
    je.field(F("flashing"), isFlashing());
    if (isPICEnabled()) {
      je.field(F("pic_flashing"), state.flash.bPICactive);
      je.field(F("pic_progress"), state.flash.iPICprogress);
      je.field(F("pic_filename"), state.flash.sPICfile);
      je.field(F("pic_error"),    state.flash.sError);
    }
    je.endObject();                    // close "flashstatus"
    je.endObject();                    // close root
  }
  restFinalize();
} // sendFlashStatus()


//=======================================================================
void sendDeviceTimeV2() 
{
  char buf[50];

  time_t now = time(nullptr);
  //Timezone based devtime
  TimeZone myTz =  timezoneManager.createForZoneName(CSTR(settings.ntp.sTimezone));
  ZonedDateTime myTime = ZonedDateTime::forUnixSeconds64(now, myTz);
  snprintf_P(buf, sizeof(buf), PSTR("%04d-%02d-%02d %02d:%02d:%02d"), myTime.year(), myTime.month(), myTime.day(), myTime.hour(), myTime.minute(), myTime.second());

  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();                 // root {
    je.beginObject(F("devtime"));     // "devtime":{
    je.field(F("dateTime"),       buf);
    je.field(F("epoch"),          (int32_t)now);
    je.field(F("message"),        getStatusMessageText());
    je.field(F("psmode"),         state.otBus.bPSmode);
    je.field(F("otgwsimulation"), state.debug.bOTGWSimulation);
    je.field(F("freeheap"),       platformFreeHeap());
    je.field(F("maxfreeblock"),   platformMaxFreeBlock());
    // TASK-995: PSRAM presence/amount + internal-vs-PSRAM heap split (Debug screen + the
    // PSRAM-aware BLE default). Mirrors the device/info snapshot branch.
    je.field(F("psram_found"),    (int32_t)(psramFound() ? 1 : 0));
    je.field(F("psram_size"),     (int32_t)ESP.getPsramSize());
    je.field(F("psram_free"),     (int32_t)ESP.getFreePsram());
    je.field(F("internal_free"),  (int32_t)heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
    je.field(F("internal_maxblk"),(int32_t)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL));
    je.field(F("networkmode"),    networkModeName());
    je.field(F("ipaddress"),      getActiveIP());  // TASK-759: live active-transport IP for the header indicator
    if (state.net.bAPFallback) {   // TASK-2931: AP fallback in prerelease and stable builds
      je.field(F("apfallback"),  true);
      je.field(F("wifiquality"), (int32_t)0);
    } else
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
    if (state.net.eMode == NET_ETHERNET) {
      je.field(F("wifiquality"), (int32_t)100);
    } else
#endif
    {
      je.field(F("wifiquality"), (int32_t)signal_quality_perc_quad(WiFi.RSSI()));
    }
    je.endObject();                   // close "devtime"
    je.endObject();                   // close root
  }
  restFinalize();

} // sendDeviceTimeV2()

//=======================================================================
// What /api/v2/settings shows and the firmware changes by itself: read once per answer, before the first piece (see DeviceInfoLive).
struct SsidText {
  char s[33];
  SsidText() { strlcpy(s, WiFi.SSID().c_str(), sizeof(s)); }   // empty while WiFi is not connected
};
struct DeviceSettingsLive {
  const SsidText ssid;
  const bool    telemetryOn     = rtel::effectiveOptin(remoteTelemetryOptIn(), platformHasPsram()) == 1;
  const bool    telemetryAsked  = remoteTelemetryOptIn() != 2;
  const bool    otDirectUi      = isOTDirectUiExposed();
  const bool    ethernetPresent = state.hw.bEthernetPresent;
  const bool    satEnabled      = settings.sat.bEnabled;
  const bool    satSimulation   = settings.sat.bSimulation;
  const float   targetTemp      = settings.sat.fTargetTemp;
  const float   curveCoeff      = settings.sat.fHeatingCurveCoeff;
  const float   boilerCapacity  = settings.sat.fBoilerCapacity;
  const float   boilerMinPower  = settings.sat.fBoilerMinPower;
  const float   thermalCoeff    = settings.sat.fThermalCoeff;
  const int     heatingMode     = settings.sat.iHeatingMode;
  const int     ventSetpoint    = settings.otd.iVentSetpoint;
  const statshare::Live stats{_SEMVER_FULL};
};
// TASK-3023: explicit prototype after the type, for the .ino auto-prototype gate (test_ino_prototype_hoisting.py, TASK-3494):
// the builder's own prototype stands above the struct and names DeviceSettingsLive before it is declared.
static void emitDeviceSettings(JsonEmit& je, const struct DeviceSettingsLive* live, const char* only);

// Writes the settings of GET /api/v2/settings (TASK-3023). only = nullptr: all of them. only = a setting key, in any case: nothing but the
// value of that setting, as text, for sendStoredSatSetting() below. One function for both, so that the list is in flash once.
// "const struct", because the generated prototype of this function stands above the struct.
static void emitDeviceSettings(JsonEmit& je, const struct DeviceSettingsLive* live, const char* only)
{
    auto justValue = [&](const __FlashStringHelper* name, const char* text) {
      if (strcasecmp_P(only, reinterpret_cast<PGM_P>(name)) == 0) je.field(F("value"), text);
    };
    auto addStr = [&](const __FlashStringHelper* name, const char* value, const char* type, int maxlen) {
      if (only) { justValue(name, value); return; }
      je.beginObject(name);
      je.field(F("value"),  value);
      je.field(F("type"),   type);
      je.field(F("maxlen"), (int32_t)maxlen);
      je.endObject();
    };
    auto addInt = [&](const __FlashStringHelper* name, int32_t value, const char* type, int minValue, int maxValue) {
      if (only) { char b[12]; snprintf_P(b, sizeof(b), PSTR("%ld"), (long)value); justValue(name, b); return; }
      je.beginObject(name);
      je.field(F("value"), value);
      je.field(F("type"),  type);
      je.field(F("min"),   (int32_t)minValue);
      je.field(F("max"),   (int32_t)maxValue);
      je.endObject();
    };
    // TASK-1359: min/max are floats so a fractional bound (0.1) reaches the UI; whole bounds stay integers.
    auto addBound = [&](const __FlashStringHelper* key, float b) {
      if (b == (float)(int32_t)b) je.field(key, (int32_t)b);
      else {
        // TASK-1941: 2 decimals unless that loses the bound (satthermalcoeff min 0.005 printed as 0)
        const float c = b * 100.0f;
        je.field(key, b, fabsf(c - roundf(c)) > 0.001f ? 3 : 2);
      }
    };
    auto addNum = [&](const __FlashStringHelper* name, const char* numStr, const char* type, float minValue, float maxValue) {
      if (only) { justValue(name, numStr); return; }
      je.beginObject(name);
      je.fieldRaw(F("value"), numStr);  // raw number token, exact digits
      je.field(F("type"),  type);
      addBound(F("min"), minValue);
      addBound(F("max"), maxValue);
      je.endObject();
    };
    auto addBool = [&](const __FlashStringHelper* name, bool value, const char* type) {
      if (only) { justValue(name, value ? "true" : "false"); return; }
      je.beginObject(name);
      je.field(F("value"), value);
      je.field(F("type"),  type);
      je.endObject();
    };

    addStr(F("hostname"), CSTR(settings.sHostname), "s", 32);
  addStr(F("ssid"), live->ssid.s, "r", 32);
  addBool(F("mqttenable"), settings.mqtt.bEnable, "b");
  addStr(F("mqttbroker"), CSTR(settings.mqtt.sBroker), "s", 32);
  addInt(F("mqttbrokerport"), settings.mqtt.iBrokerPort, "i", 0, 65535);
  addStr(F("mqttuser"), CSTR(settings.mqtt.sUser), "s", 32);
  char mqttPasswordPlaceholder[sizeof("password=100")];
  snprintf_P(mqttPasswordPlaceholder,
             sizeof(mqttPasswordPlaceholder),
             PSTR("password=%u"),
             static_cast<unsigned>(strnlen(settings.mqtt.sPasswd, sizeof(settings.mqtt.sPasswd))));
  addStr(F("mqttpasswd"), mqttPasswordPlaceholder, "p", 100);
  addStr(F("mqtttoptopic"), CSTR(settings.mqtt.sTopTopic), "s", 15);
  addStr(F("mqtthaprefix"), CSTR(settings.mqtt.sHaprefix), "s", 20);
  // mqttharebootdetection is deprecated (ADR-174) and no longer offered in the UI. It stays in
  // knownSettings and in the settings file so existing configs and older clients still load.
  addStr(F("mqttuniqueid"), CSTR(settings.mqtt.sUniqueid), "s", 20);
  addBool(F("mqttotmessage"), settings.mqtt.bOTmessage, "b");
  addBool(F("mqttonchangepublishing"), settings.mqtt.bOnChangePublishing, "b");
  addInt(F("mqttinterval"), settings.mqtt.iInterval, "i", 0, 3600);
  addBool(F("mqttseparatesources"), settings.mqtt.bSeparateSources, "b");
  addBool(F("mqtthaforceupdate"), settings.mqtt.bHaForceUpdate, "b");   // TASK-3581 (GH #708)
  addBool(F("mqttuselegacyottopics"), settings.mqtt.bUseLegacyOtTopics, "b");
  addBool(F("legacyport25238enabled"), settings.mqtt.bLegacyPort25238Enabled, "b");
  addBool(F("ntpenable"), settings.ntp.bEnable, "b");
  addStr(F("ntptimezone"), CSTR(settings.ntp.sTimezone), "s", 50);
  addStr(F("ntphostname"), CSTR(settings.ntp.sHostname), "s", 50);
  addBool(F("ntpsendtime"), settings.ntp.bSendtime, "b");
  addBool(F("ledblink"), settings.bLEDblink, "b");
  addBool(F("darktheme"), settings.bDarkTheme, "b");
  addBool(F("nightlyrestart"), settings.bNightlyRestart, "b");
  addBool(F("telnetenabled"), settings.bTelnetEnabled, "b");   // TASK-1644
  addInt(F("nightlyrestarthour"), (int)settings.iRestartHour, "i", 0, 23);
#if HAS_RUNTIME_HW_DETECT
  // ADR-127/157 combo: persisted hardware-mode selector
  // (0=auto, 1=pic/S3 Mini, 2=otdirect, 3=pic/S3 Mini Pro).
  addInt(F("boardmode"), (int)settings.iBoardMode, "i", 0, 4);
#endif
  addBool(F("ui_onboarded"), settings.ui.bOnboarded, "b");
  addBool(F("sat_onboarded"), settings.ui.bSatOnboarded, "b");   // TASK-1012: SAT onboarding wizard persist flag
  addBool(F("updatecheck"), settings.ui.bUpdateCheck, "b");            // TASK-2023: the browser checks GitHub for a newer release
  addBool(F("updatecheckasked"), settings.ui.bUpdateCheckAsked, "b");  // TASK-2023: hidden flag, the one-time question was answered
  addBool(F("updatecheckbeta"), settings.ui.bUpdateCheckBeta, "b");    // TASK-2023: stable builds are also told about betas
  addBool(F("ui_locationoptout"), settings.ui.bLocationOptOut, "b");   // TASK-3227: hidden flag, the user chose not to use a location
#if HAS_REMOTE_TELEMETRY
  // TASK-2937: the remote telemetry opt-in lives in NVS (not settings.ini); default off. "asked" = the user chose once,
  // "psram" = the upload is possible on this board (ADR-218). The web UI shows the question and the switch from these.
  addBool(F("remotetelemetry"), live->telemetryOn, "b");   // TASK-3214: off without PSRAM
  addBool(F("remotetelemetryasked"), live->telemetryAsked, "b");
  addBool(F("remotetelemetrypsram"), platformHasPsram(), "b");
#endif
  // TASK-3835 (ADR-401): the registration. All three are left out while NVS is not read or cannot be read; the page then asks and sends nothing.
  if (live->stats.share != statshare::SHARE_UNREAD) {
    // TASK-3955 (ADR-431): on only after a yes to the question of now. Never answered, or only before 2.0.2: off, and not asked yet.
    addBool(F("statistics"), live->stats.share == statshare::SHARE_ON, "b");
    addBool(F("statisticsasked"), live->stats.share != statshare::SHARE_NEVER, "b");
    addStr(F("statisticsreported"), live->stats.reported, "r", 32);   // written only by the page after a registration, never by hand
  }
  addBool(F("gpiosensorsenabled"), settings.sensors.bEnabled, "b");
  addBool(F("gpiosensorslegacyformat"), settings.sensors.bLegacyFormat, "b");
  addInt(F("gpiosensorspin"), settings.sensors.iPin, "i", 0, SETTING_GPIO_MAX);   // TASK-1686
  addInt(F("gpiosensorsinterval"), settings.sensors.iInterval, "i", 5, 65535);
  addBool(F("s0counterenabled"), settings.s0.bEnabled, "b");
  addInt(F("s0counterpin"), settings.s0.iPin, "i", -1, SETTING_GPIO_MAX);        // TASK-1686; TASK-3120: -1 = not set (the OTGW32 default until the DI pad is confirmed)
  addInt(F("s0counterdebouncetime"), settings.s0.iDebounceTime, "i", 0, 1000);
  addInt(F("s0counterpulsekw"), settings.s0.iPulsekw, "i", 1, 5000);
  addInt(F("s0counterinterval"), settings.s0.iInterval, "i", 5, 65535);
  addBool(F("gpiooutputsenabled"), settings.outputs.bEnabled, "b");
  addInt(F("gpiooutputspin"), settings.outputs.iPin, "i", 0, SETTING_GPIO_MAX);  // TASK-1686
  addInt(F("gpiooutputstriggerbit"), settings.outputs.iTriggerBit, "i", 0, 15);
  addBool(F("otgwcommandenable"), settings.picBoot.bEnable, "b");
  addStr(F("otgwcommands"), CSTR(settings.picBoot.sCommands), "s", 128);
  addBool(F("pictempsensor"), settings.picBoot.bTempSensor, "b");   // TASK-1940
  addBool(F("webhookenable"), settings.webhook.bEnabled, "b");
  addStr(F("webhookurlon"), CSTR(settings.webhook.sURLon), "s", 100);
  addStr(F("webhookurloff"), CSTR(settings.webhook.sURLoff), "s", 100);
  addInt(F("webhooktriggerbit"), settings.webhook.iTriggerBit, "i", 0, 15);
  addStr(F("webhookpayload"), CSTR(settings.webhook.sPayload), "s", 200);
  addStr(F("webhookcontenttype"), CSTR(settings.webhook.sContentType), "s", 31);
  // --- SAT settings ---
  addBool(F("satenabled"), live->satEnabled, "b");
  addInt(F("satsystem"), settings.sat.iHeatingSystem, "i", 0, 2);  // 0=auto,1=radiators,2=underfloor
  addInt(F("satroomsource"), settings.sat.iRoomSource, "i", 0, SAT_ROOMSRC_MAX);  // TASK-3011: 0 auto,1 thermostat,2 external,3 ble,4 areas
  addInt(F("satsource"), settings.sat.iHeatingSource, "i", 0, 3);  // 0=auto,1=gas_boiler,2=heat_pump,3=hybrid (TASK-891.8)
  addInt(F("sathpcycle"), settings.sat.iHpCycleSeconds, "i", 1800, 10800);  // heat-pump PWM cycle length: 1800=2/hr, 2400=1.5/hr, 3600=1/hr (TASK-1557) or 10800=3 h (experimental on/off heat pump, TASK-1542); the setter snaps to one of the four
  addInt(F("satmanufacturer"), settings.sat.iManufacturer, "i", 0, SAT_MFR_COUNT - 1);
  {
    char tmpBuf[8];
    dtostrf(live->targetTemp, 1, 1, tmpBuf);
    addNum(F("sattargettemp"), tmpBuf, "f", 5, 30);
    dtostrf(settings.sat.fTargetTempStep, 1, 1, tmpBuf);
    addNum(F("sattempstep"), tmpBuf, "f", 0.1, 1.0);
    dtostrf(live->curveCoeff, 1, 1, tmpBuf);
    addNum(F("satcoefficient"), tmpBuf, "f", 0.1f, 5.0f);   // TASK-1359: the setter clamps 0.1-5.0
  }
  addInt(F("satinterval"), settings.sat.iControlInterval, "i", 10, 300);
  addBool(F("satexternaltemp"), settings.sat.bUseExternalTemp, "b");
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fPresetComfort, 1, 1, tmpBuf);
    addNum(F("satpresetcomfort"), tmpBuf, "f", 15, 28);
    dtostrf(settings.sat.fPresetEco, 1, 1, tmpBuf);
    addNum(F("satpreseteco"), tmpBuf, "f", 10, 22);
    dtostrf(settings.sat.fPresetAway, 1, 1, tmpBuf);
    addNum(F("satpresetaway"), tmpBuf, "f", 5, 18);
  }
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fPresetSleep, 1, 1, tmpBuf);
    addNum(F("satpresetsleep"), tmpBuf, "f", 5, 25);
    dtostrf(settings.sat.fPresetActivity, 1, 1, tmpBuf);
    addNum(F("satpresetactivity"), tmpBuf, "f", 5, 20);
    dtostrf(settings.sat.fPresetHome, 1, 1, tmpBuf);
    addNum(F("satpresethome"), tmpBuf, "f", 10, 25);
  }
  addInt(F("satmaxmodulation"), settings.sat.iMaxRelModulation, "i", 0, 100);
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fPwmSwitchMargin, 1, 1, tmpBuf);   // TASK-1888
    addNum(F("satpwmswitchmargin"), tmpBuf, "f", 0.5f, 5.0f);
  }
  // --- SAT Weather settings (Task #50) ---
  addBool(F("satweatherenable"), settings.sat.bWeatherEnable, "b");
  {
    char tmpBuf[12];
    // TASK-3341 (ADR-336): the location lives in settings.location. Both key pairs are returned: the new pair, and the old pair for
    // a client from before the change (a POST under either name sets the same value).
    dtostrf(settings.location.fLat, 1, 4, tmpBuf);
    addNum(F("locationlat"), tmpBuf, "f", -90, 90);
    addNum(F("satweatherlat"), tmpBuf, "f", -90, 90);
    dtostrf(settings.location.fLon, 1, 4, tmpBuf);
    addNum(F("locationlon"), tmpBuf, "f", -180, 180);
    addNum(F("satweatherlon"), tmpBuf, "f", -180, 180);
  }
  addInt(F("satweatherinterval"), settings.sat.iWeatherInterval, "i", 300, 3600);
  // --- SAT Power/Energy settings (Task #45) ---
  {
    char tmpBuf[8];
    dtostrf(live->boilerCapacity, 1, 1, tmpBuf);
    addNum(F("satboilercapacity"), tmpBuf, "f", 1, 100);
    dtostrf(settings.sat.fDhwCapacity, 1, 1, tmpBuf);
    addNum(F("satdhwcapacity"), tmpBuf, "f", 0, 100);
    dtostrf(live->boilerMinPower, 1, 1, tmpBuf);   // TASK-3730: 0 = unknown
    addNum(F("satboilerminpower"), tmpBuf, "f", 0, 100);
  }
  // --- SAT Preset Sync settings (Task #46) ---
  addBool(F("satpresetsync"), settings.sat.bPresetSync, "b");
  addStr(F("satpresetsynctopic"), CSTR(settings.sat.sPresetSyncTopic), "s", 64);
  // --- SAT Simulation settings (Task #37) ---
  addBool(F("satsimulation"), live->satSimulation, "b");
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fSimHeatRate, 1, 2, tmpBuf);
    addNum(F("satsimheatrate"), tmpBuf, "f", 0.01f, 5.0f);
    dtostrf(settings.sat.fSimCoolRate, 1, 2, tmpBuf);
    addNum(F("satsimcoolrate"), tmpBuf, "f", 0.01f, 5.0f);
  }
  // --- SAT Thermal Drop Learning (Task #21) ---
  {
    char tmpBuf[8];
    dtostrf(live->thermalCoeff, 1, 4, tmpBuf);
    addNum(F("satthermalcoeff"), tmpBuf, "f", 0.005f, 0.3f);
  }
  // --- SAT Solar Gain settings (Task #23) ---
  addBool(F("satsolargain"), settings.sat.bSolarGainEnable, "b");
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fSolarMinRiseRate, 1, 1, tmpBuf);
    addNum(F("satsolarminrise"), tmpBuf, "f", 0.1f, 5.0f);
    dtostrf(settings.sat.fSolarSetpointOffset, 1, 1, tmpBuf);
    addNum(F("satsolaroffset"), tmpBuf, "f", 0.5f, 10.0f);
  }
  // --- SAT Summer Simmer settings (Task #24) ---
  addBool(F("satsummersimmer"), settings.sat.bSummerSimmer, "b");
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fSummerThreshold, 1, 1, tmpBuf);
    addNum(F("satsummerthreshold"), tmpBuf, "f", 5, 35);
  }
  addInt(F("satsummerminhours"), settings.sat.iSummerMinHours, "i", 1, 48);
  // --- SAT Multi-area settings (Task #25) ---
  addBool(F("satmultiarea"), settings.sat.bMultiArea, "b");
  addInt(F("satmultiareacount"), settings.sat.iMultiAreaCount, "i", 0, 4);
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fAreaWeight[0], 1, 2, tmpBuf);
    addNum(F("satareaweight0"), tmpBuf, "f", 0, 10);
    dtostrf(settings.sat.fAreaWeight[1], 1, 2, tmpBuf);
    addNum(F("satareaweight1"), tmpBuf, "f", 0, 10);
    dtostrf(settings.sat.fAreaWeight[2], 1, 2, tmpBuf);
    addNum(F("satareaweight2"), tmpBuf, "f", 0, 10);
    dtostrf(settings.sat.fAreaWeight[3], 1, 2, tmpBuf);
    addNum(F("satareaweight3"), tmpBuf, "f", 0, 10);
  }
  // --- SAT Python parity settings (Task #82) ---
  addInt(F("satsensormaxage"), (int32_t)settings.sat.iSensorMaxAgeS, "i", 60, 86400);
  addBool(F("saterrormon"), settings.sat.bErrorMonitoring, "b");
  addInt(F("satheatingmode"), live->heatingMode, "i", 0, 1);
  addInt(F("satcyclesperhour"), settings.sat.iCyclesPerHour, "i", 3, 4);
  addInt(F("satafterstop"), settings.sat.iAfterStop, "i", 0, 1);   // TASK-3738: 0 PWM, 1 continuous
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fValveOffset, 1, 2, tmpBuf);
    addNum(F("satvalveoffset"), tmpBuf, "f", -1, 1);
  }
  addBool(F("satsolarfreezeint"), settings.sat.bSolarFreezeIntegral, "b");
  // PV-surplus setpoint boost (TASK-640)
  addBool(F("satpvboostenabled"),        settings.sat.bPvBoostEnabled, "b");
  addInt(F("satpvboostthresholdw"),     (int32_t)settings.sat.iPvBoostThresholdW, "i", 100, 10000);
  addInt(F("satpvboostholds"),          (int32_t)settings.sat.iPvBoostHoldS, "i", 30, 600);
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fPvBoostDeltaC, 1, 2, tmpBuf);
    addNum(F("satpvboostdeltac"), tmpBuf, "f", 0.5f, 5.0f);
  }
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fPvBoostMaxIndoorC, 1, 2, tmpBuf);
    addNum(F("satpvboostmaxindoorc"), tmpBuf, "f", 18, 28);
  }
  addInt(F("satpvboostmaxdurationmin"), (int32_t)settings.sat.iPvBoostMaxDurationMin, "i", 30, 1440);
  addInt(F("satpvsurplusmaxage"),       (int32_t)settings.sat.iPvSurplusMaxAgeS, "i", 60, 86400);   // TASK-3771
  // --- SAT settings newly exposed over REST (TASK-933 Phase 2) ---
  // updateSetting() dispatch + writeSettings persistence already exist for all of
  // these; these GET lines + the knownSettings[] tokens complete the round-trip.
  addBool(F("satovershootprotection"), settings.sat.bOvershootProtection, "b");
  addBool(F("satpushsetpoint"),   settings.sat.bPushSetpoint, "b");
  addBool(F("satfollowthermostat"), settings.sat.bFollowThermostat, "b");
  addBool(F("satcurveselftune"), settings.sat.bCurveSelfTune, "b");   // TASK-1525
  addBool(F("satfireplace"), settings.sat.bFireplaceMode, "b");
  addBool(F("satmqttfallback"), settings.sat.bMqttFallback, "b");
  addInt(F("satconfirmtimeout"), settings.sat.iConfirmTimeoutMin, "i", 0, 240);   // ADR-439: 1 is stored as 2
  addBool(F("satwindowdetect"),   settings.sat.bWindowDetection, "b");
  addInt (F("satwindowminsec"),   settings.sat.iWindowMinOpenSec, "i", 10, 600);
  addInt (F("satflushtreshold"),  settings.sat.iSatFlushThresholdH, "i", 1, 720);
  // DHW: two distinct flags. bDhwEnabled (standalone control) vs bDhwEnable
  // (HW= master; updateSetting 957-970 queues a PIC HW= command on write).
  addBool(F("satdhwenabled"),     settings.sat.bDhwEnabled, "b");
  addBool(F("satdhwenable"),      settings.sat.bDhwEnable, "b");
  // Multi-zone PID (Task #233)
  addInt (F("satzonecount"),      settings.sat.iZoneCount, "i", 0, 4);
  addInt (F("satzonetimeout"),    settings.sat.iZoneTimeoutS, "i", 30, 3600);
  // DS18B20 sensor-to-area mapping (TASK-587): 16-hex Dallas addresses
  addStr (F("satsensorarea0"),    CSTR(settings.sat.sSensorArea[0]), "s", 17);
  addStr (F("satsensorarea1"),    CSTR(settings.sat.sSensorArea[1]), "s", 17);
  addStr (F("satsensorarea2"),    CSTR(settings.sat.sSensorArea[2]), "s", 17);
  addStr (F("satsensorarea3"),    CSTR(settings.sat.sSensorArea[3]), "s", 17);
  {
    char tmpBuf[8];
    dtostrf(settings.sat.fDhwSetpoint,             1, 1, tmpBuf); addNum(F("satdhwsetpoint"),      tmpBuf, "f", 0, SAT_DHW_SETPOINT_MAX);
    dtostrf(settings.sat.fMaxTSetUser,             1, 1, tmpBuf); addNum(F("satmaxsetpoint"),      tmpBuf, "f", 0, SAT_MAXTSET_MAX);
    dtostrf(settings.sat.fMinStartSetpoint,        1, 1, tmpBuf); addNum(F("satminstartsetpoint"), tmpBuf, "f", SAT_MINSTART_MIN, SAT_MINSTART_MAX);   // TASK-3269
    dtostrf(settings.sat.fFlameOffOffset,          1, 1, tmpBuf); addNum(F("satflameoffset"),      tmpBuf, "f", 0, 30);
    dtostrf(settings.sat.fFlowOffset,              1, 1, tmpBuf); addNum(F("satflowoffset"), tmpBuf, "f", 0.5f, 10.0f);
    dtostrf(settings.sat.fModSupDelay,             1, 1, tmpBuf); addNum(F("satmodsupdelay"),      tmpBuf, "f", 0, 120);
    dtostrf(settings.sat.fModSupOffset,            1, 1, tmpBuf); addNum(F("satmodsupoffset"),     tmpBuf, "f", 0, 5);
    dtostrf(settings.sat.fMinPressure,             1, 2, tmpBuf); addNum(F("satminpressure"),      tmpBuf, "f", 0, 3);
    dtostrf(settings.sat.fMaxPressure,             1, 2, tmpBuf); addNum(F("satmaxpressure"),      tmpBuf, "f", 1, 4);
    dtostrf(settings.sat.fMaxPressureDrop,         1, 2, tmpBuf); addNum(F("satmaxpressdrop"), tmpBuf, "f", 0.05f, 2.0f);
    dtostrf(settings.sat.fSolarMinElevation,       1, 1, tmpBuf); addNum(F("satsolarminelev"),     tmpBuf, "f", -10, 45);
    dtostrf(settings.sat.fBoilerRatedKW,           1, 1, tmpBuf); addNum(F("satboilerratedkw"),    tmpBuf, "f", 0, 200);
    dtostrf(settings.sat.fBoilerEfficiency,        1, 2, tmpBuf); addNum(F("satboilerefficiency"), tmpBuf, "f", 0.5f, 1.0f);
    dtostrf(settings.sat.fMinConsumption,          1, 2, tmpBuf); addNum(F("satminconsumption"),   tmpBuf, "f", 0, 8);
    dtostrf(settings.sat.fMaxConsumption,          1, 2, tmpBuf); addNum(F("satmaxconsumption"),   tmpBuf, "f", 0, 8);
  }
#if HAS_SAT_BLE
  // --- SAT BLE Sensor settings (Task #20). TASK-742: gated on HAS_SAT_BLE. ---
  addBool(F("satbleenable"), settings.sat.bBleEnable, "b");
  addBool(F("satbleriskack"), settings.sat.bBleRiskAck, "b");
  addBool(F("satblefailover"), settings.sat.bBleFailover, "b");
  addStr(F("satblemac"), CSTR(settings.sat.sBleMAC), "s", 17);
  addStr(F("satblenameprefix"), CSTR(settings.sat.sBleNamePrefix), "s", 23);   // TASK-1231
  addBool(F("satblenamefilteringest"), settings.sat.bBleNameFilterIngest, "b");  // TASK-1231
  addInt(F("satbleinterval"), settings.sat.iBleInterval, "i", 10, 300);
#endif
#if defined(HAS_DIRECT_OT) && HAS_DIRECT_OT
  // --- OT-Direct settings (only outside PIC mode) ---
  // The combo links OT-Direct in for every board mode. In PIC mode (board mode 1/3 or a
  // live PIC) the keys are left out, so the web UI shows no OT-Direct category (TASK-1719).
  // settings.ini keeps the values; POST still accepts the keys.
  if (live->otDirectUi) {
    addInt(F("otdmode"), settings.otd.iMode, "i", 0, 4);
    addBool(F("otdautodetect"), settings.otd.bAutoDetect, "b");
    {
      char tmpBuf[8];
      dtostrf(settings.otd.fSetbackTemp, 1, 1, tmpBuf);
      addNum(F("otdsetbacktemp"), tmpBuf, "f", 1, 30);
    }
    addBool(F("otdenableslave"), settings.otd.bEnableSlave, "b");
    addBool(F("otdsummermode"), settings.otd.bSummerMode, "b");
    addBool(F("otdfailsafe"), settings.otd.bFailSafe, "b");
    addInt(F("otdmsginterval"), settings.otd.iMsgInterval, "i", 100, 1275);
    addBool(F("otdhasbypassrelay"), settings.otd.bHasBypassRelay, "b");
    // --- OT-Direct ventilation override (TASK-584) ---
    addBool(F("otdventenable"),       settings.otd.bVentEnable, "b");
    addBool(F("otdopenbypass"),       settings.otd.bOpenBypass, "b");
    addBool(F("otdautobypass"),       settings.otd.bAutoBypass, "b");
    addBool(F("otdfreeventenable"),   settings.otd.bFreeVentEnable, "b");
    addInt(F("otdventsetpoint"),      live->ventSetpoint, "i", 0, 100);
  }
#endif
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  // --- Ethernet settings (only when a W5500 was actually detected) ---
  // The driver is always compiled in on Ethernet-capable boards, but on the
  // combo running in PIC/Classic mode there is no W5500 (initEthernet() is
  // skipped, the W5500 driver never starts) so bEthernetPresent stays false. Gate the
  // EXPOSURE on that runtime fact (TASK-865.18): a Classic-mode combo then sees
  // no dead Ethernet fields, while a real OTGW32 (W5500 found) still does.
  // Omitting "ethstaticip" here keeps the whole eth UI section out of the web
  // page — the Web UI only renders it when that trigger key is present.
  if (live->ethernetPresent) {
    addBool(F("ethstaticip"), settings.eth.bStaticIP, "b");
    addStr(F("ethipaddress"), CSTR(settings.eth.sIPaddress), "s", 15);
    addStr(F("ethgateway"), CSTR(settings.eth.sGateway), "s", 15);
    addStr(F("ethsubnet"), CSTR(settings.eth.sSubnet), "s", 15);
    addStr(F("ethdns"), CSTR(settings.eth.sDNS), "s", 15);
  }
#endif
  // --- WiFi static IP settings (empty = DHCP) ---
  addStr(F("wifistaticip"), CSTR(settings.wifi.sStaticIp), "s", 15);
  addStr(F("wifisubnet"),   CSTR(settings.wifi.sSubnet),   "s", 15);
  addStr(F("wifigateway"),  CSTR(settings.wifi.sGateway),  "s", 15);
  addStr(F("wifidns1"),     CSTR(settings.wifi.sDns1),     "s", 15);
  addStr(F("wifidns2"),     CSTR(settings.wifi.sDns2),     "s", 15);
  addBool(F("wifinoportal"), settings.wifi.bNoPortal, "b");   // TASK-1645
  char httpPasswordPlaceholder[sizeof("password=40")];
  snprintf_P(httpPasswordPlaceholder,
             sizeof(httpPasswordPlaceholder),
             PSTR("password=%u"),
             static_cast<unsigned>(strnlen(settings.sHTTPpasswd, sizeof(settings.sHTTPpasswd))));
  addStr(F("httppasswd"), httpPasswordPlaceholder, "p", 40);
} // emitDeviceSettings()

void sendDeviceSettings()
{
  const uint32_t startMs = millis();
  restPerfBegin(REST_PERF_SETTINGS);

  // ADR-141 / TASK-885: streaming JsonEmit replaces the JsonDocument path. Each
  // setting becomes a typed sub-object, mirroring the four sendJsonSettingObj
  // overloads:
  //   addStr  -> {"value":"<escaped>","type":"s","maxlen":N}
  //   addInt  -> {"value":<int>,"type":"i","min":N,"max":N}
  //   addNum  -> {"value":<number>,"type":"f","min":N,"max":N}  (float/string source)
  //   addBool -> {"value":<bool>,"type":"b"}
  // addNum injects the dtostrf token verbatim via fieldRaw() so the exact digits
  // (and the int-truncated min/max, matching the old overload) are preserved. The
  // streaming key/value emit immediately, so block-scoped sources (ssidBuf, the
  // tmpBuf blocks) are written before they go out of scope - no copy needed.
  // TASK-883: true chunked/pull streaming (no whole-response cbuf). What the
  // firmware changes by itself comes from the block above; the other settings are
  // read live, and a save during the answer breaks it off (jsonChunked.h, CHECK).
  // This is the biggest response (~8.6 KB) and the main driver of the under-flood
  // cbuf resize storm.
  auto live = std::make_shared<const DeviceSettingsLive>();
  restSendChunked("application/json", [live](JsonEmit& je) {
    je.beginObject();                 // root {
    je.beginObject(F("settings"));    // "settings":{
    emitDeviceSettings(je, live.get(), nullptr);
    je.endObject();                   // close "settings"
    je.endObject();                   // close root
  });
  const uint32_t totalMs = millis() - startMs;
  restPerfCommit(REST_PERF_SETTINGS, totalMs);
  RESTDebugTf(PSTR("REST PERF settings total=%lums send=%lums render=%lums chunks=%lu\r\n"),
              (unsigned long)state.restperf.settings.iLastTotalMs,
              (unsigned long)state.restperf.settings.iLastSendMs,
              (unsigned long)state.restperf.settings.iLastRenderMs,
              (unsigned long)state.restperf.settings.iLastChunkCount);

} // sendDeviceSettings()

// The answer of POST /api/v2/sat/settings/<name>: the value that is stored now (TASK-3023). A setter can limit the posted value or ignore it.
// Without a setting key or an entry in the settings above there is no "value" in the answer, never the posted text; the host test fails on such a name.
static void sendStoredSatSetting(const char* name, const char* settingKey)
{
  AsyncResponseStream* strm = restBeginStream("application/json");
  if (strm) {
    JsonEmit je(*strm);
    je.beginObject();
    je.field(F("status"),  F("ok"));
    je.field(F("setting"), name);
    if (strcasecmp_P(name, PSTR("room_source")) == 0)       je.field(F("value"), satPrimaryRoomSourceName(settings.sat.iRoomSource));   // the name, as in the status
    else if (strcasecmp_P(name, PSTR("preset")) == 0)       je.field(F("value"), satGetPresetName(state.sat.eActivePreset));
    else if (strcasecmp_P(name, PSTR("control_mode")) == 0) je.field(F("value"), satRequestedControlModeName());   // the command itself is ignored (ADR-305)
    else if (settingKey) {
      const DeviceSettingsLive live;
      emitDeviceSettings(je, &live, settingKey);
    }
    je.endObject();
  }
  restFinalize();
}


// ---- statistics post begin ----
// TASK-3835 (ADR-401): the registration switch and the release that was registered. The 200 means "asked": the loop task writes it, and
// the settings answer shows the new value only after the write succeeded. True = this was one of the two and it is answered.
static bool postStatistics(const char* field, const char* value, const char* body) {
  const bool isShare = strcasecmp_P(field, PSTR("statistics")) == 0;
  if (!isShare && strcasecmp_P(field, PSTR("statisticsreported")) != 0) return false;
  char src[12];
  if (!extractJsonField(body, F("source"), src, sizeof(src)) || !statshare::sourceOk(src)) {
    sendApiError(400, F("statistics: source must be wizard, card or settings"));
    return true;
  }
  if (isShare) {
    const bool on = strcmp_P(value, PSTR("true")) == 0;
    if (!on && strcmp_P(value, PSTR("false")) != 0) {
      sendApiError(400, F("statistics: value must be true or false"));
      return true;
    }
    statshare::requestShare(on);
  } else {
    if (!statshare::sameRelease(value, _SEMVER_FULL)) {
      sendApiError(409, F("statistics: this is not the release that runs now"));
      return true;
    }
    statshare::requestReported();
  }
  webSend(200, F("application/json"), body);
  return true;
}
// ---- statistics post end ----

// PROGMEM whitelist of recognised setting field names (canonical lower-case).
// Keep sorted alphabetically for readability; lookup is linear (small list).
static const char* const PROGMEM knownSettings[] = {
#if HAS_RUNTIME_HW_DETECT
  "boardmode",  // ADR-127 combo hardware-mode override
#endif
  "darktheme",
#if defined(HAS_ETH_CAPABLE) && HAS_ETH_CAPABLE
  "ethdns", "ethgateway", "ethipaddress", "ethstaticip", "ethsubnet",
#endif
  "gpiooutputsenabled", "gpiooutputspin", "gpiooutputstriggerbit",
  "gpiosensorsenabled", "gpiosensorsinterval", "gpiosensorslegacyformat", "gpiosensorspin",
  "hostname", "httppasswd", "ledblink", "nightlyrestart", "nightlyrestarthour", "telnetenabled",
  "mqttbroker", "mqttbrokerport", "mqttenable", "mqtthaforceupdate", "mqtthaprefix", "mqttharebootdetection",
  "mqttinterval", "mqttonchangepublishing", "mqttotmessage", "mqttpasswd", "mqttseparatesources", "legacyport25238enabled",
  "mqtttoptopic", "mqttuniqueid", "mqttuselegacyottopics", "mqttuser",  // TASK-1254: + mqttuselegacyottopics
  "ntpenable", "ntphostname", "ntpsendtime", "ntptimezone",
  "otdautobypass", "otdautodetect", "otdenableslave", "otdfailsafe", "otdfreeventenable",
  "otdhasbypassrelay", "otdmode", "otdmsginterval", "otdopenbypass",
  "otdsetbacktemp", "otdsummermode",
  "otdventenable", "otdventsetpoint",
  "otgwcommandenable", "otgwcommands",
  "pictempsensor",  // TASK-1940
  "s0counterdebouncetime", "s0counterenabled", "s0counterinterval", "s0counterpin", "s0counterpulsekw",
  "satareaweight0", "satareaweight1", "satareaweight2", "satareaweight3",
  "satbleenable", "satbleriskack", "satblefailover", "satbleinterval", "satblemac",
  "satblenamefilteringest", "satblenameprefix",  // TASK-895 filter; TASK-1231 made them settable
  "satboilercapacity", "satboilerminpower", "satboilerefficiency", "satboilerratedkw", "satcoefficient", "satconfirmtimeout", "satcurveselftune",
  "satdhwcapacity", "satdhwenable", "satdhwenabled", "satdhwsetpoint", "satenabled", "satexternaltemp",
  "satfireplace", "satflameoffset", "satflowoffset", "satflushtreshold", "satfollowthermostat",
  "satinterval", "satmanufacturer", "satmaxconsumption", "satmaxsetpoint", "satmaxpressdrop", "satmaxpressure",
  "satminconsumption", "satminpressure",
  "satminstartsetpoint",  // TASK-3269
  "satmodsupdelay", "satmodsupoffset", "satmqttfallback", "satmultiarea", "satmultiareacount",
  "satovershootprotection", "satpresetactivity", "satpresetaway", "satpresetcomfort", "satpreseteco",
  "satpresethome", "satpresetsleep",  // TASK-1254: activity/home/sleep had GET + dispatch but were POST-blocked
  "satpresetsync", "satpresetsynctopic", "satpushsetpoint", "satpwmswitchmargin",  // TASK-1888
  // TASK-640: PV-surplus setpoint boost settings
  "satpvboostdeltac", "satpvboostenabled", "satpvboostholds",
  "satpvboostmaxdurationmin", "satpvboostmaxindoorc", "satpvboostthresholdw", "satpvsurplusmaxage",
  "satsensorarea0", "satsensorarea1", "satsensorarea2", "satsensorarea3",
  "satsimcoolrate", "satsimheatrate", "satsimulation",
  "satsolargain", "satsolarminelev", "satsolarminrise", "satsolaroffset", "satsource",
  "satsummerminhours", "satsummersimmer", "satsummerthreshold",
  "satsystem", "satroomsource", "sattargettemp", "sattempstep", "satthermalcoeff",
  "satweatherenable", "satweatherinterval", "satweatherlat", "satweatherlon",
  "satwindowdetect", "satwindowminsec", "satzonecount", "satzonetimeout",
  // TASK-933 P2: SAT keys that already had GET + dispatch but were missing from the
  // whitelist (POST-blocked). isKnownSetting is a
  // linear scan so position is cosmetic; grouped here for traceability.
  "sat_onboarded",   // TASK-1012: SAT onboarding wizard persist flag (POST-writable)
  "satafterstop", "satcyclesperhour", "saterrormon", "satheatingmode", "sathpcycle",
  "satmaxmodulation", "satsensormaxage", "satsolarfreezeint", "satvalveoffset",
  "ui_onboarded",
  "updatecheck", "updatecheckasked", "updatecheckbeta",   // TASK-2023
  "ui_locationoptout",   // TASK-3227
  "locationlat", "locationlon",   // TASK-3341 (ADR-336): the new keys; satweatherlat/satweatherlon above stay as aliases
  "remotetelemetry",   // TASK-2937: NVS, applied by remoteTelemetryRequestOptIn()
  "statistics", "statisticsreported",   // TASK-3835: NVS, handled by postStatistics() before updateSetting()
  "remotetelemetryresetid",   // TASK-3135 (review S1): ADR-302 new telemetry ID; handled in postSettings() before updateSetting(), but isKnownSetting() runs first
  "webhookcontenttype", "webhookenable", "webhookenabled",
  "webhookpayload", "webhooktriggerbit", "webhookurloff", "webhookurlon",
  "wifidns1", "wifidns2", "wifigateway", "wifinoportal", "wifistaticip", "wifisubnet",
};

static bool isKnownSetting(const char* field) {
  for (size_t i = 0; i < sizeof(knownSettings) / sizeof(knownSettings[0]); i++) {
    if (strcasecmp(field, knownSettings[i]) == 0) return true;
  }
  return false;
}

// TASK-3733: the settings that updateSetting() stores through clampSettingFloat(). postSettings() answers 400 when the
// posted value is not a number, instead of a 200 for a value that is not stored. tests/test_settings_decimal_comma_3733.py
// keeps this list equal to the setters.
static const char* const PROGMEM floatSettings[] = {
  "locationlat", "locationlon", "otdsetbacktemp", "satareaweight0", "satareaweight1", "satareaweight2",
  "satareaweight3", "satboilercapacity", "satboilerefficiency", "satboilerminpower", "satboilerratedkw", "satcoefficient",
  "satdhwcapacity", "satdhwsetpoint", "satflameoffset", "satflowoffset", "satmaxconsumption",
  "satmaxpressdrop", "satmaxpressure", "satmaxsetpoint", "satminconsumption", "satminpressure",
  "satminstartsetpoint", "satmodsupdelay", "satmodsupoffset", "satpresetactivity", "satpresetaway",
  "satpresetcomfort", "satpreseteco", "satpresethome", "satpresetsleep", "satpvboostdeltac",
  "satpvboostmaxindoorc", "satpwmswitchmargin", "satsimcoolrate", "satsimheatrate", "satsolarminelev",
  "satsolarminrise", "satsolaroffset", "satsummerthreshold", "sattargettemp", "sattempstep",
  "satthermalcoeff", "satvalveoffset", "satweatherlat", "satweatherlon",
};

static bool isFloatSetting(const char* field) {
  for (size_t i = 0; i < sizeof(floatSettings) / sizeof(floatSettings[0]); i++) {
    if (strcasecmp(field, floatSettings[i]) == 0) return true;
  }
  return false;
}

// Answers 400 and returns true when the setting is a number and the text is not: a decimal one (clampSettingFloat() returns NAN only
// then, TASK-3733) or a whole one (settingStuff.ino, TASK-3782). The answer does not repeat the value: a location comes here too (ADR-302).
static bool refuseSettingValue(const char* field, const char* value) {
  if (isFloatSetting(field) && isnan(clampSettingFloat(value, NAN, -INFINITY, INFINITY))) {
    sendApiError(400, F("value must be a number"));
    return true;
  }
  if (isIntSetting(field) && !isWholeNumberText(value)) {
    sendApiError(400, F("value must be a whole number, such as 30; 5.7 and 1.000 are refused"));
    return true;
  }
  if (const __FlashStringHelper* error = sensorAddressError(field, value)) {   // TASK-3850
    sendApiError(400, error);
    return true;
  }
  return false;
}

//=======================================================================
void postSettings()
{
  //------------------------------------------------------------
  // json string: {"name":"settingInterval","value":9}
  // json string: {"name":"settings.sHostname","value":"abc"}
  // json string: {"name":"darktheme","value":true}
  //------------------------------------------------------------
  // TASK-3195: settings.ini was replaced by an upload and RAM still holds the old values; a change now would be dropped.
  if (settingsRebootPending()) {
    // TASK-4019: the board mode is in that file too, so the text that is right for every board
    if (settingsNotReadYet()) sendApiError(409, F("Not saved: settings.ini was not read at start-up; remove the power for 10 seconds, then try again"));
    else if (restartNeedsPowerCut()) sendApiError(409, F("settings.ini was replaced by an upload; remove the power for 10 seconds to apply it"));   // TASK-3709
    else sendApiError(409, F("settings.ini was replaced by an upload; reboot to apply it"));
    return;
  }
  const char* body = bodyCompat();
  if (body[0] == '\0' || body[0] != '{') {
    webSend(400, F("application/json"), F("{\"error\":\"Invalid JSON\"}"));
    return;
  }

  char field[50];
  if (!extractJsonField(body, F("name"), field, sizeof(field))) {
    webSend(400, F("application/json"), F("{\"error\":\"Missing name\"}"));
    return;
  }

  if (!isKnownSetting(field)) {
    DebugTf(PSTR("postSettings: unknown field [%s], rejected\r\n"), field);
    webSend(400, F("application/json"), F("{\"error\":\"Unknown setting name\"}"));
    return;
  }

  // 201 bytes = the largest settings value in the tree, settings.webhook.sPayload
  // (char[201], i.e. 200 chars + NUL); next largest are sCommands/sError at 129.
  // extractJsonField's resultSize counts the NUL, so 201 stores a full 200-char
  // payload byte-identically. The old 150 silently truncated a 201-byte payload
  // mid-JSON while this handler still answered 200 "Saved".
  char newValue[201];
  if (!extractJsonField(body, F("value"), newValue, sizeof(newValue))) {
    // extractJsonField returns a bare bool, so "absent" and "too long for the
    // buffer" are not distinguishable here; one honest 400 covers both rather
    // than guessing at a 413.
    webSend(400, F("application/json"), F("{\"error\":\"Missing or oversized value\"}"));
    return;
  }

  // "abc", "" or "1.234,5" for a number is refused; a decimal comma is accepted (TASK-3733, TASK-3782)
  if (refuseSettingValue(field, newValue)) return;

  // Mask password fields in REST debug log (TASK-930: + per-slot MiBeacon bindkey secret)
  if (strcasecmp_P(field, PSTR("httppasswd")) == 0 ||
      strcasecmp_P(field, PSTR("mqttpasswd")) == 0 ||
      strncasecmp_P(field, PSTR("satblebindkey"), 13) == 0) {
    RESTDebugTf(PSTR("--> field[%s] => newValue[***]\r\n"), field);
  } else {
    // the debug text goes into the remote telemetry stream (ADR-302 dec. 3): every value passes diagRedactSetting, so free text
    // (webhook URL with its token, host names, topics, addresses) shows as set/empty, a location at 0.1 degree, a plain number or boolean as is
    char shownBuf[24];
    diagRedactSetting(field, newValue ? newValue : "", shownBuf, sizeof(shownBuf));
    RESTDebugTf(PSTR("--> field[%s] => newValue[%s]\r\n"), field, shownBuf);
  }
  // TASK-2025: without PSRAM BLE cannot be switched on (the setter refuses it too); say so instead of a 200.
  if (strcasecmp_P(field, PSTR("satbleenable")) == 0 && EVALBOOLEAN(newValue) && !psramFound()) {
    webSend(409, F("application/json"), F("{\"error\":\"BLE needs PSRAM: not available on this board\"}"));
    return;
  }
  if (postStatistics(field, newValue, body)) return;
#if HAS_REMOTE_TELEMETRY
  g_remoteTelemetryPostSource = 2;   // ADR-299: 2 = Settings; a missing or any other "source" counts as Settings
  if (strcasecmp_P(field, PSTR("remotetelemetryresetid")) == 0) {   // ADR-302: a new telemetry ID, only while telemetry is off
    if (!remoteTelemetryRequestResetId()) {
      webSend(409, F("application/json"), F("{\"error\":\"switch remote telemetry off first\"}"));
      return;
    }
    webSend(200, F("application/json"), F("{\"ok\":true,\"note\":\"a new telemetry ID is made; the old device record stays on the server until the 30-day retention deletes it, a registration under the old ID up to 24 months\"}"));
    return;
  }
  if (strcasecmp_P(field, PSTR("remotetelemetry")) == 0) {
    char src[12];
    if (extractJsonField(body, F("source"), src, sizeof(src)) && strcasecmp_P(src, PSTR("prompt")) == 0)
      g_remoteTelemetryPostSource = 1;   // 1 = the consent dialog
    // TASK-3350: without PSRAM an On cannot be applied (remoteTelemetryRequestOptIn would drop it silently): say so instead of a 200, as satbleenable does (ADR-257).
    if (EVALBOOLEAN(newValue) && !platformHasPsram()) {
      webSend(409, F("application/json"), F("{\"error\":\"remote telemetry needs PSRAM: not available on this board\"}"));
      return;
    }
    // ADR-302 decision 1: an On must carry the version of the consent text the user saw; a missing or other version is refused.
    char cv[8];
    const int32_t posted = extractJsonField(body, F("consentVersion"), cv, sizeof(cv)) ? (int32_t)atoi(cv) : -1;
    if (!remoteTelemetryConsentPostOk(EVALBOOLEAN(newValue), posted)) {
      webSend(400, F("application/json"), F("{\"error\":\"consentVersion must be the current consent text version\"}"));
      return;
    }
    // TASK-3135 (review M3): this is the only place that applies the opt-in, after the consent version check above
    remoteTelemetryRequestOptIn(EVALBOOLEAN(newValue), g_remoteTelemetryPostSource);
    webSend(200, F("application/json"), body);
    return;
  }
#endif
  updateSetting(field, newValue);
  // TASK-564: do NOT call flushSettings() synchronously here. The earlier
  // implementation flushed on every POST so the 200 OK was "truthful", but
  // SergeantD's alpha.3 telnet log showed that pattern caused 6 full
  // /settings.ini rewrites in 14 s during a single SAT/BLE form edit (each
  // 30-80 ms of LittleFS work, blocking lwIP and contributing to WS code 1006
  // reconnects). The 200 OK is still truthful: the new value is live in the
  // in-RAM `settings` struct immediately, so any subsequent GET reflects it.
  // updateSetting() schedules the 2-second debounce timer (RESTART_TIMER on
  // timerFlushSettings); rapid sequential field POSTs now coalesce into one
  // flash write. The sister SAT BLE path already relies on the same debounce
  // (TASK-508). Pre-reboot durability is preserved by doRestart() in
  // helperStuff.ino, which still calls flushSettings() synchronously before
  // esp.restart().
  webSend(200, F("application/json"), body);

} // postSettings()


//====[ Dallas sensor label file operations ]====

// Get single Dallas sensor label from file by address
// GET /api/v1/sensors/label?address=28FF64D1841703F1
// Get all Dallas sensor labels from file (bulk read)
void getDallasLabels() {
  // TASK-1912: the RAM copy (sensors_ext.ino), so a read right after a POST returns that POST ("{}" without labels)
  if (!dallasLabelsLock(100)) { sendApiError(503, F("Labels busy, retry")); return; }
  WebHeapNow cut;
  s_cutLater = &cut;                                         // no log line under the lock (TASK-3817)
  webSend(200, F("application/json"), dallasLabelsJson());   // webSend copies the body before the unlock
  s_cutLater = nullptr;
  dallasLabelsUnlock();
  if (cut.freeHeap) webLogCut(0, cut);
}

// Update all Dallas sensor labels in file (bulk operation)
void updateAllDallasLabels() {
  const char* body = bodyCompat();

  // Validate: body must be a non-empty JSON object (starts with '{', ends with '}')
  size_t bodyLen = strlen(body);
  if (bodyLen == 0 || body[0] != '{' || body[bodyLen - 1] != '}') {
    webSend(400, F("application/json"),
      F("{\"success\":false,\"error\":\"Empty or invalid JSON body\"}"));
    return;
  }
  // Limit file size to prevent filling LittleFS (labels are short strings).
  // Note: the captured body buffer is WEB_BODY_MAX_LEN; a payload larger than
  // that is truncated at capture, so this also reflects the capture ceiling.
  if (bodyLen > 2048) {
    webSend(400, F("application/json"),
      F("{\"success\":false,\"error\":\"Body too large (max 2048 bytes)\"}"));
    return;
  }
  // Basic structural check: all keys and values must be quoted strings.
  // Scan for unquoted colons preceded/followed by quoted strings.
  {
    const char* p = body + 1; // skip opening '{'
    while (*p && *p != '}') {
      while (*p == ' ' || *p == '\r' || *p == '\n' || *p == ',') p++;
      if (*p == '}') break;
      if (*p != '"') {
        webSend(400, F("application/json"),
          F("{\"success\":false,\"error\":\"Invalid JSON: expected quoted key\"}"));
        return;
      }
      // skip key string
      p++;
      while (*p && *p != '"') { if (*p == '\\' && *(p+1)) p++; p++; }
      if (*p != '"') { webSend(400, F("application/json"), F("{\"success\":false,\"error\":\"Invalid JSON: unterminated key\"}")); return; }
      p++; // skip closing quote
      while (*p == ' ') p++;
      if (*p != ':') { webSend(400, F("application/json"), F("{\"success\":false,\"error\":\"Invalid JSON: expected colon\"}")); return; }
      p++; // skip colon
      while (*p == ' ') p++;
      if (*p != '"') { webSend(400, F("application/json"), F("{\"success\":false,\"error\":\"Invalid JSON: expected quoted value\"}")); return; }
      // skip value string
      p++;
      while (*p && *p != '"') { if (*p == '\\' && *(p+1)) p++; p++; }
      if (*p != '"') { webSend(400, F("application/json"), F("{\"success\":false,\"error\":\"Invalid JSON: unterminated value\"}")); return; }
      p++; // skip closing quote
    }
  }

  // TASK-1912: replace the RAM copy; the loop task writes /dallas_labels.ini (temp file + rename). No flash access here.
  if (!dallasLabelsLock(100)) { sendApiError(503, F("Labels busy, retry")); return; }
  dallasLabelsReplaceLocked(body, bodyLen);
  dallasLabelsUnlock();

  webSend(200, F("application/json"), F("{\"success\":true}"));
}

//====================================================
void sendApiNotFound(const char *URI)
{
  // For API routes, return JSON 404 (ADR-035: RESTful compliance)
  if (strncmp_P(URI, PSTR("/api/"), 5) == 0) {
    sendApiError(404, F("Endpoint not found"));
    return;
  }

  // For non-API routes, return HTML 404 (legacy behavior)
  sendCorsOriginHeader();
  AsyncResponseStream *s = restBeginStream("text/html; charset=UTF-8");
  if (!s) return;
  // restBeginStream defaults the status to 200; set 404 explicitly is not
  // exposed on AsyncResponseStream, so emit via setCode below.
  s->setCode(404);
  s->print(F("<!DOCTYPE HTML><html><head>"));
  s->print(F("<style>body { background-color: lightgray; font-size: 15pt;}</style></head><body>"));
  s->print(F("<h1>OTGW firmware</h1><b1>"));
  s->print(F("<br>[<b>"));
  // HTML-escape URI to prevent reflected XSS
  String escapedURI = String(URI);
  escapedURI.replace(F("&"), F("&amp;"));
  escapedURI.replace(F("<"), F("&lt;"));
  escapedURI.replace(F(">"), F("&gt;"));
  escapedURI.replace(F("\""), F("&quot;"));
  escapedURI.replace(F("'"), F("&#39;"));
  s->print(escapedURI);
  s->print(F("</b>] is not a valid "));
  s->print(F("</body></html>\r\n"));
  restFinalize();

} // sendApiNotFound()


/***************************************************************************
*
* This program is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program. If not, see <https://www.gnu.org/licenses/>.
* 
****************************************************************************
*/
