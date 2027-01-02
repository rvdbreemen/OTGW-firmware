#!/usr/bin/env python3
"""TASK-4055: the PIC firmware route /pic asks for the login and takes only the name of a PIC image.

The test cuts the REAL upgradepic(), picHexPath(), queuePicRefresh(), checkHttpAuth() and isSameOriginRequest() out of
src/OTGW-firmware, compiles them on the host and prints what a request did: the answer, every removed file, the queued
flash, the queued download and the flash status. Class Routes reads the sources only: every route of the web server is in
one of the lists, so a new route turns it red until somebody decides whether it needs the login.

Old-vs-fix: OTGW_FW_DIR points at another src/OTGW-firmware.
NOT covered: a real unit, the login dialog of a browser, the flash and the download themselves.
Run: python tests/test_pic_route_checks_4055.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = Path(os.environ.get("OTGW_FW_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(REPO / "tests"))
import hostcc  # noqa: E402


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
#include <map>
#include <string>
#ifdef _WIN32
#define strncasecmp _strnicmp
#else
#include <strings.h>
#endif
#define F(s) (s)
#define PSTR(s) (s)
#define snprintf_P snprintf
#define strcmp_P strcmp
#define DebugTln(...) ((void)0)
#define DebugTf(...) ((void)0)
#define RESTDebugTln(...) ((void)0)
#define RESTDebugTf(...) ((void)0)
static size_t strlcpy_(char *d, const char *s, size_t n) {
  const size_t l = strlen(s);
  if (n) { const size_t k = l < n - 1 ? l : n - 1; memcpy(d, s, k); d[k] = 0; }
  return l;
}
#define strlcpy strlcpy_

struct { struct { char sDeviceid[32] = "pic16f1847"; int iUpdateCheck = 0; } pic;
         struct { bool bPICactive = false, bESPactive = false; int iPICprogress = 55; char sError[40] = "old"; } flash; } state;
struct { char sHTTPpasswd[41] = ""; } settings;
static bool isPICEnabled() { return true; }
static std::map<std::string, std::string> args, headers;
static std::string sentUser, sentPass;
struct AsyncWebServerRequest {};
static void webBeginRequest(AsyncWebServerRequest *) {}
static const char *argCompat(const char *n) { auto i = args.find(n); return i == args.end() ? "" : i->second.c_str(); }
static const char *headerCompat(const char *n) { auto i = headers.find(n); return i == headers.end() ? "" : i->second.c_str(); }
static const char *hostHeaderCompat() { return "gateway.local"; }
static bool authenticateCompat(const char *u, const char *p) { return sentUser == u && sentPass == p; }
static void webRequestAuth() { puts("HTTP 401"); }
static void sendApiError(int c, const char *) { printf("HTTP %d\n", c); }
static void webSendP(int c, const char *, const char *) { printf("HTTP %d\n", c); }
static void webPushHeader(const char *, const char *) {}
struct { bool remove(const char *p) { printf("REMOVE %s\n", p); return true; } } LittleFS;
"""

MAIN = r"""
int main(int argc, char **argv) {   // key=value: password, user, pass, an argument a:..., a header h:...
  for (int i = 1; i < argc; i++) {
    const std::string s = argv[i];
    const size_t e = s.find('=');
    const std::string k = s.substr(0, e), v = s.substr(e + 1);
    if (k == "password") strlcpy(settings.sHTTPpasswd, v.c_str(), sizeof(settings.sHTTPpasswd));
    else if (k == "user") sentUser = v;
    else if (k == "pass") sentPass = v;
    else if (k[0] == 'a') args[k.substr(2)] = v;
    else if (k[0] == 'h') headers[k.substr(2)] = v;
    else return 3;
  }
  AsyncWebServerRequest r;
  upgradepic(&r);
  if (pendingUpgradePath[0]) printf("FLASH %s\n", pendingUpgradePath);
  if (pendingPicHttpJob != PicHttpJob::None) printf("DOWNLOAD %s\n", pendingPicFile);
  if (state.flash.iPICprogress != 55 || strcmp(state.flash.sError, "old") != 0) puts("STATUS cleared");
  return 0;
}
"""

FOLDER = "/pic16f1847/"
LOGIN = ("password=secret", "user=admin", "pass=secret")
ACTIONS = ("upgrade", "refresh", "delete")
NAME = "gateway.hex"
LONGEST = "g" * 59 + ".hex"   # 63 characters, the longest name that the download slot holds


def done(action, name):
    """What a request that is carried out prints."""
    if action == "upgrade":
        return ["HTTP 200", "FLASH " + FOLDER + name, "STATUS cleared"]
    if action == "refresh":
        return ["HTTP 200", "DOWNLOAD " + name]
    return ["REMOVE " + FOLDER + name, "REMOVE " + FOLDER + name[:name.index(".hex")] + ".ver", "HTTP 303"]


class Requests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        core, rest = read("OTGW-Core.ino"), read("restAPI.ino")
        slots = core[core.index("enum class PicHttpJob"):core.index("// queuePicUpdateCheck")]
        check = "static bool picHexPath("   # the source from before the fix has no such function
        program = "".join([
            STUBS, cut_block(rest, "static bool isSameOriginRequest() {"), cut_block(rest, "bool checkHttpAuth() {"),
            re.search(r"static char pendingUpgradePath\[.*\n", core).group(0), slots, cut_block(core, "bool queuePicRefresh("),
            cut_block(core, check) if check in core else "", cut_block(core, "void upgradepic("), MAIN])
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "route.cpp"
        cpp.write_text(program, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "route.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def ask(self, action, name, *more):
        return subprocess.run([str(self.exe), "a:action=" + action, "a:name=" + name, *more],
                              capture_output=True, text=True, check=True).stdout.splitlines()

    def every_action(self, expected, name, *more):
        for action in ACTIONS:
            with self.subTest(action=action, name=name):
                self.assertEqual(self.ask(action, name, *more), expected or done(action, name))

    def test_without_a_web_password_every_action_works(self):
        self.every_action(None, NAME)

    def test_with_the_login_every_action_works(self):
        self.every_action(None, NAME, *LOGIN)
        self.every_action(None, NAME, *LOGIN, "h:Origin=http://gateway.local")

    def test_without_the_login_nothing_happens(self):
        self.every_action(["HTTP 401"], NAME, "password=secret")
        self.every_action(["HTTP 401"], NAME, "password=secret", "user=admin", "pass=wrong")

    def test_a_page_of_another_site_gets_nothing_done(self):
        self.every_action(["HTTP 403"], NAME, *LOGIN, "h:Origin=http://other.example")
        self.every_action(["HTTP 403"], NAME, *LOGIN, "h:Referer=http://other.example/page")

    def test_a_name_that_leaves_the_folder_is_refused(self):
        for name in ("../settings.ini", "../other.hex", "x/../../settings.ini", "/other.hex", "sub/other.hex",
                     "gateway.hex?/../../settings.ini", "gateway.hex/../../settings.ini"):
            self.every_action(["HTTP 400"], name)

    def test_a_name_that_is_no_hex_file_is_refused(self):
        for name in ("settings.ini", "gateway.ver", "gateway.hex.bak", ".hex", "..", "gate\nway.hex"):
            self.every_action(["HTTP 400"], name)

    def test_a_name_that_does_not_fit_is_refused_and_not_cut_off(self):
        # the last one still ends in .hex after a cut at 79 characters
        for name in ("g" * 60 + ".hex", "g" * 200 + ".hex", "g" * 75 + ".hex" + "g" * 20 + ".hex"):
            self.every_action(["HTTP 400"], name)

    def test_every_name_that_the_file_list_can_show_still_works(self):
        for name in ("gateway 6.6.hex", "my-gateway_v2(1).hex", "a%20b?c#d.hex", LONGEST):
            self.every_action(None, name)


# Routes that change something, or show the page with the settings: the login comes first.
PROTECTED = {"/": "sendIndex", "/index": "sendIndex", "/index.html": "sendIndex", "/v2.html": "sendIndex", "/pic": "upgradepic",
             "/ReBoot": "reBootESP", "/ResetWireless": "resetWirelessButton"}
# Routes with a login of their own further on, and the text that proves it.
OWN_CHECK = {"/api": ("restAPI.ino", "method == HTTP_PATCH || method == HTTP_DELETE) {\n        if (!checkHttpAuth()) return;"),
             "/upload": ("FSexplorer.ino", "if (!checkHttpAuth()) return;\n      if (g_responseSent) return;"),
             "/api/listfiles": ("FSexplorer.ino", "if (!checkHttpAuth()) return;  // 401 already sent"),
             "/safeboot": ("OTGW-ModUpdateServer-esp32.h", "      webBeginRequest(request);\n      if (!checkHttpAuth()) return;")}
# Registrations without a fixed route, and how many there are: /update (page and upload, with their own login), the
# catch-all (the REST API and files, see handleFile()) and the live log (it does nothing with what it receives).
NO_LITERAL = {"path.c_str(": 2, "onNotFound": 1, "addHandler(&otLogWs": 1}
# Read only, open on purpose (ADR-032, ADR-056).
OPEN = {"/settings-help.json", "/favicon.ico", "/FSexplorer.html", "/FSexplorer", "/api/firmwarefilelist"}


class Routes(unittest.TestCase):
    def test_every_route_is_in_a_list(self):
        found = []
        for path in sorted([*FW.glob("*.ino"), *FW.glob("*.h")]):
            code = "\n".join(s for s in read(path.name).split("\n") if not s.lstrip().startswith(("//", "**")))
            found += re.findall(r'\b(?:server|srv)(?:\.|->)(on\((?:AsyncURIMatcher::exact\()?[^,)]+|addHandler\([^)]*|onNotFound)', code)
        found = [re.sub(r'^on\((?:AsyncURIMatcher::exact\()?|"', "", f) for f in found]
        self.assertEqual(sorted(set(found)), sorted(set(PROTECTED) | set(OWN_CHECK) | OPEN | set(NO_LITERAL)))
        for name, times in NO_LITERAL.items():
            self.assertEqual(found.count(name), times, name)

    def test_the_login_is_the_first_step(self):
        sources = read("FSexplorer.ino") + read("OTGW-Core.ino")
        for route, handler in PROTECTED.items():
            with self.subTest(route=route):
                self.assertRegex(sources, r'server\.on\([^;\n]*"%s"\)?,[^;\n]*\b%s\);' % (re.escape(route), handler))
                head = re.search(r"^(?:static )?void %s\(AsyncWebServerRequest ?\* ?request\)\s*\{" % handler, sources, re.M)
                body = re.sub(r"//[^\n]*", "", cut_block(sources, head.group(0)))
                code = [s.strip() for s in body[body.index("{") + 1:].split("\n") if s.strip()]
                self.assertEqual(code[:2], ["webBeginRequest(request);", "if (!checkHttpAuth()) return;"])

    def test_the_other_checks_are_still_there(self):
        for route, (name, text) in OWN_CHECK.items():
            with self.subTest(route=route):
                self.assertIn(text, read(name))


if __name__ == "__main__":
    unittest.main(verbosity=2)
