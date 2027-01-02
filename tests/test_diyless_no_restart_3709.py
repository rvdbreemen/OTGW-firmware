#!/usr/bin/env python3
"""TASK-3709 (GitHub #738): a DIYLESS board gets no software restart and no web update.

Every software restart in the evidence of #738 leaves that board silent until the power is removed. The firmware
therefore refuses or skips each restart it can choose, when restartNeedsPowerCut() is true.

The test cuts the REAL code out of src/OTGW-firmware, compiles it on the host and records every call that matters
(restart, flash, LittleFS, RTC, boot partition, WiFi clear, HTTP answer):
  * the rule itself, for every board mode, module, PIC and IMU state;
  * the nightly restart, the end of the setup portal, /ReBoot, /ResetWireless, GET and POST /update, POST /safeboot;
  * the dead link and the reconnect failures, in the state machine harness of test_wifi_deadlink.py.
class OtherBoards runs the same paths for the OTGW32, the Classic S3 Mini and the S3 Mini Pro. Those tests are green on
the old code as well: that is the proof that nothing changed for them.
class Callers lists every caller of the restart functions. A new one turns it red until somebody decides what it does here.

Old-vs-fix: OTGW_FW_DIR points at another src/OTGW-firmware. Code without the rule gets the rule from this file, so
class Diyless shows the restarts of the old code.
NOT covered: the real board (we have none), WiFiManager's own /restart, /erase and /u pages in the setup portal, a crash
or watchdog reset, and the real portal end (bench run on .63 with the rule forced to true).
Run: python tests/test_diyless_no_restart_3709.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(__file__).resolve().parent.parent
FW = Path(os.environ.get("OTGW_FW_DIR", REPO / "src" / "OTGW-firmware"))
os.environ["OTGW_NETWORK_INO"] = str(FW / "networkStuff.ino")
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_wifi_deadlink as dl  # noqa: E402

RULE_FALLBACK = """inline bool restartNeedsPowerCut() {
  return state.hw.bDiyless || (settings.iBoardMode == 4 && isDiylessModulePossible() && !isPICEnabled()); }
"""


def read(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut_block(src, head):
    """From head to the brace that closes it; strings, chars and comments are skipped."""
    a = src.index(head)
    i, depth = src.index("{", a), 0
    token = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]', re.S)
    for m in token.finditer(src, i):
        if m.group() == "{":
            depth += 1
        elif m.group() == "}":
            depth -= 1
            if depth == 0:
                return src[a:m.end()] + "\n"
    raise AssertionError("no closing brace for " + head)


STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <functional>
#include <map>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define PGM_P const char *
#define snprintf_P snprintf
#define DebugTln(...) ((void)0)
#define DebugTf(...) ((void)0)
#define CSTR(s) (s)
#define HAS_RUNTIME_HW_DETECT 1
#define HAS_REMOTE_TELEMETRY 0
static void ev(const std::string &s) { printf("%s\n", s.c_str()); }
#ifndef __APPLE__
static size_t strlcpy_(char *d, const char *s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
#define strlcpy strlcpy_
#endif

struct String : std::string {
  using std::string::string;
  String() {}
  String(const std::string &s) : std::string(s) {}
  long toInt() const { return atol(c_str()); }
  bool endsWith(const char *e) const { size_t n = strlen(e); return size() >= n && compare(size() - n, n, e) == 0; }
};
enum { NET_WIFI, NET_ETHERNET };
enum { MODULE_KIND_NONE, MODULE_KIND_FLASH_PSRAM };
struct { struct { bool bDiyless = false, bClassicPro = false, bDiylessUploaded = false; } hw; struct { int eMode = NET_WIFI; } net;
         struct { bool bESPactive = false, bFsImageWriting = false; } flash; struct { uint32_t iSeconds = 90000; } uptime; } state;
struct { int iBoardMode = 0; bool bNightlyRestart = true; int iRestartHour = 4;
         struct { bool bEnable = true; const char *sTimezone = "UTC"; } ntp;
         struct { char sStaticIp[16] = "", sSubnet[16] = "", sGateway[16] = "", sDns1[16] = "", sDns2[16] = ""; } wifi; const char *sHostname = "otgw"; } settings;
static bool g_pic = false; static int g_module = MODULE_KIND_NONE;
static bool isPICEnabled() { return g_pic; }
static int platformModuleKind() { return g_module; }
static void doRestart(const char *r) { ev(std::string("RESTART ") + r); }
static void requestDeferredReboot(const char *r) { ev(std::string("RESTART ") + r); }

// ---- time ----
struct TimeZone {}; struct { TimeZone createForZoneName(const char *) { return {}; } } timezoneManager;
static int g_hour = 4;
struct ZonedDateTime { static ZonedDateTime forUnixSeconds64(int64_t, TimeZone) { return {}; } int hour() const { return g_hour; } };

// ---- portal: like WiFiManager 2.0.17, process() returns true only after it closed the portal and freed its server ----
struct WiFiManager {
  bool closed = false;
  bool process() { ev("PORTAL closed"); closed = true; return true; }
  bool getConfigPortalActive() { return !closed; }
  bool stopConfigPortal() { ev(closed ? "CRASH stopConfigPortal() after process()" : "PORTAL stop"); return true; }
  ~WiFiManager() { ev("PORTAL deleted"); }
};
static WiFiManager *s_wifiPortal = nullptr;
enum : uint8_t { WIFI_PENDING_NONE = 0, WIFI_PENDING_ATTEMPT = 1, WIFI_PENDING_START = 2 };   // networkStuff.ino, TASK-3485
static uint8_t wifiBootConnectPending = WIFI_PENDING_NONE;
static void closeWifiPortal() { ev("PORTAL close"); delete s_wifiPortal; s_wifiPortal = nullptr; }   // the real one: test_net_switch_model.py
static void startWiFi(const char *, int) { ev("WIFI start"); }
struct IPAddress { std::string s = "-"; bool fromString(const char *p) { int n = 0; for (const char *c = p; *c; c++) n += *c == '.'; s = p; return n == 3; } };
struct { void setAutoReconnect(bool b) { ev(b ? "WIFI autoreconnect" : "WIFI autoreconnect off"); }
         void config(IPAddress i, IPAddress g, IPAddress n, IPAddress d1, IPAddress d2) { ev("WIFI static " + i.s + " " + g.s + " " + n.s + " " + d1.s + " " + d2.s); }
         void persistent(bool b) { ev(b ? "WIFI persistent" : "WIFI persistent off"); } } WiFi;

// ---- web ----
struct AsyncWebParameter { String v; const String &value() const { return v; } };
struct TempFile { std::string p; explicit operator bool() const { return true; } const char *path() const { return p.c_str(); } void close() {} };
struct AsyncWebServerRequest {
  TempFile _tempFile;
  std::map<std::string, AsyncWebParameter> q; std::function<void()> bye;
  const AsyncWebParameter *getParam(const char *n, bool) const { auto i = q.find(n); return i == q.end() ? nullptr : &i->second; }
  bool authenticate(const char *, const char *) { return true; }
  void onDisconnect(std::function<void()> f) { ev("ONDISCONNECT set"); bye = f; }
};
static void webBeginRequest(AsyncWebServerRequest *) {}
static void webRequestAuth() { ev("HTTP 401"); }
static bool g_auth = true;
static bool checkHttpAuth() { if (!g_auth) ev("HTTP 401"); return g_auth; }
static void webSendP(int c, const char *, const char *b) { ev("HTTP " + std::to_string(c) + " " + b); }
static void webSend(int c, const char *, const char *b) { ev("HTTP " + std::to_string(c) + " " + b); }
static void webSendGzipPage(const char *, const uint8_t *, size_t, const char *p = "success") { ev(std::string("HTTP 200 PAGE ") + p); }
static void resetWiFiSettings() { ev("WIFI cleared"); }
static struct { void end() { ev("MDNS end"); } } MDNS;   // TASK-3723
static void doRedirect(const char *, int, const char *, const char *why) { ev("HTTP 200 countdown"); if (why) requestDeferredReboot(why); }
static bool safebootHandover() { ev("BOOT PARTITION set"); return true; }

// ---- flash ----
static bool LittleFSmounted = true;
#define SETTINGS_FILE "/settings.ini"
#define SETTINGS_UPLOAD_FILE "/settings.upl"
#define strstr_P strstr
#define strcmp_P strcmp
#define DebugT(...) ((void)0)
#define Debugln(...) ((void)0)
static bool s_uploadOk = false;
static bool settingsUploadCommit(bool ok, size_t) { return ok; }   // the real one: test_migrate_settings_upload_guard.py
static bool settingsFileUnread() { return false; }                  // the real one: test_read_settings_no_filesystem_4019.py
static void dallasLabelsFileChanged(const char *) {}
static void satMarkersFileChanged(const char *) {}
static void crashLogCacheFileChanged(const char *) {}
static std::string g_ini;   // the uploaded settings.ini
struct File { size_t at = 0; explicit operator bool() const { return true; } bool available() { return at < g_ini.size(); } void close() {}
  size_t readBytesUntil(char t, char *b, size_t n) { size_t i = 0;
    while (i < n && at < g_ini.size()) { char c = g_ini[at++]; if (c == t) break; b[i++] = c; } return i; } };
struct { File open(const char *, const char *) { return File(); } bool begin() { ev("FS mount"); return true; } void end() { ev("FS unmount"); } size_t totalBytes() { return 700; } } LittleFS;
enum { U_FLASH, U_SPIFFS };
struct { bool begin(size_t, int t) { ev(t == U_SPIFFS ? "FLASH begin fs" : "FLASH begin app"); return true; } bool hasError() { return false; } } Update;
struct esp_partition_t { size_t size; };
enum { ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS };
static const esp_partition_t *esp_partition_find_first(int, int, void *) { static esp_partition_t p{720896}; return &p; }
static bool fsWriterPauseAndFlush(int) { ev("FSWRITER paused"); return true; }
static void fsWriterResume() {}
static void fsOtaRtcFill() { ev("RTC snapshot"); }
static void fsOtaRtcWipe() {}
static bool satStateLoaded() { return true; }
static void logBootSignature(const char *) {}
static bool g_spare = false;
static bool hasSpareAppOtaSlot() { return g_spare; }
static bool hasSafeboot() { return !g_spare; }
static size_t platformFreeSketchSpace() { return 0x200000; }
enum { HTTP_GET, HTTP_POST };
typedef std::function<void(AsyncWebServerRequest *)> H;
typedef std::function<void(AsyncWebServerRequest *, const String &, size_t, uint8_t *, size_t, bool)> U;
struct AsyncWebServer {
  std::map<std::string, H> h; std::map<std::string, U> u;
  void on(const char *p, int m, H f) { h[std::to_string(m) + p] = f; }
  void on(const char *p, int m, H f, U g) { h[std::to_string(m) + p] = f; u[p] = g; }
};
"""

CLASS_HEAD = r"""
enum class UploadTarget { None, Firmware, Filesystem };
struct Srv {
  bool _serial_output = false, _authenticated = false, _routesRegistered = false, _updateFinalized = false, _satLoadedAtFsStart = false;
  AsyncWebServer *_server = nullptr; String _username, _password; char _updaterError[128] = "";
  const uint8_t *_serverIndex = nullptr, *_serverSuccess = nullptr; size_t _serverIndexLen = 0, _serverSuccessLen = 0;
  UploadTarget _uploadTarget = UploadTarget::None; size_t _uploadExpectedBytes = 0, _uploadWrittenBytes = 0; uint32_t _uploadBlockIndex = 0;
  void _dropKeptFiles() {} void _keepFiles() { ev("FILES kept"); } void _setUpdaterError() {}
  void _handleUploadAbort() { ev("ABORT cleanup"); }
  void _handleUploadWrite(uint8_t *, size_t) { ev("FLASH write"); }
  void _handleUploadEnd(size_t) { ev("FLASH end"); state.flash.bESPactive = false; }
"""

MAIN = r"""
static void board(const std::string &b) {
  if (b == "diyless")        { settings.iBoardMode = 4; g_module = MODULE_KIND_FLASH_PSRAM; state.hw.bDiyless = true; }
  else if (b == "otgw32")    { settings.iBoardMode = 2; }
  else if (b == "classic")   { settings.iBoardMode = 1; g_module = MODULE_KIND_FLASH_PSRAM; g_pic = true; }
  else if (b == "pro")       { settings.iBoardMode = 3; g_module = MODULE_KIND_FLASH_PSRAM; g_pic = true; state.hw.bClassicPro = true; }
  else exit(3);
}
int main(int argc, char **argv) {
  if (argc < 3) return 2;
  const std::string what = argv[1];
  if (what == "rule") {   // mode diyless-running module pic imu
    settings.iBoardMode = atoi(argv[2]); state.hw.bDiyless = atoi(argv[3]) != 0; g_module = atoi(argv[4]);
    g_pic = atoi(argv[5]) != 0; state.hw.bClassicPro = atoi(argv[6]) != 0;
    printf("%d\n", restartNeedsPowerCut() ? 1 : 0); return 0;
  }
  if (what == "restored") {   // a DIYLESS unit after a USB update: mode 0, then the backup is uploaded and /ReBoot called
    g_module = MODULE_KIND_FLASH_PSRAM; g_pic = argc > 3; g_ini = argv[2]; noteUploadedBoardMode();
    AsyncWebServerRequest q; reBootESP(&q); return 0;
  }
  board(argv[2]);
  if (what == "uploads") {   // then per upload: path, 1 = arrived whole / 0 = failed, content; prints the flag; ends with /ReBoot
    for (int i = 3; i + 2 < argc; i += 3) {
      AsyncWebServerRequest q; q._tempFile.p = argv[i]; s_uploadOk = argv[i + 1][0] == '1';
      if (s_uploadOk) g_ini = argv[i + 2];
      uploadFinal(&q, 0, 10);
      printf("UPLOADED %d\n", state.hw.bDiylessUploaded ? 1 : 0);
    }
    AsyncWebServerRequest q; reBootESP(&q); return 0;
  }
  AsyncWebServerRequest r;
  for (int i = 3; i < argc; i++) {   // name=value: a query parameter, or a switch of the harness
    std::string a = argv[i]; size_t e = a.find('='); std::string n = a.substr(0, e), v = a.substr(e + 1);
    if (n == "hour") g_hour = atoi(v.c_str()); else if (n == "auth") g_auth = v == "1"; else if (n == "spare") g_spare = v == "1";
    else r.q[n].v = String(v);
  }
  AsyncWebServer web; Srv s; s.setup(&web, "/update", "", "");
  if (what == "nightly") runNightlyRestartCheck();
  else if (what == "portal") {
    auto put = [&](const char *k, char *d) { if (r.q.count(k)) snprintf(d, 16, "%s", r.q[k].v.c_str()); };
    put("ip", settings.wifi.sStaticIp); put("sn", settings.wifi.sSubnet); put("gw", settings.wifi.sGateway); put("dns", settings.wifi.sDns1);
    s_wifiPortal = new WiFiManager; loopWifiPortal();
    printf("PENDING %d PORTAL %s\n", wifiBootConnectPending ? 1 : 0, s_wifiPortal ? "kept" : "gone");
  }
  else if (what == "reboot") reBootESP(&r);
  else if (what == "resetwifi") resetWirelessButton(&r);
  else if (what == "safeboot") web.h[std::to_string(HTTP_POST) + "/safeboot"](&r);
  else if (what == "updatepage") web.h[std::to_string(HTTP_GET) + "/update"](&r);
  else if (what == "emptypost") web.h[std::to_string(HTTP_POST) + "/update"](&r);
  else if (what == "upload") {
    uint8_t d[4] = {0};
    web.u["/update"](&r, String("image.bin"), 0, d, 4, false);
    web.u["/update"](&r, String("image.bin"), 4, d, 4, true);
    web.h[std::to_string(HTTP_POST) + "/update"](&r);
    if (r.bye) r.bye();
    printf("ACTIVE %d\n", state.flash.bESPactive ? 1 : 0);
  }
  else return 3;
  return 0;
}
"""


def program(mutate=None):
    h, upd, net, fs, ino = (read(n) for n in ("OTGW-firmware.h", "OTGW-ModUpdateServer-esp32.h", "networkStuff.ino",
                                               "FSexplorer.ino", "OTGW-firmware.ino"))
    m = re.search(r"// \[restart-power-cut:begin\].*?// \[restart-power-cut:end\]\n", h, re.S)
    parts = [cut_block(h, "inline bool isDiylessModulePossible()"), m.group(0) if m else RULE_FALLBACK,
             cut_block(ino, "static void runNightlyRestartCheck()"),
             cut_block(net, "void applyWifiStaticIp()\n{") if "applyWifiStaticIp()" in net else "",
             cut_block(net, "static void loopWifiPortal()"),
             cut_block(fs, "static void noteUploadedBoardMode()") if "noteUploadedBoardMode()" in fs else "static void noteUploadedBoardMode() {}\n",
             "static void uploadFinal(AsyncWebServerRequest *request, size_t index, size_t len) {\n"
             + cut_block(fs[fs.index("void handleFileUpload("):], "    if (request->_tempFile) {\n      const bool settingsUpload") + "}\n",
             cut_block(fs, "void reBootESP("), cut_block(fs, "void resetWirelessButton("), CLASS_HEAD]
    parts += [cut_block(upd, head) for head in (
        "void setup(AsyncWebServer *server, const String& path, const String& username", "void _resetUploadTracking()",
        "bool _uploadAuthorized(", "size_t _parseUploadTotalSize(", "bool _isFilesystemTarget(", "void _handleUpload(",
        "void _handleUploadStart(")]
    code = "".join(parts) + "};\n"
    if mutate:
        old, new = mutate
        assert old in code, "mutant text not found: " + old
        code = code.replace(old, new)
    return STUBS + code + MAIN


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("real")

    @classmethod
    def build(cls, name, mutate=None):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(program(mutate), encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + ".exe"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return exe

    def run_(self, *args, exe=None):
        return subprocess.run([str(exe or self.exe), *map(str, args)], capture_output=True, text=True,
                              check=True).stdout.splitlines()

    def assertUntouched(self, out):
        for line in out:
            self.assertNotRegex(line, r"^(RESTART|FLASH|FS |FSWRITER|FILES|RTC|BOOT|ONDISCONNECT|ABORT|CRASH|WIFI cleared)", out)


FS_IMAGE = ("cmd=100", "size=720896")
APP_IMAGE = ("cmd=0", "size=1000", "spare=1")


class Diyless(Base):
    def test_nightly(self):
        self.assertEqual(self.run_("nightly", "diyless"), [])

    def test_portal_end_goes_on_without_a_restart(self):
        self.assertEqual(self.run_("portal", "diyless"),
                         ["PORTAL closed", "PORTAL close", "PORTAL deleted", "WIFI autoreconnect", "WIFI persistent", "PENDING 1 PORTAL gone"])

    def test_portal_end_applies_the_static_ip_again(self):
        """The portal switched the station off; Arduino's NetworkInterface::destroyNetif() then forgets the static IP."""
        ip = ("ip=192.0.2.10", "sn=255.255.255.0", "gw=192.0.2.1", "dns=192.0.2.53")
        self.assertEqual(self.run_("portal", "diyless", *ip),
                         ["PORTAL closed", "PORTAL close", "PORTAL deleted", "WIFI static 192.0.2.10 192.0.2.1 %s 192.0.2.53 -" % ip[1][3:],
                          "WIFI autoreconnect", "WIFI persistent", "PENDING 1 PORTAL gone"])
        self.assertNotIn("WIFI static", " ".join(self.run_("portal", "diyless", "ip=192.0.2.10", "sn=bad", "gw=192.0.2.1")))
        without = self.build("m_static", ("      applyWifiStaticIp();", "      "))   # the call removed: the address is lost
        self.assertNotIn("WIFI static", " ".join(self.run_("portal", "diyless", *ip, exe=without)))

    def test_reboot_is_refused_and_force_restarts(self):
        for q in ((), ("force=0",)):
            out = self.run_("reboot", "diyless", *q)
            self.assertUntouched(out)
            self.assertRegex(out[0], r"^HTTP 409 .*Remove the power for 10 seconds")
        self.assertIn("RESTART User reboot (/ReBoot)", self.run_("reboot", "diyless", "force=1"))
        self.assertEqual(self.run_("reboot", "diyless", "force=1", "auth=0"), ["HTTP 401"])

    def test_reset_wireless(self):
        out = self.run_("resetwifi", "diyless")
        self.assertUntouched(out)
        self.assertRegex(out[0], r"^HTTP 409 Nothing changed\. ")
        out = self.run_("resetwifi", "diyless", "powercut=1")
        self.assertRegex(out[0], r"^HTTP 200 Wi-Fi cleared: remove the power")
        # TASK-3759: WiFi stays on, so the station object that mDNS points to stays too and mDNS can run on
        self.assertEqual(out[1:], ["WIFI cleared"])

    def test_safeboot_is_refused_before_the_boot_partition(self):
        out = self.run_("safeboot", "diyless")
        self.assertUntouched(out)
        self.assertRegex(out[0], r"^HTTP 409 Flash error: ")

    def test_uploads_are_refused_before_anything_is_touched(self):
        for q in (FS_IMAGE, APP_IMAGE):
            out = self.run_("upload", "diyless", *q)
            self.assertUntouched(out)
            self.assertRegex(out[0], r"^HTTP 409 Flash error: .*over USB")
            self.assertEqual(out[1:], ["ACTIVE 0"])

    def test_post_without_a_file(self):
        out = self.run_("emptypost", "diyless")
        self.assertUntouched(out)
        self.assertRegex(out[0], r"^HTTP 409 Flash error: ")

    def test_update_page_says_usb(self):
        out = self.run_("updatepage", "diyless")
        self.assertNotIn("HTTP 200 PAGE /update", out)
        self.assertIn("Update it over USB", out[0])

    def test_restored_settings_of_a_diyless_board(self):
        """RAM still says mode 0 after the upload; the restart that applies the file is refused."""
        long = '{"hostname": "x,y", "a": "' + "z" * 200 + '",\n '
        for ini in (long + '"boardmode": 4,\n "b": 1}', long + '"b": 1, "boardmode":"4"}', '{"boardmode":4}'):
            out = self.run_("restored", ini)
            self.assertUntouched(out)
            self.assertRegex(out[0], r"^HTTP 409 ")
        for ini in (long + '"boardmode": 0}', long + '"boardmode": 1, "b": 4}', '{"b": 4}', ""):
            self.assertIn("RESTART User reboot (/ReBoot)", self.run_("restored", ini))
        self.assertIn("RESTART User reboot (/ReBoot)", self.run_("restored", '{"boardmode": 4}', "pic"))

    def test_which_upload_sets_the_flag(self):
        """otgw-architect's cases. An upload that breaks off never reaches this block, so it changes nothing."""
        up, four, one = "/settings.upl", '{"boardmode": 4}', '{"boardmode": 1}'
        flags = lambda *a: [l for l in self.run_("uploads", "diyless", *a) if l.startswith("UPLOADED")]
        self.assertEqual(flags(up, 1, four, up, 1, one), ["UPLOADED 1", "UPLOADED 0"])
        self.assertEqual(flags(up, 1, four, up, 1, '{"hostname": "a"}'), ["UPLOADED 1", "UPLOADED 0"])
        self.assertEqual(flags(up, 0, four), ["UPLOADED 0"])                          # failed: stays off
        self.assertEqual(flags(up, 1, four, up, 0, one), ["UPLOADED 1", "UPLOADED 1"])   # failed: stays on
        self.assertEqual(flags("/notes.json", 1, four), ["UPLOADED 0"])
        self.assertEqual(flags(up, 1, four, "/notes.json", 1, one), ["UPLOADED 1", "UPLOADED 1"])
        # Running on the DIYLESS pins, another board uploaded: still refused.
        self.assertRegex(self.run_("uploads", "diyless", up, 1, one)[-1], r"^HTTP 409 ")

    def test_rule(self):
        for mode in range(5):
            for running in (0, 1):
                for module in (0, 1):
                    for pic in (0, 1):
                        for imu in (0, 1):
                            want = running or (mode == 4 and module and not pic and not imu)
                            got = self.run_("rule", mode, running, module, pic, imu)
                            self.assertEqual(got, ["1" if want else "0"], (mode, running, module, pic, imu))

    def test_mutants(self):
        """Each guard removed: the path restarts or touches flash again."""
        cases = {
            "nightly": ("if (restartNeedsPowerCut()) {   // TASK-3709\n    DebugTln", "if (false) {\n    DebugTln", ("nightly",), "RESTART"),
            "portal": ("if (restartNeedsPowerCut()) {\n      // TASK-3709: no software", "if (false) {\n      // ", ("portal",), "RESTART"),
            "stop": ("closeWifiPortal();\n      applyWifi", "s_wifiPortal->stopConfigPortal();\n      closeWifiPortal();\n      applyWifi", ("portal",), "CRASH"),
            "reboot": ("if (restartNeedsPowerCut() && !(force", "if (false && !(force", ("reboot",), "RESTART"),
            "reset": ("if (restartNeedsPowerCut()) {\n    // TASK-3709: clear only", "if (false) {\n    //", ("resetwifi",), "RESTART"),
            "safeboot": ("if (restartNeedsPowerCut()) {   // TASK-3709: before the boot", "if (false) {   //", ("safeboot",), "RESTART"),
            "final": ("if (restartNeedsPowerCut()) {\n          webSendP(409", "if (false) {\n          webSendP(409", ("emptypost",), "RESTART"),
            "start": ("if (restartNeedsPowerCut()) {\n      strlcpy(", "if (false) {\n      strlcpy(", ("upload", *FS_IMAGE), "FS unmount"),
        }
        for name, (old, new, args, bad) in cases.items():
            with self.subTest(name):
                exe = self.build("m_" + name, (old, new))
                out = self.run_(args[0], "diyless", *args[1:], exe=exe)
                self.assertTrue(any(l.startswith(bad) for l in out), out)


class OtherBoards(Base):
    """Green on the old code too: nothing changed for these boards."""
    BOARDS = ("otgw32", "classic", "pro")

    def same(self, want, *args):
        for b in self.BOARDS:
            with self.subTest(b):
                self.assertEqual(self.run_(args[0], b, *args[1:]), want)

    def test_nightly(self):
        self.same(["RESTART [nightly] scheduled restart"], "nightly")
        self.same([], "nightly", "hour=5")

    def test_portal_end(self):
        self.same(["PORTAL closed", "RESTART WiFi: configured through the config portal", "PENDING 0 PORTAL kept"], "portal")

    def test_reboot(self):
        self.same(["HTTP 200 countdown", "RESTART User reboot (/ReBoot)"], "reboot")
        self.same(["HTTP 200 countdown", "RESTART User reboot (/ReBoot)"], "reboot", "force=1")

    def test_uploaded_board_mode_4_does_not_matter(self):
        for b in self.BOARDS:
            with self.subTest(b):
                out = self.run_("uploads", b, "/settings.upl", 1, '{"boardmode": 4}')
                self.assertEqual(out[1:], ["HTTP 200 countdown", "RESTART User reboot (/ReBoot)"])

    def test_reset_wireless(self):
        self.same(["WIFI cleared", "HTTP 200 countdown", "RESTART Reset wireless settings"], "resetwifi")

    def test_safeboot(self):
        self.same(["BOOT PARTITION set", "HTTP 200 Restarting into the firmware updater...", "RESTART [OTA] handover to safeboot"], "safeboot")

    def test_update_page(self):
        self.same(["HTTP 200 PAGE /update"], "updatepage")

    def test_uploads(self):
        end = ["FLASH write", "FLASH write", "FLASH end", "HTTP 200 PAGE success", "RESTART [OTA] Rebooting...", "ABORT cleanup", "ACTIVE 0"]
        self.same(["ONDISCONNECT set", "FSWRITER paused", "FILES kept", "RTC snapshot", "FS unmount", "FLASH begin fs"] + end,
                  "upload", *FS_IMAGE)
        self.same(["ONDISCONNECT set", "FLASH begin app"] + end, "upload", *APP_IMAGE)


class WifiSupervisor(unittest.TestCase):
    setUpClass = classmethod(dl.WifiDeadLinkStateMachine.setUpClass.__func__)
    tearDownClass = classmethod(dl.WifiDeadLinkStateMachine.tearDownClass.__func__)

    def run_sc(self, sc, power_cut):
        out = subprocess.run([str(self.exe["rel"]), sc, "0", "0", "0", "0", "1" if power_cut else "0"],
                             capture_output=True, text=True, check=True).stdout
        return dl.parse(out)

    def test_dead_link_reconnects_only(self):
        r = self.run_sc("dead_long", True)
        self.assertIsNone(r["RESTART"])
        self.assertGreaterEqual(r["SUM"]["forced"], 2)
        gaps = [b - a for a, b in zip(r["FORCEDAT"], r["FORCEDAT"][1:])]
        self.assertTrue(all(g >= 15 * 60 for g in gaps), gaps)

    def test_reconnect_failures_keep_trying(self):
        r = self.run_sc("dead_no_dhcp_lowfree", True)
        self.assertIsNone(r["RESTART"])
        self.assertTrue(any("no restart on this board, retrying" in l for _, l in r["LOG"]), r["LOG"][-5:])

    def test_boot_with_the_router_down_never_restarts(self):
        self.assertIsNone(self.run_sc("boot_pending_down", True)["RESTART"])

    def test_other_boards_still_restart(self):
        self.assertEqual(self.run_sc("dead_long", False)["RESTART"][1], "WiFi: connected but no traffic")
        self.assertEqual(self.run_sc("dead_no_dhcp_lowfree", False)["RESTART"][1], "WiFi: too many reconnect failures")


class Callers(unittest.TestCase):
    # file: calls. New number? Decide what the new caller does when restartNeedsPowerCut() is true, then change it here.
    # TASK-3628, the 4th in networkStuff.ino: ethDeadRestart(), for a dead wire. It does not ask, because a board that needs
    # the power cut never starts Ethernet: that board has the LOLIN module by eFuse (isDiylessModulePossible()), and
    # initEthernet() runs only when that same eFuse says no LOLIN (class PowerCutBoardHasNoWire).
    # TASK-3710, the 2nd in FSexplorer.ino: doRedirect() without memory for its page still restarts. Both of its callers, /ReBoot
    # and /ResetWireless, have answered 409 or returned before that when restartNeedsPowerCut() is true.
    # TASK-2038, the 5th in networkStuff.ino: the app that answers nobody (ADR-330). It stands behind the same question as its
    # neighbour "connected but no traffic": restartNeedsPowerCut() counts as "cap reached", so that board only reconnects
    # (test_app_starved_2038.py, test_a_board_that_needs_a_power_cut_only_reconnects).
    # TASK-3832, the 6th in networkStuff.ino: a cable that is back without an address (ADR-400). ethRestartFirst() asks
    # ethAwayMayRestart(), and that asks restartNeedsPowerCut() (test_restart_before_emergency_3832.py, test_ac10_no_restart_possible).
    # TASK-3838, the 7th in networkStuff.ino: no web request answered on the wire (ADR-399). ethAppStarvedCheck() asks
    # restartNeedsPowerCut() itself (test_eth_app_starved_3838.py, test_one_record_and_nothing_else).
    KNOWN = {
        "doRestart": {"OTGW-firmware.ino": 2, "networkStuff.ino": 7, "helperStuff.ino": 1},
        "requestDeferredReboot": {"FSexplorer.ino": 2, "OTGW-ModUpdateServer-esp32.h": 2},
        "platformRestart": {"helperStuff.ino": 1},
        r"ESP\.restart|esp_restart|ESP\.reset": {"platform_esp32.h": 1},
    }

    def test_ethernet_starts_only_on_a_confirmed_otgw32(self):
        files = [p for p in sorted(FW.rglob("*")) if p.suffix in (".ino", ".h", ".cpp")]
        calls = [l.strip() for p in files for l in p.read_text(encoding="utf-8", errors="replace").splitlines()
                 if re.search(r"\binitEthernet\s*\(", l.split("//")[0]) and not l.startswith("void")]
        self.assertEqual(calls, ["if (isConfirmedOtgw32()) initEthernet();"], "see the note at KNOWN")

    def test_no_new_restart_path(self):
        files = [p for d in (FW, FW.parent / "libraries" / "Platform") for p in sorted(d.rglob("*")) if p.suffix in (".ino", ".h", ".cpp")]
        self.assertTrue(files)
        for name, want in self.KNOWN.items():
            got = {}
            for p in files:
                src = p.read_text(encoding="utf-8", errors="replace")
                src = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', src)
                src = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", src), flags=re.S)
                src = re.sub(r"\bvoid\s+(?:%s)\s*\(" % name, "", src)   # declarations and definitions
                n = len(re.findall(r"\b(?:%s)\s*\(" % name, src))
                if n:
                    got[p.name] = n
            self.assertEqual(got, want, name)


EXCLUSION = r"""
#include <cstdio>
#include "%(module_kind)s"
#define HAS_RUNTIME_HW_DETECT 1
#define HAS_DIRECT_OT 1
%(modes)s
struct { struct { bool bDiyless, bClassicPro, bDiylessUploaded; OTGWHardwareMode eMode; } hw; } state;
struct { int iBoardMode; } settings;
static PlatformModuleEfuse g_efuse; static bool g_pic, g_psram;
static bool isPICEnabled() { return g_pic; }
static bool psramFound() { return g_psram; }
static PlatformModuleKind platformModuleKind() { return platformModuleKindFrom(g_efuse); }
static int8_t platformModuleLolinVerdict() { return platformModuleLolinVerdict(g_efuse); }
%(functions)s
int main() {
  long cut = 0, wire = 0, both = 0;
  // every eFuse code in the tables and one unknown code of each, every board mode, every other input of the two rules
  for (int pkg = 0; pkg <= 2; pkg++) for (int flash = 0; flash <= 3; flash++) for (int psram = 0; psram <= 5; psram++)
  for (int mode = 0; mode <= 4; mode++) for (int hw = HW_MODE_UNKNOWN; hw <= HW_MODE_DEGRADED; hw++) for (int bits = 0; bits < 32; bits++) {
    g_efuse = {(uint8_t)pkg, (uint8_t)flash, 0, (uint8_t)psram, 0};
    settings.iBoardMode = mode; state.hw.eMode = (OTGWHardwareMode)hw;
    g_pic = bits & 1; g_psram = bits & 2; state.hw.bClassicPro = bits & 4; state.hw.bDiylessUploaded = bits & 8;
    // Set only on this module (test_diyless_flag_has_one_writer). bClassicPro is not tied to it: no assumption on when its probe ran.
    state.hw.bDiyless = (bits & 16) && platformModuleKind() == MODULE_KIND_FLASH_PSRAM;
    const bool c = restartNeedsPowerCut(), w = isConfirmedOtgw32();
    cut += c; wire += w; both += c && w;
  }
  printf("%%ld %%ld %%ld\n", cut, wire, both);
}
"""


class PowerCutBoardHasNoWire(unittest.TestCase):
    """The reason why ethDeadRestart() does not ask restartNeedsPowerCut(), on the real functions and the real eFuse decode."""

    def counts(self, change=lambda s: s):
        src = read("OTGW-firmware.h")
        heads = ("isLolinModule", "isOtgw32HardwarePossible", "isDiylessModulePossible", "restartNeedsPowerCut", "isConfirmedOtgw32")
        code = change("".join(cut_block(src, "inline bool %s()" % h) for h in heads))
        modes = re.search(r"enum\s+(?:class\s+)?OTGWHardwareMode[^{]*\{.*?\};", read("Hardwaretypes.h"), re.S).group(0)
        kind = (FW.parent / "libraries" / "Platform" / "src" / "module_kind.h").as_posix()
        with tempfile.TemporaryDirectory() as d:
            cpp, exe = Path(d) / "exclusion.cpp", Path(d) / "exclusion.exe"
            cpp.write_text(EXCLUSION % {"module_kind": kind, "modes": modes, "functions": code}, encoding="utf-8")
            if compile_cpp(cpp, exe) is None:
                self.skipTest("no host C++ compiler")
            return [int(n) for n in subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=60).stdout.split()]

    def test_diyless_flag_has_one_writer(self):
        """The model sets bDiyless only on the LOLIN module: one writer, in the branch after !isDiylessModulePossible()."""
        files = [p for p in sorted(FW.rglob("*")) if p.suffix in (".ino", ".h", ".cpp")]
        writer = r"\bhw\.bDiyless\s*=(?!=)"
        self.assertEqual({p.name: n for p in files if (n := len(re.findall(writer, p.read_text(encoding="utf-8", errors="replace"))))},
                         {"OTGW-firmware.ino": 1})
        src = read("OTGW-firmware.ino")
        refused = cut_block(src, "if (!isDiylessModulePossible())").rstrip("\n")   # cut_block() adds a line end
        after = src[src.index(refused) + len(refused):]
        accepted = re.match(r"\s*else\s*\{", after)
        self.assertTrue(accepted, after[:80])
        self.assertRegex(cut_block(after, "else"), writer)

    def test_never_both(self):
        cut, wire, both = self.counts()
        self.assertGreater(cut, 0)
        self.assertGreater(wire, 0)
        self.assertEqual(both, 0)

    def test_red_when_the_lolin_check_goes(self):
        def change(s):
            self.assertEqual(s.count(" && !isLolinModule()"), 1)
            return s.replace(" && !isLolinModule()", "")
        self.assertGreater(self.counts(change)[2], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
