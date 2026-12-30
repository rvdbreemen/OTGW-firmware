#!/usr/bin/env python3
"""TASK-3379: why an upload to the safeboot updater can end in "Empty reply from server".

The code under test is real, only the socket and the clock are fake:
  - WebServer::handleClient(), _parseRequest(), _parseForm(), _parseFormUploadAborted(), _uploadReadByte() and
    _uploadWriteByte() are cut out of the Arduino core's WebServer library, Stream::timedRead() and readStringUntil()
    out of the core;
  - sameOrigin(), authorized(), handleUpdateDone() and handleUpload() are cut out of safeboot/src/main.cpp.
Not real here: String (a small class on std::string), Update, lwIP, WiFi and WebServer::_handleRequest(), which only
calls handleUpdateDone().

What it shows: when no byte arrives for 5000 ms in the middle of the image (HTTP_MAX_SEND_WAIT, set by handleClient()),
the library aborts the upload, _parseRequest() returns false and the connection is closed without one byte of answer.
All received bytes were read by then, so lwIP closes with a FIN, not with a RST, and curl reports (52) Empty reply.
A write error of the flash does give an answer (HTTP 500), so that is not the cause of an empty reply.

What it does NOT show: why the bytes stopped coming on a real unit. That needs a packet capture on the bench.

Skipped, not passed, without a C++ compiler or without the Arduino core on this machine.

Run: python tests/test_safeboot_upload_gap_3379.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402

SAFEBOOT = REPO / "safeboot" / "src" / "main.cpp"


def core_dir():
    """The Arduino core the safeboot image is built with, or None."""
    for root in (os.environ.get("PLATFORMIO_CORE_DIR"), r"D:\DevData\platformio", str(Path.home() / ".platformio")):
        if root:
            p = Path(root) / "packages" / "framework-arduinoespressif32"
            if (p / "libraries" / "WebServer" / "src" / "Parsing.cpp").is_file():
                return p
    return None


def cut(text, signature):
    """One whole function: from its signature at the start of a line to the first closing brace at the start of a line."""
    hits = [m.start() for m in re.finditer(r"^" + re.escape(signature), text, re.M)]
    assert len(hits) == 1, f"{signature!r} found {len(hits)} times"
    end = text.index("\n}", hits[0]) + 2
    return text[hits[0]:end] + "\n"


def sources(core, safeboot_text):
    ws = core / "libraries" / "WebServer" / "src"
    parsing = (ws / "Parsing.cpp").read_text(encoding="utf-8")
    server = (ws / "WebServer.cpp").read_text(encoding="utf-8")
    header = (ws / "WebServer.h").read_text(encoding="utf-8")
    stream = (core / "cores" / "esp32" / "Stream.cpp").read_text(encoding="utf-8")
    form = cut(parsing, "bool WebServer::_parseForm(")
    vla = "char fastBoundary[fastBoundaryLen];"      # MSVC has no variable length arrays; the length is not under test
    assert form.count(vla) == 1
    form = form.replace(vla, "char fastBoundary[128];")
    return {
        # the types of an upload and the wait times (HTTP_MAX_SEND_WAIT)
        "TYPES": header[header.index("enum HTTPUploadStatus {"):header.index("#include \"middleware/Middleware.h\"")],
        "STREAM": cut(stream, "int Stream::timedRead(") + cut(stream, "String Stream::readStringUntil(char terminator)"),
        "PARSER": cut(parsing, "static char *readBytesWithTimeout(") + cut(parsing, "bool WebServer::_parseRequest(")
        + cut(parsing, "void WebServer::_uploadWriteByte(") + cut(parsing, "int WebServer::_uploadReadByte(")
        + form + cut(parsing, "bool WebServer::_parseFormUploadAborted(") + cut(server, "void WebServer::handleClient("),
        "SAFEBOOT": cut(safeboot_text, "static bool sameOrigin(") + cut(safeboot_text, "static bool authorized(")
        + cut(safeboot_text, "static void handleUpdateDone(") + cut(safeboot_text, "static void handleUpload("),
    }


HARNESS = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <memory>
#include <string>
#include <utility>
#include <vector>
#ifdef _MSC_VER
#define strcasecmp _stricmp
#else
#include <strings.h>
#endif
#define PROGMEM
#define F(x) (x)
#define FPSTR(x) (x)
#define log_v(...) ((void)0)
#define log_e(...) ((void)0)
typedef bool boolean;

// ---- the clock: only delay(), yield() and a read without data move it ----
static uint64_t g_us = 0;
static unsigned long millis() { return (unsigned long)(g_us / 1000); }
static void delay(unsigned long ms) { g_us += (uint64_t)ms * 1000; }
static void yield() { g_us += 1000; }

// ---- String: only what the cut out code uses ----
struct String : std::string {
  String() {}
  String(const char *s) : std::string(s ? s : "") {}
  String(const std::string &s) : std::string(s) {}
  int indexOf(char c, int from = 0) const { size_t p = find(c, from); return p == npos ? -1 : (int)p; }
  int indexOf(const char *s, int from = 0) const { size_t p = find(s, from); return p == npos ? -1 : (int)p; }
  String substring(unsigned a, unsigned b) const {
    if (a > b) std::swap(a, b);
    if (a >= length()) return String();
    return String(substr(a, std::min<size_t>(b, length()) - a));
  }
  String substring(unsigned a) const { return substring(a, (unsigned)length()); }
  bool startsWith(const String &s) const { return compare(0, s.length(), s) == 0; }
  bool equalsIgnoreCase(const String &s) const { return length() == s.length() && strcasecmp(c_str(), s.c_str()) == 0; }
  long toInt() const { return atol(c_str()); }
  void trim() {
    size_t a = find_first_not_of(" \t\r\n"), b = find_last_not_of(" \t\r\n");
    std::string t = (a == npos) ? std::string() : substr(a, b - a + 1);
    assign(t);
  }
  void replace(const char *from, const char *to) {
    for (size_t p = 0; (p = find(from, p)) != npos; p += strlen(to)) std::string::replace(p, strlen(from), to);
  }
};

struct Stream {
  unsigned long _timeout = 1000, _startMillis = 0;
  virtual ~Stream() {}
  virtual int read() = 0;
  void setTimeout(unsigned long t) { _timeout = t; }
  unsigned long getTimeout() { return _timeout; }
  int timedRead();
  String readStringUntil(char terminator);
};
/*STREAM*/

// ---- the connection: what the client sends and when, and what the server does with it ----
struct Wire {
  std::vector<std::pair<unsigned long, std::string>> script;   // at (ms), bytes
  size_t next = 0, pos = 0;
  std::string rx, tx;
  unsigned long start = 0;
  bool open = true;
  long closedAt = -1;
  size_t unreadAtClose = 0;
  void arrive() { while (next < script.size() && start + script[next].first <= millis()) rx += script[next++].second; }
  size_t avail() { arrive(); return rx.size() - pos; }
};
static Wire *g_wire = nullptr;      // the one waiting for accept()

struct NetworkClient : Stream {
  Wire *w = nullptr;
  NetworkClient(Wire *x = nullptr) : w(x) {}
  explicit operator bool() const { return w != nullptr; }
  using Stream::read;
  int read() override {
    if (!w || !w->avail()) { g_us += 100; return -1; }
    return (uint8_t)w->rx[w->pos++];
  }
  size_t readBytes(char *b, size_t n) { size_t i = 0; for (; i < n; i++) { int c = timedRead(); if (c < 0) break; b[i] = (char)c; } return i; }
  size_t readBytes(uint8_t *b, size_t n) { return readBytes((char *)b, n); }
  int available() { return w ? (int)w->avail() : 0; }
  bool connected() { return w && w->open; }
  void clear() { if (w) { w->avail(); w->pos = w->rx.size(); } }
  bool isSSE() { return false; }
};
struct NetworkServer {
  NetworkClient accept() { Wire *w = g_wire; g_wire = nullptr; if (w) w->start = millis(); return NetworkClient(w); }
};

/*TYPES*/

enum HTTPMethod { HTTP_DELETE = 0, HTTP_GET, HTTP_HEAD, HTTP_POST, HTTP_PUT, HTTP_PATCH, HTTP_ANY = 255 };
static const char *_http_method_str[] = {"DELETE", "GET", "HEAD", "POST", "PUT", "PATCH"};
static const char Content_Type[] = "Content-Type";
static const char filename[] = "filename";
#define WEBSERVER_MAX_POST_ARGS 32
namespace mime { enum { html, txt }; static const struct { const char *mimeType; } mimeTable[] = {{"text/html"}, {"text/plain"}}; }

static void handleUpdateDone();
static void handleUpload();
struct RequestHandler {
  RequestHandler *next() { return nullptr; }
  bool canHandle(WebServer &, HTTPMethod m, const String &uri) { return m == HTTP_POST && uri == "/update"; }
  bool canUpload(WebServer &, const String &) { return true; }
  bool canRaw(WebServer &, const String &) { return false; }
  void upload(WebServer &, const String &, HTTPUpload &) { handleUpload(); }
  void raw(WebServer &, const String &, HTTPRaw &) {}
};
struct MiddlewareChain { bool runChain(WebServer &, std::function<bool()> f) { return f(); } };

class WebServer {
public:
  void handleClient();
  HTTPUpload &upload() { return *_currentUpload; }
  NetworkClient &client() { return _currentClient; }
  HTTPMethod method() const { return _currentMethod; }
  String hostHeader() const { return _hostHeader; }
  String header(const char *name) const { return String(name) == "Origin" ? _origin : String(); }
  bool authenticate(const char *, const char *) { return true; }
  void requestAuthentication() { send(401, "text/plain", ""); }
  void send(int code, const char *, const String &content) {
    _responseCode = code;
    if (_currentClient.w) _currentClient.w->tx += "HTTP/1.1 " + std::to_string(code) + "\r\n\r\n" + content;
  }
  bool idle() const { return _currentStatus == HC_NONE; }
private:
  struct RequestArgument { String key, value; RequestArgument *next = nullptr; };
  bool _handleRequest() { handleUpdateDone(); return true; }
  bool _parseRequest(NetworkClient &client);
  bool _parseForm(NetworkClient &client, const String &boundary, uint32_t len);
  bool _parseFormUploadAborted();
  void _uploadWriteByte(uint8_t b);
  int _uploadReadByte(NetworkClient &client);
  void _parseArguments(const String &) { delete[] _currentArgs; _currentArgs = nullptr; _currentArgCount = 0; }
  bool _collectHeader(const char *n, const char *v) { if (String(n).equalsIgnoreCase("Origin")) _origin = v; return true; }
  void collectAllHeaders() {}
  void _clearResponseHeaders() {}
  bool hasArg(const char *) { return false; }
  String arg(const char *) { return String(); }
  NetworkServer _server;
  NetworkClient _currentClient;
  HTTPMethod _currentMethod = HTTP_ANY;
  String _currentUri, _hostHeader, _origin;
  uint8_t _currentVersion = 0;
  HTTPClientStatus _currentStatus = HC_NONE;
  unsigned long _statusChange = 0;
  boolean _nullDelay = true;
  RequestHandler _handler, *_currentHandler = nullptr, *_firstHandler = &_handler;
  int _currentArgCount = 0, _postArgsLen = 0;
  RequestArgument *_currentArgs = nullptr, *_postArgs = nullptr, *_currentHeaders = nullptr;
  std::unique_ptr<HTTPUpload> _currentUpload;
  std::unique_ptr<HTTPRaw> _currentRaw;
  size_t _contentLength = 0;
  int _clientContentLength = 0, _responseCode = 0;
  bool _chunked = false, _collectAllHeaders = false;
  MiddlewareChain *_chain = nullptr;
};
/*PARSER*/

// ---- the updater ----
#define UPDATE_SIZE_UNKNOWN 0xFFFFFFFF
#define U_FLASH 0
static struct {
  std::string got;
  size_t failAfter = (size_t)-1;
  bool ended = false, aborted = false, failed = false;
  bool begin(size_t, int) { got.clear(); ended = aborted = failed = false; return true; }
  size_t write(uint8_t *b, size_t n) { if (got.size() + n > failAfter) { failed = true; return 0; } got.append((char *)b, n); return n; }
  bool end(bool) { ended = true; return true; }
  void abort() { aborted = true; }
  bool hasError() { return failed; }
  const char *errorString() { return "Flash Write Failed"; }
} Update;
static struct { template <class... A> void printf(A...) {} void println(const char *) {} } Serial;
static int g_restarts = 0;
static struct { void restart() { g_restarts++; } } ESP;
static WebServer server;
static String updError;
static char adminPw[41] = "";
/*SAFEBOOT*/

// ---- the scenes ----
static std::string image() {
  std::string s;
  for (int i = 0; i < 60000; i++) s += (char)((i * 7 + i / 251) & 0xFF);
  s.replace(20000, 6, "\r\n----");       // looks like the start of the boundary, and is not
  return s;
}
static const std::string IMG = image();
static const std::string BOUNDARY = "------------------------hosttest3379";
static const std::string HEAD = "--" + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"firmware\"; filename=\"x.ino.bin\"\r\n"
                                "Content-Type: application/octet-stream\r\n\r\n";
static const std::string TAIL = "\r\n--" + BOUNDARY + "--\r\n";
static std::string request() {
  return "POST /update HTTP/1.1\r\nHost: 192.0.2.1\r\nOrigin: http://192.0.2.1\r\nContent-Length: " +
         std::to_string(HEAD.size() + IMG.size() + TAIL.size()) + "\r\nContent-Type: multipart/form-data; boundary=" + BOUNDARY + "\r\n\r\n";
}
typedef std::vector<std::pair<unsigned long, std::string>> Script;

static void scene(const char *name, const Script &script) {
  Wire w;
  w.script = script;
  g_wire = &w;
  g_restarts = 0;
  Update.got.clear();
  Update.ended = Update.aborted = false;
  updError = "";
  const unsigned long t0 = millis();
  server.handleClient();
  while (!server.idle() && millis() - t0 < 600000) server.handleClient();
  w.closedAt = (long)(millis() - t0);
  std::string first = w.tx.substr(0, w.tx.find('\r'));
  std::printf("%s|%s|%d|%ld|%d|%d|%d|%d|%s\n", name, first.c_str(), (int)w.tx.size(), w.closedAt, (int)w.avail(),
              Update.got == IMG && Update.ended ? 1 : 0, Update.aborted ? 1 : 0, g_restarts, updError.c_str());
}
static Script gapAt(size_t at, unsigned long gap) {
  return {{0, request() + HEAD + IMG.substr(0, at)}, {gap, IMG.substr(at) + TAIL}};
}
int main() {
  scene("no gap", {{0, request() + HEAD + IMG + TAIL}});
  scene("gap 4900", gapAt(30000, 4900));
  scene("gap 5100", gapAt(30000, 5100));
  scene("again after 5100", {{0, request() + HEAD + IMG + TAIL}});
  scene("silence for good", {{0, request() + HEAD + IMG.substr(0, 30000)}});
  Script slow = {{0, request() + HEAD}};
  for (int i = 0; i < 20; i++) slow.push_back({(unsigned long)(3000 * (i + 1)), IMG.substr(i * 3000, 3000) + (i == 19 ? TAIL : "")});
  scene("60 s in steps of 3 s", slow);
  scene("6 s before the body", {{0, request()}, {6000, HEAD + IMG + TAIL}});
  scene("no body at all", {{0, request()}});
  scene("connected, nothing sent", {});
  Update.failAfter = 20000;
  scene("flash write fails", {{0, request() + HEAD + IMG + TAIL}});
  return 0;
}
"""


def run_harness(core, safeboot_text):
    """{scene: row} for one text of safeboot/src/main.cpp."""
    cpp_text = HARNESS
    for key, part in sources(core, safeboot_text).items():
        cpp_text = cpp_text.replace(f"/*{key}*/", part)
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / "gap.cpp"
        cpp.write_text(cpp_text, encoding="utf-8")
        exe = hostcc.compile_cpp(cpp, Path(tmp) / "gap")
        out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise AssertionError(f"harness exit code {out.returncode}: {out.stdout}{out.stderr}")
    rows = {}
    for line in out.stdout.splitlines():
        name, first, sent, closed, unread, complete, aborted, restarts, err = line.split("|")
        rows[name] = {"first": first, "sent": int(sent), "closed_ms": int(closed), "unread": int(unread),
                      "complete": complete == "1", "aborted": aborted == "1", "restarts": int(restarts), "err": err}
    return rows


CORE = core_dir()


@unittest.skipUnless(CORE, "Arduino core not found (PLATFORMIO_CORE_DIR)")
@unittest.skipUnless(hostcc.pick(), "no host C++ compiler")
class SafebootUploadGap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run_harness(CORE, SAFEBOOT.read_text(encoding="utf-8"))

    def answered_ok(self, name):
        r = self.rows[name]
        self.assertEqual((r["first"], r["complete"], r["restarts"]), ("HTTP/1.1 200", True, 1), f"{name}: {r}")

    def silent(self, name):
        """Closed without one byte of answer and with nothing left unread: a FIN, which curl calls an empty reply."""
        r = self.rows[name]
        self.assertEqual((r["sent"], r["unread"], r["complete"], r["restarts"]), (0, 0, False, 0), f"{name}: {r}")
        return r

    def test_a_steady_upload_is_answered(self):
        self.answered_ok("no gap")

    def test_a_gap_under_5_s_is_survived(self):
        self.answered_ok("gap 4900")

    def test_a_gap_over_5_s_ends_in_an_empty_reply(self):
        r = self.silent("gap 5100")
        self.assertTrue(r["aborted"], r)
        self.assertEqual(r["err"], "aborted")
        self.assertTrue(5000 <= r["closed_ms"] < 5100, r)

    def test_a_link_that_stays_away_ends_the_same_way(self):
        self.assertTrue(5000 <= self.silent("silence for good")["closed_ms"] < 5100)

    def test_the_limit_is_per_gap_not_for_the_whole_upload(self):
        self.answered_ok("60 s in steps of 3 s")
        self.assertGreaterEqual(self.rows["60 s in steps of 3 s"]["closed_ms"], 60000)

    def test_the_next_upload_on_the_same_updater_works(self):
        self.answered_ok("again after 5100")

    def test_before_the_body_the_updater_waits_longer(self):
        self.answered_ok("6 s before the body")
        self.assertGreater(self.silent("no body at all")["closed_ms"], 10000)

    def test_a_connection_without_a_request_is_closed_silently(self):
        self.assertTrue(5000 <= self.silent("connected, nothing sent")["closed_ms"] < 5100)

    def test_a_flash_error_is_answered_so_it_is_not_the_empty_reply(self):
        r = self.rows["flash write fails"]
        self.assertEqual((r["first"], r["restarts"]), ("HTTP/1.1 500", 0), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
