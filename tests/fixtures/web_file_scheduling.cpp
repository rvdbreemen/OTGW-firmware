// Platform/transport fakes only: the public compat header and gate are production code.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <list>
#include <map>
#include <memory>
#include <string>
#include <vector>
static bool failNextNothrow = false;
void* operator new(std::size_t size, const std::nothrow_t&) noexcept {
  if (failNextNothrow) { failNextNothrow = false; return nullptr; }
  try { return ::operator new(size); } catch (...) { return nullptr; }
}

struct __FlashStringHelper;
using PGM_P = const char*;
#define F(s) reinterpret_cast<const __FlashStringHelper*>(s)
#define PSTR(s) s
#define FPSTR(s) reinterpret_cast<const __FlashStringHelper*>(s)
#define PROGMEM
#define RESTDebugTf(...) do {} while (0)
#define strcmp_P strcmp
#define strncmp_P strncmp  // handleFile's /i18n/ route (TASK-1689)
#define snprintf_P snprintf  // webSendGzipPage's ETag (TASK-1640)
#define strlen_P strlen
static size_t hostStrlcpy(char* dest, const char* src, size_t cap) {
  const size_t len = strlen(src);
  if (cap) { const size_t take = std::min(cap - 1, len); memcpy(dest, src, take); dest[take] = 0; }
  return len;
}
#define strlcpy hostStrlcpy
#define strlcpy_P hostStrlcpy
class String : public std::string {
public:
  using std::string::string;
  String(const __FlashStringHelper* value) : std::string(reinterpret_cast<const char*>(value)) {}
};
static uint32_t clockMs = 0, maxBlock = 32000, freeHeap = 64000;
static uint16_t wsClients = 0;
enum { ESTABLISHED, FIN_WAIT_1 };
// TASK-1947: the TX gate walks queued segments of closing connections; one payload segment stands for 'data queued'.
struct tcp_seg { tcp_seg* next; uint16_t len; };
static tcp_seg g_dataSeg = {nullptr, 1};
struct tcp_pcb {
  tcp_pcb* next = nullptr;
  uint16_t local_port = 80;
  int state = ESTABLISHED;
  void* callback_arg = nullptr;
  tcp_seg* unsent = nullptr;
  tcp_seg* unacked = nullptr;
  uint16_t snd_buf = 5744;
};
static tcp_pcb* tcp_active_pcbs = nullptr;
static bool coreLocked = false, trackClients = false;
#define LOCK_TCPIP_CORE() do { if (coreLocked) std::abort(); coreLocked = true; } while (0)
#define UNLOCK_TCPIP_CORE() do { if (!coreLocked) std::abort(); coreLocked = false; } while (0)
static void linkPcb(tcp_pcb* pcb) { pcb->next = tcp_active_pcbs; tcp_active_pcbs = pcb; }
static void unlinkPcb(tcp_pcb* pcb) {
  for (auto** slot = &tcp_active_pcbs; *slot; slot = &(*slot)->next) {
    if (*slot == pcb) { *slot = pcb->next; pcb->next = nullptr; return; }
  }
}
static tcp_pcb blockers[6];
static void setSenders(unsigned count) {
  for (auto& pcb : blockers) unlinkPcb(&pcb);
  for (unsigned i = 0; i < count; ++i) {
    blockers[i] = {}; blockers[i].unsent = &g_dataSeg; linkPcb(&blockers[i]);
  }
}
static unsigned sendCapCalls = 0;
static uint32_t winGen = 0, winMin = 0;
volatile uint32_t& platformHeapWinGen() { return winGen; }
uint32_t platformHeapWindowMin() { return winMin; }
void platformTcpCapSendBuffer(tcp_pcb* pcb, uint16_t cap) { ++sendCapCalls; if (pcb && !pcb->unsent && !pcb->unacked && pcb->snd_buf > cap) pcb->snd_buf = cap; }
uint32_t millis() { return clockMs; }
uint32_t platformMaxFreeBlock() { return maxBlock; }
uint32_t platformMaxFreeDramBlock() { return maxBlock; }  // webHeapNow() (TASK-3710)
uint32_t platformFreeHeap() { return freeHeap; }
#include "tcp_gate.inc"
// TASK-1947: the refusal-line breakdown shim walks lwIP segments this fixture does not fake; the
// slice stops before it and this stub stands in (it only feeds a debug line).
struct PlatformTcpTxBreakdown { uint16_t estIdle, estData, closingData, closingFin, synRcvd, otherEmpty; uint32_t payloadBytes; };
inline void platformTcpTxBreakdownOnPort(uint16_t, const PlatformTcpIdleConnection*, uint8_t,
                                         PlatformTcpTxBreakdown* out) { *out = PlatformTcpTxBreakdown{0, 0, 0, 0, 0, 0, 0}; }
uint16_t webSocketClientCount() { return wsClients; }
#include "heap_diag.inc"
struct { HeapDiagSection heapdiag; } state;

struct AsyncWebHeader {
  String key, val;
  AsyncWebHeader(const String& name, const String& value) : key(name), val(value) {}
  const String& name() const { return key; }
  const String& value() const { return val; }
};
struct AsyncWebParameter { String value() const { return {}; } };
class AsyncWebServerRequest;
static unsigned contentEncodingCollisions = 0;  // TASK-1640: Content-Encoding added to one response twice
enum WebResponseState { RESPONSE_SETUP, RESPONSE_HEADERS, RESPONSE_CONTENT, RESPONSE_WAIT_ACK, RESPONSE_END, RESPONSE_FAILED };
class AsyncWebServerResponse {
protected:
  int _code = 0;
  std::list<AsyncWebHeader> _headers;
  String _contentType;
  WebResponseState _state = RESPONSE_SETUP;
public:
  virtual ~AsyncWebServerResponse() = default;
  int code() const { return _code; }
  void setCode(int value) { _code = value; }
  bool addHeader(const String& name, const String& value, bool replace = true) {
    if (name == "Content-Encoding") {
      for (const auto& h : _headers) if (h.name() == name) ++contentEncodingCollisions;
    }
    if (replace) _headers.remove_if([&](const AsyncWebHeader& h) { return h.name() == name; });
    _headers.emplace_back(name, value); return true;
  }
  bool addHeader(const AsyncWebHeader& header, bool replace = true) { return addHeader(header.name(), header.value(), replace); }
  const std::list<AsyncWebHeader>& getHeaders() const { return _headers; }
  virtual bool _started() const { return _state > RESPONSE_SETUP; }
  virtual bool _finished() const { return _state > RESPONSE_WAIT_ACK; }
  virtual bool _failed() const { return _state == RESPONSE_FAILED; }
  virtual bool _sourceValid() const { return false; }
  virtual void _respond(AsyncWebServerRequest*) { _state = RESPONSE_END; }
  virtual size_t _ack(AsyncWebServerRequest*, size_t, uint32_t) { return 0; }
  const String& type() const { return _contentType; }
};
struct FileEntry { bool valid = true; bool compressed = false; };
struct FakeFile {
  std::string path; bool ok = false; size_t buffer = 0;
  operator bool() const { return ok; }  // implicit, like fs::File (FS.h:71): it competes with beginResponse(int, ...)
  bool setBufferSize(size_t size) { buffer = size; return true; }
};
using File = FakeFile;
// TASK-1934: like LittleFS (lfs_dir_find), the lookup skips "." and empty segments and lets ".." go up a level, so
// "/./settings.ini" and "/x/../settings.ini" name the same file as "/settings.ini". The served path stays the request's.
// Simplified: littlefs v2.5 also counts a "." as a level for a following ".." ("/sat/./../x" is /sat/x there); the
// aliases in the tests avoid that combination.
static std::string fsResolve(const std::string& path) {
  std::vector<std::string> parts; size_t i = 0;
  while (i <= path.size()) {
    size_t j = path.find('/', i); if (j == std::string::npos) j = path.size();
    std::string seg = path.substr(i, j - i); i = j + 1;
    if (seg.empty() || seg == ".") continue;
    if (seg == "..") { if (!parts.empty()) parts.pop_back(); continue; }
    parts.push_back(seg);
  }
  std::string out; for (auto& p : parts) out += "/" + p;
  return out.empty() ? "/" : out;
}
struct FakeFS {
  std::map<std::string, FileEntry> files;
  unsigned opens = 0, openNow = 0, openHwm = 0;
  size_t lastBuffer = 0;  // TASK-1673: stdio buffer size the served File carried
  FakeFile open(const String& path, const char*) { FakeFile f; if (files.count(fsResolve(path))) { f.ok = true; f.path = path.c_str(); } return f; }
  mutable unsigned existsChecks = 0;
  bool exists(const String& path) const { ++existsChecks; return files.count(fsResolve(path)) != 0; }
  void remove(const String& path) { files.erase(path); }
} LittleFS;
struct AsyncClient {
  tcp_pcb control;
  AsyncClient() { control.callback_arg = this; if (trackClients) linkPcb(&control); }
  ~AsyncClient() { unlinkPcb(&control); }
  tcp_pcb* pcb() { return &control; }
  bool writable = true, aborted = false;
  uint32_t rxTimeout = 0, lastRx = clockMs;
  void onTimeout(std::function<void(void*, AsyncClient*, uint32_t)>, void*) {}
  bool canSend() const { return writable; }
  void setRxTimeout(uint32_t seconds) { rxTimeout = seconds; }
  uint32_t getRxTimeout() const { return rxTimeout; }
  void abort() { aborted = true; }
};
struct Wire {
  int status = 0;
  std::string type, path;
  std::map<std::string, std::string> headers;
};
class BoundaryResponse : public AsyncWebServerResponse {
  bool valid, file;
  std::string path;
public:
  BoundaryResponse(int code, const String& type, bool valid = true, bool file = false, const String& path = {})
      : valid(valid), file(file), path(path) { _code = code; _contentType = type; }
  ~BoundaryResponse() override { if (file) --LittleFS.openNow; }
  bool _sourceValid() const override { return valid; }
  void _respond(AsyncWebServerRequest*) override;
  size_t _ack(AsyncWebServerRequest*, size_t, uint32_t) override { _state = RESPONSE_END; return 0; }
};
class AsyncBasicResponse : public BoundaryResponse {  // webSendSmall() compares the stored length (TASK-3710)
protected:
  size_t _contentLength;
public:
  explicit AsyncBasicResponse(int code, const char* type = "", const char* body = "")
      : BoundaryResponse(code, type), _contentLength(strlen(body)) {}
};
class AsyncResponseStream : public BoundaryResponse {
public:
  AsyncResponseStream(const char* type, size_t) : BoundaryResponse(200, type) {}
  virtual size_t write(const uint8_t*, size_t len) { return len; }  // RestBufferedResponse overrides it (TASK-3710)
  size_t available() const { return 0; }  // restFinalize() reports the body length (TASK-1736)
};
#define RESPONSE_STREAM_BUFFER_SIZE 1460
namespace AsyncWebRequestMethod { enum Method { HTTP_GET, HTTP_POST, HTTP_PUT, HTTP_DELETE, HTTP_PATCH, HTTP_HEAD, HTTP_OPTIONS }; }
enum HTTPMethod { HTTP_GET, HTTP_POST, HTTP_PUT, HTTP_DELETE, HTTP_PATCH, HTTP_HEAD, HTTP_OPTIONS, HTTP_ANY };
struct AsyncWebServer {};
static unsigned nullBasicResponses = 0, nullFileResponses = 0;
static std::map<std::string, std::string> requestHeaders;  // request headers the fake client "sent"
class AsyncWebServerRequest {
  AsyncClient transport;
  std::function<void()> disconnect;
  bool sent = false;
public:
  AsyncWebServerResponse* response = nullptr;
  void* _tempObject = nullptr;   // the body
  Wire wire;
  ~AsyncWebServerRequest() { delete response; free(_tempObject); }
  AsyncClient* client() { return &transport; }
  void onDisconnect(std::function<void()> fn) { disconnect = std::move(fn); }
  void abort() { if (!sent) { sent = true; transport.abort(); } }
  void cancel() {
    unlinkPcb(transport.pcb());
    if (disconnect) { auto fn = std::move(disconnect); disconnect = nullptr; fn(); }
    delete response; response = nullptr;
  }
  void start() {
    if (sent) { if (transport.aborted) cancel(); return; }
    if (!response) response = beginResponse(501, "text/plain", "Handler did not handle the request");
    if (!response->_sourceValid()) { delete response; response = beginResponse(500, "text/plain", "Invalid data in handler"); }
    transport.setRxTimeout(0);
    response->_respond(this);
    sent = true;
    if (transport.aborted) cancel();
  }
  void poll() {
    // Native AsyncTCP checks RX inactivity before the request's canSend-gated poll.
    if (transport.rxTimeout && uint32_t(clockMs - transport.lastRx) >= transport.rxTimeout * 1000U) { cancel(); return; }
    if (response && client()->canSend()) response->_ack(this, 0, 0);
    if (transport.aborted) cancel();
  }
  void complete() { response->_ack(this, 1, 0); if (response->_finished()) cancel(); }
  void send(AsyncWebServerResponse* value) { delete response; response = value; }
  // Mirrors the library's (int, const char*, const char*) overload, which a File argument can reach through
  // its implicit bool; a call that needs a user conversion for the path then becomes ambiguous (TASK-1673).
  AsyncWebServerResponse* beginResponse(int code, const char* type, const char* body) { return beginResponse(code, String(type), String(body)); }
  AsyncWebServerResponse* beginResponse(int code, const String& type = {}, const String& = {}) {
    if (nullBasicResponses) { --nullBasicResponses; return nullptr; }
    return new BoundaryResponse(code, type);
  }
  AsyncWebServerResponse* beginResponse(int code, const String& type, const uint8_t*, size_t) { return new BoundaryResponse(code, type); }
  AsyncWebServerResponse* beginResponse(FakeFS& fs, const String& path, const char* type) {
    if (nullFileResponses) { --nullFileResponses; return nullptr; }
    if (!fs.exists(path)) return nullptr;
    ++fs.opens; ++fs.openNow; fs.openHwm = std::max(fs.openNow, fs.openHwm);
    auto* result = new BoundaryResponse(200, type, fs.files.at(fsResolve(path)).valid, true, path);
    result->addHeader("Content-Disposition", "inline");
    if (fs.files.at(fsResolve(path)).compressed) result->addHeader("Content-Encoding", "gzip");
    return result;
  }
  AsyncWebServerResponse* beginResponse(FakeFile content, const String& path, const char* type) {
    LittleFS.lastBuffer = content.buffer;
    if (!content) return nullptr;
    return beginResponse(LittleFS, path, type);
  }
  AsyncResponseStream* beginResponseStream(const char* type, size_t size) { return new AsyncResponseStream(type, size); }
  const AsyncWebParameter* getParam(const char*, bool) const { return nullptr; }
  bool hasParam(const char*, bool) const { return false; }
  const AsyncWebHeader* getHeader(const char* name) const {
    static AsyncWebHeader slot("", "");
    auto it = requestHeaders.find(name);
    if (it == requestHeaders.end()) return nullptr;
    slot = AsyncWebHeader(String(it->first.c_str()), String(it->second.c_str()));
    return &slot;
  }
  bool hasHeader(const char* name) const { return requestHeaders.count(name) != 0; }
  String host() const { return {}; }
  String url() const { return {}; }
  size_t contentLength() const { return 0; }
  AsyncWebRequestMethod::Method method() const { return AsyncWebRequestMethod::HTTP_GET; }
  bool authenticate(const char*, const char*) const { return true; }
  void requestAuthentication() {}
};
void BoundaryResponse::_respond(AsyncWebServerRequest* req) {
  req->wire.status = _code; req->wire.type = _contentType; req->wire.path = path;
  if (trackClients) req->client()->pcb()->unacked = &g_dataSeg;
  for (const auto& h : _headers) req->wire.headers[h.name()] = h.value();
  _state = RESPONSE_WAIT_ACK;
}

#include "webServerCompat.h"
void webNoteCut(size_t, const WebHeapNow&) {}  // restAPI.ino counts them there; no answer is cut in this test (TASK-3710)
#if defined(_VERSION_PRERELEASE)  // a stable build gets its own inline version from webServerCompat.h
bool webForcedCut(size_t) { return false; }
#endif
AsyncWebServer server;
AsyncWebServerRequest* currentRequest = nullptr;
decltype(g_restStream) g_restStream = nullptr;  // the type the header declares (TASK-3710)
uint8_t  g_restSizeClass = 0;  // TASK-1736 globals (restAPI.ino in the firmware)
uint16_t g_restSizeCap   = 0;
bool g_responseSent = false, g_restSlotHeld = false;
void restAnswerEnded(AsyncWebServerRequest*) {}   // TASK-2038, its own test: tests/test_app_starved_2038.py
WebPendingHeaders g_pendingHeaders{};
static uint8_t restInFlight = 0;
// TASK-3104: the send cap and the refusal counters of the prerelease gate (restAPI.ino), present only when the slice below reads them
struct RestKnobsStub { uint16_t txcap = 4; };
[[maybe_unused]] static RestKnobsStub g_restKnobs;
[[maybe_unused]] static uint32_t g_restRefused[8];
enum { RGR_TX = 5 };
// TASK-3104 part C: restSlotRelease() of the slice calls the release note of the prerelease gate (declared above the slice in restAPI.ino)
static void restGateReleaseNote() {}
#include "file_gate.inc"

void sampleHeapWatermark() {}
#include "reset_heap.inc"
static int failures = 0;
#define EXPECT(condition) do { if (!(condition)) { std::printf("FAIL %s:%d: %s\n", __func__, __LINE__, #condition); ++failures; } } while (0)
static std::unique_ptr<AsyncWebServerRequest> sendFile(const char* path = "/asset.css", bool rest = false, bool gzip = false) {
  auto request = std::make_unique<AsyncWebServerRequest>();
  webBeginRequest(request.get());
  if (rest) { ++restInFlight; g_restSlotHeld = true; webArmSlotRelease(); }
  const uint8_t body[] = {'x'};
  webCaptureBody(request.get(), body, sizeof(body), 0, sizeof(body));
  webPushHeader(F("ETag"), F("\"build-asset\""));
  webPushHeader(F("Cache-Control"), F("no-cache"));
  webSendFile(path, F("text/css"), gzip);
  request->start();
  return request;
}
#if __has_include("gzip_pages.inc")
// TASK-1640 (ADR-215): the gzipped-page serving code is sliced out of FSexplorer.ino by
// tests/test_web_file_scheduling.py and compiled here; only these boundary fakes are ours.
#define GZIP_PAGES_TEST 1
#define SETTINGS_FILE "/settings.ini"
#define SETTINGS_TMP_FILE "/settings.tmp"   // TASK-1913: handleFile() guards it like SETTINGS_FILE
#define SETTINGS_UPLOAD_FILE "/settings.upl"   // TASK-3195: handleFile() guards it as well
#define DebugTf(...) do {} while (0)
static const char* fsHashValue = "abc1234";
const char* getFilesystemHash() { return fsHashValue; }
static bool httpAuthOk = true;   // TASK-1926: false = the request fails the admin password check
bool checkHttpAuth() { return httpAuthOk; }
// TASK-4019: settings.ini was read at start-up; the refusal is tested by test_read_settings_no_filesystem_4019.py
bool settingsNotReadYet() { return false; }
bool settingsFileUnread() { return false; }
static int strcasecmp_P(const char* a, const char* b) {
  for (; *a && *b; ++a, ++b) if (std::tolower((unsigned char)*a) != std::tolower((unsigned char)*b)) break;
  return std::tolower((unsigned char)*a) - std::tolower((unsigned char)*b);
}
const String& contentType(String& filename) { filename = "text/plain"; return filename; }
void dallasLabelsFileChanged(const char*) {}   // TASK-1912: handleFile()'s delete tells the labels copy
void satMarkersFileChanged(const char*) {}     // TASK-1911: and the markers copy
void crashLogCacheFileChanged(const char*) {}  // TASK-3168: and the crash-log pair
#include "gzip_pages.inc"
#endif
static void reset() {
  EXPECT(webFileInFlight == 0); EXPECT(restInFlight == 0); EXPECT(LittleFS.openNow == 0);
  LittleFS = {}; LittleFS.files["/asset.css"] = {}; LittleFS.files["/other.css"] = {};
  clockMs = 0; maxBlock = 32000; freeHeap = 64000; wsClients = 0; state.heapdiag = {};
  setSenders(0); trackClients = false;
}
static void waits_then_streams_and_preserves_headers() {
  reset(); auto first = sendFile(); auto second = sendFile();
  const unsigned opens = LittleFS.opens;
  const unsigned existsChecks = LittleFS.existsChecks;
  auto third = sendFile("/other.css", true, true);
  EXPECT(third->wire.status == 0); EXPECT(LittleFS.opens == opens); EXPECT(webFileInFlight == 2);
  for (unsigned i = 0; i < 20; ++i) third->poll();
  EXPECT(LittleFS.existsChecks == existsChecks);
  EXPECT(state.heapdiag.iWebfile503Count == 0); EXPECT(state.heapdiag.iWebConn503Count == 0);
  first->cancel(); third->poll();
  EXPECT(third->wire.status == 200); EXPECT(third->wire.path == "/other.css"); EXPECT(third->wire.type == "text/css");
  EXPECT(third->wire.headers["ETag"] == "\"build-asset\""); EXPECT(third->wire.headers["Cache-Control"] == "no-cache");
  EXPECT(third->wire.headers["Content-Encoding"] == "gzip"); EXPECT(third->wire.headers["Content-Disposition"] == "inline");
  EXPECT(webFileInFlight == 2); EXPECT(restInFlight == 1); EXPECT(LittleFS.openHwm == 2);
  third->complete(); EXPECT(webFileInFlight == 1); EXPECT(restInFlight == 0);
  second->cancel(); third->cancel(); EXPECT(webFileInFlight == 0);
}
static void fifo_queue_cap_and_cancellation() {
  reset(); auto first = sendFile(); auto second = sendFile();
  auto a = sendFile(); auto b = sendFile("/asset.css", true); auto c = sendFile(); auto d = sendFile();
  EXPECT(a->wire.status == 0); EXPECT(d->wire.status == 0); EXPECT(LittleFS.opens == 2);
  auto overflow = sendFile(); EXPECT(overflow->wire.status == 503); EXPECT(overflow->wire.headers["Retry-After"] == "1");
  EXPECT(overflow->wire.headers.count("ETag") == 0); EXPECT(overflow->wire.headers["Cache-Control"] == "no-store");
  EXPECT(state.heapdiag.iWebfile503Count == 1);
  b->cancel(); EXPECT(restInFlight == 0); auto e = sendFile(); EXPECT(e->wire.status == 0);
  first->cancel(); e->poll(); d->poll(); c->poll(); EXPECT(c->wire.status == 0); EXPECT(e->wire.status == 0);
  // Free-slot pumping must preserve FIFO even before native polls arrive.
  auto full = sendFile();
  EXPECT(a->wire.status == 200); EXPECT(full->wire.status == 0);
  a->cancel(); c->poll(); EXPECT(c->wire.status == 200);
  c->cancel(); d->poll(); EXPECT(d->wire.status == 200);
  d->cancel(); e->poll(); EXPECT(e->wire.status == 200);
  e->cancel(); full->poll(); EXPECT(full->wire.status == 200);
  full->cancel(); second->cancel(); overflow->cancel();
}
static void low_memory_deadline_wrap_and_safety() {
  reset(); maxBlock = 15000; clockMs = UINT32_MAX - 5000;
  auto first = sendFile(); auto wait = sendFile(); EXPECT(webFileInFlight == 1); EXPECT(wait->wire.status == 0);
  clockMs += 9999; wait->poll(); EXPECT(wait->wire.status == 0);
  clockMs += 1; wait->poll(); EXPECT(wait->wire.status == 503); EXPECT(wait->wire.headers["Retry-After"] == "1");
  EXPECT(wait->wire.headers.count("ETag") == 0); EXPECT(wait->wire.headers["Cache-Control"] == "no-store");
  EXPECT(webFileInFlight == 1); EXPECT(state.heapdiag.iWebfile503Count == 1);
  auto next = sendFile(); first->cancel(); next->poll(); EXPECT(next->wire.status == 200); EXPECT(LittleFS.openHwm == 1);
  next->cancel(); wait->cancel();
  setSenders(WEB_MAX_TX_CONNECTIONS + 1);
  auto refused = sendFile(); EXPECT(refused->wire.status == 0);
  for (unsigned i = 0; i < 20; ++i) refused->poll();
  EXPECT(state.heapdiag.iWebConn503Count == 0);
  clockMs += 10000; refused->poll(); EXPECT(refused->wire.status == 503);
  EXPECT(webFileInFlight == 0); refused->cancel();
  setSenders(0); auto busy = sendFile(); auto pending = sendFile();
  setSenders(WEB_MAX_TX_CONNECTIONS + 1); pending->poll();
  EXPECT(pending->wire.status == 0);
  clockMs += 10000; pending->poll(); EXPECT(pending->wire.status == 503);
  EXPECT(state.heapdiag.iWebConn503Count == 0);
  EXPECT(pending->wire.headers.count("ETag") == 0);
  pending->cancel(); busy->cancel();
}
static void errors_bounds_and_response_ownership() {
  reset(); auto missing = sendFile("/missing.css"); EXPECT(missing->wire.status == 404); missing->cancel();
  LittleFS.files["/bad.css"] = {false, false};
  auto invalid = sendFile("/bad.css"); EXPECT(invalid->wire.status == 500); invalid->cancel(); EXPECT(webFileInFlight == 0);
  // Deferred metadata must be rejected, not silently shortened into another resource/type.
  std::string longPath(256, 'x'); longPath[0] = '/';
  const unsigned opens = LittleFS.opens;
  auto tooLong = sendFile(longPath.c_str()); EXPECT(tooLong->wire.status == 414); EXPECT(LittleFS.opens == opens); tooLong->cancel();
  auto mime = std::make_unique<AsyncWebServerRequest>(); webBeginRequest(mime.get());
  std::string longMime(128, 'm'); webSendFile("/asset.css", longMime.c_str(), false); mime->start();
  EXPECT(mime->wire.status == 400); EXPECT(LittleFS.opens == opens); mime->cancel();
  auto flashMime = std::make_unique<AsyncWebServerRequest>(); webBeginRequest(flashMime.get());
  webSendFile("/asset.css", reinterpret_cast<const __FlashStringHelper*>(longMime.c_str()), false); flashMime->start();
  EXPECT(flashMime->wire.status == 400); flashMime->cancel();
  // Response destruction, even without onDisconnect, must return its own file slot.
  { auto owned = sendFile(); EXPECT(webFileInFlight == 1); }
  EXPECT(webFileInFlight == 0); EXPECT(LittleFS.openNow == 0);
  auto first = sendFile(); auto second = sendFile();
  { auto pending = sendFile(); EXPECT(pending->wire.status == 0); }
  first->cancel(); second->cancel(); auto after = sendFile(); EXPECT(after->wire.status == 200); after->cancel();
}
static void deferred_metadata_and_file_changes() {
  reset(); auto first = sendFile(); auto second = sendFile();
  char path[] = "/other.css";
  auto queued = sendFile(path);
  path[1] = 'X';  // Request-local path storage may be reused before admission.
  first->cancel(); queued->poll();
  EXPECT(queued->wire.status == 200); EXPECT(queued->wire.path == "/other.css");
  auto removed = sendFile("/other.css");
  LittleFS.files.erase("/other.css");
  second->cancel(); removed->poll();
  EXPECT(removed->wire.status == 404); EXPECT(removed->wire.headers.count("ETag") == 0);
  EXPECT(removed->wire.headers["Cache-Control"] == "no-store");
  EXPECT(removed->wire.headers.count("Content-Encoding") == 0);
  auto invalid = sendFile("/asset.css");
  auto invalidQueued = sendFile("/asset.css");
  LittleFS.files["/asset.css"].valid = false;
  invalid->cancel(); invalidQueued->poll();
  EXPECT(invalidQueued->wire.status == 500); EXPECT(invalidQueued->wire.headers.count("ETag") == 0);
  EXPECT(invalidQueued->wire.headers["Cache-Control"] == "no-store");
  removed->cancel(); invalidQueued->cancel(); queued->cancel();
}
static void unwritable_pending_and_null_responses() {
  reset(); auto first = sendFile(); auto second = sendFile();
  auto waiting = sendFile("/asset.css", true);
  waiting->client()->writable = false;
  clockMs = 10999; waiting->poll(); EXPECT(waiting->response != nullptr); EXPECT(restInFlight == 1);
  clockMs = 11000; waiting->poll();
  EXPECT(waiting->response == nullptr); EXPECT(restInFlight == 0); EXPECT(webFileInFlight == 2);
  auto recovered = sendFile();
  first->cancel(); recovered->poll(); EXPECT(recovered->wire.status == 200);
  EXPECT(recovered->client()->getRxTimeout() == 0);
  recovered->cancel(); second->cancel();

  reset(); nullFileResponses = 1;
  auto fileFailure = sendFile(); EXPECT(fileFailure->wire.status == 500); EXPECT(webFileInFlight == 0); fileFailure->cancel();
  nullFileResponses = nullBasicResponses = 1;
  auto fallbackFailure = sendFile("/asset.css", true);
  EXPECT(fallbackFailure->client()->aborted); EXPECT(fallbackFailure->response == nullptr);
  EXPECT(webFileInFlight == 0); EXPECT(restInFlight == 0);
  failNextNothrow = true;
  auto wrapperFailure = sendFile("/asset.css", true);
  EXPECT(wrapperFailure->client()->aborted); EXPECT(wrapperFailure->response == nullptr);
  EXPECT(wrapperFailure->wire.status == 0);
  EXPECT(webFileInFlight == 0); EXPECT(restInFlight == 0);
  auto active = sendFile(); auto other = sendFile();
  failNextNothrow = true;
  auto pendingAllocationFailure = sendFile("/asset.css", true);
  EXPECT(pendingAllocationFailure->client()->aborted); EXPECT(restInFlight == 0);
  EXPECT(pendingAllocationFailure->wire.status == 0);
  auto timedOut = sendFile("/asset.css", true);
  clockMs += 10000; nullBasicResponses = 1; timedOut->poll();
  EXPECT(timedOut->client()->aborted); EXPECT(timedOut->response == nullptr);
  EXPECT(webFileInFlight == 2); EXPECT(restInFlight == 0);
  active->cancel(); other->cancel();
}
static void six_native_connections_progress_without_polling() {
  reset(); trackClients = true;
  std::vector<std::unique_ptr<AsyncWebServerRequest>> requests;
  for (unsigned i = 0; i < 6; ++i) requests.emplace_back(new AsyncWebServerRequest);
  for (auto& request : requests) {
    webBeginRequest(request.get()); webSendFile("/asset.css", F("text/css"), false); request->start();
    EXPECT(request->wire.status != 503);
    EXPECT(state.heapdiag.iWebfilePending <= 4);
  }
  EXPECT(requests[0]->wire.status == 200); EXPECT(requests[1]->wire.status == 200);
  EXPECT(state.heapdiag.iWebfilePending == 4);
  for (unsigned i = 0; i < 6; ++i) {
    for (auto& request : requests) request->poll();
    EXPECT(requests[i]->wire.status == 200);
    for (unsigned j = i + 2; j < 6; ++j) EXPECT(requests[j]->wire.status == 0);
    requests[i]->complete();
  }
  EXPECT(state.heapdiag.iWebfileInflightHwm == 2); EXPECT(LittleFS.openHwm == 2);
  EXPECT(state.heapdiag.iWebfilePending == 0); EXPECT(state.heapdiag.iWebfilePendingHwm == 4);
  EXPECT(state.heapdiag.iWebfile503Count == 0); EXPECT(state.heapdiag.iWebConn503Count == 0);
}
static void pending_identity_never_hides_tx_or_unrelated_pcbs() {
  reset(); trackClients = true; maxBlock = 15000;
  auto first = sendFile(); auto pending = sendFile();
  setSenders(4);
  EXPECT(webConnCapExceeded());
  pending->client()->pcb()->unsent = &g_dataSeg;
  const PlatformTcpIdleConnection excluded[] = {{pending->client()->pcb(), pending->client()}};
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 6);
  pending->client()->pcb()->state = FIN_WAIT_1;
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 6);
  pending->client()->pcb()->unsent = nullptr;
  pending->client()->pcb()->unacked = &g_dataSeg;
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 6);
  unlinkPcb(pending->client()->pcb());
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 5);
  // Reusing an old PCB address for another sender must not subtract that sender.
  pending->client()->pcb()->state = ESTABLISHED;
  pending->client()->pcb()->unsent = pending->client()->pcb()->unacked = nullptr;
  pending->client()->pcb()->callback_arg = first->client();
  linkPcb(pending->client()->pcb());
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 6);
  pending->client()->pcb()->callback_arg = pending->client();
  EXPECT(platformTcpTxHoldingOnPort(80, excluded, 1) == 5);
  pending->cancel(); first->cancel(); setSenders(0);
}
static void measured_queue_lifecycle_and_reset() {
  reset(); auto first = sendFile(); auto second = sendFile();
  EXPECT(state.heapdiag.iWebfileQueued == 0);
  clockMs = UINT32_MAX - 50;
  auto admitted = sendFile(); auto cancelled = sendFile(); auto timedOut = sendFile();
  EXPECT(state.heapdiag.iWebfileQueued == 3); EXPECT(state.heapdiag.iWebfilePending == 3);
  for (unsigned i = 0; i < 20; ++i) admitted->poll();
  EXPECT(state.heapdiag.iWebfileQueued == 3);
  clockMs += 100; cancelled->cancel();
  EXPECT(state.heapdiag.iWebfileCancelled == 1); EXPECT(state.heapdiag.iWebfileMaxWaitMs == 100);
  first->cancel(); admitted->poll(); EXPECT(admitted->wire.status == 200);
  EXPECT(state.heapdiag.iWebfileAdmitted == 1); EXPECT(state.heapdiag.iWebfilePending == 1);
  resetHeapWatermark();
  EXPECT(state.heapdiag.iWebfileQueued == 0); EXPECT(state.heapdiag.iWebfileCancelled == 0);
  EXPECT(state.heapdiag.iWebfilePending == 1); EXPECT(state.heapdiag.iWebfilePendingHwm == 1);
  clockMs += 9900; timedOut->poll();
  EXPECT(timedOut->wire.status == 503); EXPECT(state.heapdiag.iWebfileTimeout == 1);
  EXPECT(state.heapdiag.iWebfilePending == 0); EXPECT(state.heapdiag.iWebfileMaxWaitMs == 10000);
  timedOut->poll(); timedOut->cancel();
  EXPECT(state.heapdiag.iWebfileTimeout == 1); EXPECT(state.heapdiag.iWebfileCancelled == 0);
  admitted->cancel(); second->cancel();
}
// TASK-1673: a served file carries a 512-byte stdio buffer, and low total free heap admits one
// stream even while the largest block is still large (two-tab dip: 3.7 KB free, 12.8 KB block).
static void small_file_buffer_and_total_heap_cap() {
  reset(); auto first = sendFile(); first->poll(); EXPECT(first->wire.status == 200); EXPECT(LittleFS.lastBuffer == 512);
  first->cancel();
  reset(); freeHeap = 20000; auto a = sendFile(); auto b = sendFile();
  EXPECT(webFileInFlight == 1); EXPECT(b->wire.status == 0);
  freeHeap = 64000; a->cancel(); b->poll(); EXPECT(b->wire.status == 200); EXPECT(webFileInFlight == 1);
  b->cancel(); reset();
}
#ifdef GZIP_PAGES_TEST
static std::unique_ptr<AsyncWebServerRequest> serve(const std::function<void()>& handler, const char* ifNoneMatch = nullptr) {
  auto request = std::make_unique<AsyncWebServerRequest>();
  requestHeaders.clear();
  if (ifNoneMatch) requestHeaders["If-None-Match"] = ifNoneMatch;
  contentEncodingCollisions = 0;
  webBeginRequest(request.get());
  handler();
  request->start();
  requestHeaders.clear();
  return request;
}
static void files(std::initializer_list<const char*> names) {
  reset(); LittleFS.files.clear();
  for (const char* name : names) LittleFS.files[name] = {};
}
static void gzip_page_etag_and_304() {
  files({"/v2.html.gz", "/v2.html", "/FSexplorer.html.gz"});
  { auto r = serve([&] { sendIndex(currentRequest); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/v2.html.gz");
    EXPECT(r->wire.type == "text/html; charset=UTF-8");
    EXPECT(r->wire.headers.count("Content-Encoding") == 1); EXPECT(r->wire.headers["Content-Encoding"] == "gzip");
    EXPECT(contentEncodingCollisions == 0);
    EXPECT(r->wire.headers["ETag"] == "\"abc1234-/v2.html.gz\""); EXPECT(r->wire.headers["Cache-Control"] == "no-cache"); }
  const unsigned opens = LittleFS.opens;
  { auto r = serve([&] { sendIndex(currentRequest); }, "\"abc1234-/v2.html.gz\"");
    EXPECT(r->wire.status == 304); EXPECT(LittleFS.opens == opens);
    EXPECT(r->wire.headers.count("Content-Encoding") == 0); EXPECT(r->wire.headers["ETag"] == "\"abc1234-/v2.html.gz\""); }
  // A validator of another page or of another build must not give a 304.
  { auto r = serve([&] { sendIndex(currentRequest); }, "\"abc1234-/FSexplorer.html.gz\"");
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/v2.html.gz"); }
  { auto r = serve([&] { sendIndex(currentRequest); }, "\"zzz9999-/v2.html.gz\"");
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/v2.html.gz"); }
}
static void plain_page_fallback_from_an_older_filesystem() {
  // New firmware on a filesystem from before ADR-215: plain pages, no .gz files.
  files({"/v2.html", "/FSexplorer.html"});
  { auto r = serve([&] { sendIndex(currentRequest); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/v2.html");
    EXPECT(r->wire.type == "text/html; charset=UTF-8");
    EXPECT(r->wire.headers.count("Content-Encoding") == 0); EXPECT(contentEncodingCollisions == 0);
    EXPECT(r->wire.headers["ETag"] == "\"abc1234-/v2.html\""); }
  { auto r = serve([&] { sendFSexplorerPage(); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/FSexplorer.html");
    EXPECT(r->wire.headers.count("Content-Encoding") == 0); }
  { auto r = serve([&] { sendIndex(currentRequest); }, "\"abc1234-/v2.html\"");
    EXPECT(r->wire.status == 304); }
  // The gzipped page wins when both exist.
  files({"/v2.html", "/v2.html.gz"});
  { auto r = serve([&] { sendIndex(currentRequest); });
    EXPECT(r->wire.path == "/v2.html.gz"); EXPECT(r->wire.headers["Content-Encoding"] == "gzip"); }
}
static void recovery_page_then_upload_prompt() {
  files({"/FSexplorer.html.gz"});
  { auto r = serve([&] { sendIndex(currentRequest); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/FSexplorer.html.gz");
    EXPECT(r->wire.headers["Content-Encoding"] == "gzip"); EXPECT(contentEncodingCollisions == 0); }
  files({"/settings.ini"});
  { auto r = serve([&] { sendIndex(currentRequest); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.path.empty());  // the PROGMEM upload prompt
    EXPECT(r->wire.type == "text/html; charset=UTF-8"); EXPECT(r->wire.headers.count("Content-Encoding") == 0); }
}
static void handle_file_keeps_serving_on_an_older_filesystem() {
  const char* names[] = {"/settings.ini", "/dallas_labels.ini", "/version.hash"};
  // Older filesystem: plain /FSexplorer.html only. The files must come back, not the prompt.
  files({"/FSexplorer.html", "/v2.html", "/settings.ini", "/dallas_labels.ini", "/version.hash"});
  for (const char* name : names) {
    bool handled = false;
    auto r = serve([&] { handled = handleFile(String(name)); });
    EXPECT(handled); EXPECT(r->wire.status == 200); EXPECT(r->wire.path == name);
    EXPECT(r->wire.headers.count("Content-Encoding") == 0);
  }
  // Filesystem with the gzipped recovery page.
  files({"/FSexplorer.html.gz", "/settings.ini"});
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/settings.ini")); });
    EXPECT(handled); EXPECT(r->wire.path == "/settings.ini"); }
  // TASK-1926: no recovery page at all (a boot-time format after an interrupted filesystem
  // update leaves only the restored files). Existing files are still served, so the marker, the
  // reboot log and a settings backup can be read; only a missing path gets the upload prompt.
  files({"/settings.ini", "/reboot_log.txt", "/.fs_update_incomplete"});
  for (const char* name : {"/reboot_log.txt", "/.fs_update_incomplete", "/settings.ini"}) {
    bool handled = false; auto r = serve([&] { handled = handleFile(String(name)); });
    EXPECT(handled); EXPECT(r->wire.status == 200); EXPECT(r->wire.path == name);
  }
  // The ADR-056 guard on settings.ini still runs first: a failed password check sends nothing.
  httpAuthOk = false;
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/settings.ini")); });
    EXPECT(handled); EXPECT(r->wire.path.empty()); EXPECT(r->wire.status != 200); }
  httpAuthOk = true;
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/nothing.ini")); });
    EXPECT(handled); EXPECT(r->wire.status == 200); EXPECT(r->wire.path.empty()); }  // the upload prompt
  // A missing file is still a 404 for the caller.
  files({"/FSexplorer.html"});
  { bool handled = true; auto r = serve([&] { handled = handleFile(String("/nothing.ini")); });
    EXPECT(!handled); }
}
static void settings_guard_sees_the_canonical_path() {
  // TASK-1934: with an admin password set, every spelling of the settings.ini path (dot segments, doubled slashes;
  // the server has already decoded %XX) reaches the ADR-056 access check before webSendFile().
  files({"/FSexplorer.html.gz", "/settings.ini", "/settings.tmp", "/reboot_log.txt"});
  LittleFS.files["/sat/x.json"] = {};
  const char* aliases[] = {"/./settings.ini", "/x/../settings.ini", "/.//settings.ini", "/sat/../settings.ini",
                           "//settings.ini", "/./settings.tmp", "/sat/../settings.tmp", "/settings.ini"};
  httpAuthOk = false;
  for (const char* name : aliases) {
    bool handled = false; auto r = serve([&] { handled = handleFile(String(name)); });
    EXPECT(handled); EXPECT(r->wire.path.empty());
    if (!r->wire.path.empty()) std::printf("  not checked: %s\n", name);
  }
  // Above the root: no file access at all (the caller sends 404).
  { bool handled = true; auto r = serve([&] { handled = handleFile(String("/../settings.ini")); });
    EXPECT(!handled); EXPECT(r->wire.path.empty()); }
  // With the password: the alias serves the canonical file; other files are served under their canonical path.
  httpAuthOk = true;
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/x/../settings.ini")); });
    EXPECT(handled); EXPECT(r->wire.path == "/settings.ini"); }
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/sat/../reboot_log.txt")); });
    EXPECT(handled); EXPECT(r->wire.path == "/reboot_log.txt"); }
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/sat//x.json")); });
    EXPECT(handled); EXPECT(r->wire.path == "/sat/x.json"); }
}
static void language_pack_served_gzipped() {
  // TASK-1689 (ADR-221): /i18n/<lang>.json exists only as <lang>.json.gz.
  files({"/FSexplorer.html.gz", "/i18n/nl.json.gz", "/i18n/nl.json"});
  { bool handled = false; auto r = serve([&] { handled = handleFile(String("/i18n/nl.json")); });
    EXPECT(handled); EXPECT(r->wire.status == 200); EXPECT(r->wire.path == "/i18n/nl.json.gz");
    EXPECT(r->wire.type == "application/json");
    EXPECT(r->wire.headers.count("Content-Encoding") == 1); EXPECT(r->wire.headers["Content-Encoding"] == "gzip");
    EXPECT(contentEncodingCollisions == 0);
    EXPECT(r->wire.headers["ETag"] == "\"abc1234-/i18n/nl.json.gz\""); }
  { auto r = serve([&] { handleFile(String("/i18n/nl.json")); }, "\"abc1234-/i18n/nl.json.gz\"");
    EXPECT(r->wire.status == 304); }
  // A missing pack, a malformed name or a traversal is not served (the caller sends 404).
  const char* refused[] = {"/i18n/de.json", "/i18n/x.json", "/i18n/abcd.json", "/i18n/NL.json",
                           "/i18n/../settings.ini", "/i18n/nl.json.gz", "/i18n/nl.jsonx"};
  for (const char* name : refused) {
    bool handled = true; auto r = serve([&] { handled = handleFile(String(name)); });
    EXPECT(!handled); EXPECT(r->wire.path.empty());
  }
}
static void progmem_gzip_page_etag_and_encoding() {
  static const uint8_t gz[] = {0x1f, 0x8b, 0x08, 0x00};
  reset();
  const std::string etag = std::string("\"") + _VERSION_GITHASH + "-/update\"";
  { auto r = serve([&] { webSendGzipPage(PSTR("text/html; charset=UTF-8"), gz, sizeof(gz), "/update"); });
    EXPECT(r->wire.status == 200); EXPECT(r->wire.type == "text/html; charset=UTF-8");
    EXPECT(r->wire.headers["Content-Encoding"] == "gzip"); EXPECT(contentEncodingCollisions == 0);
    EXPECT(r->wire.headers["ETag"] == etag); EXPECT(r->wire.headers["Cache-Control"] == "no-cache"); }
  { auto r = serve([&] { webSendGzipPage(PSTR("text/html; charset=UTF-8"), gz, sizeof(gz), "/update"); }, etag.c_str());
    EXPECT(r->wire.status == 304); EXPECT(r->wire.headers.count("Content-Encoding") == 0);
    EXPECT(r->wire.headers["ETag"] == etag); }
  { auto r = serve([&] { webSendGzipPage(PSTR("text/html; charset=UTF-8"), gz, sizeof(gz), "/update"); }, "\"other-/update\"");
    EXPECT(r->wire.status == 200); }
  { auto r = serve([&] { webSendGzipPage(PSTR("text/html; charset=UTF-8"), gz, sizeof(gz)); }, etag.c_str());
    EXPECT(r->wire.status == 200); EXPECT(r->wire.headers.count("ETag") == 0);
    EXPECT(r->wire.headers["Content-Encoding"] == "gzip"); EXPECT(contentEncodingCollisions == 0); }
}
#endif
int main() {
  std::setvbuf(stdout, nullptr, _IONBF, 0);   // a crash must not swallow the FAIL lines already printed
  waits_then_streams_and_preserves_headers(); fifo_queue_cap_and_cancellation();
  low_memory_deadline_wrap_and_safety(); errors_bounds_and_response_ownership(); deferred_metadata_and_file_changes(); reset();
  unwritable_pending_and_null_responses(); reset();
  six_native_connections_progress_without_polling();
  pending_identity_never_hides_tx_or_unrelated_pcbs(); measured_queue_lifecycle_and_reset(); reset();
  small_file_buffer_and_total_heap_cap();
#ifdef GZIP_PAGES_TEST
  gzip_page_etag_and_304(); plain_page_fallback_from_an_older_filesystem(); recovery_page_then_upload_prompt();
  handle_file_keeps_serving_on_an_older_filesystem(); settings_guard_sees_the_canonical_path(); language_pack_served_gzipped();
  progmem_gzip_page_etag_and_encoding(); reset();
  std::printf("gzip pages: production serveGzipPage, handleFile and webSendGzipPage compiled\n");
#endif
  std::printf("%s: production webSendFile scheduling (%d failures)\n", failures ? "FAIL" : "PASS", failures);
  return failures ? 1 : 0;
}
