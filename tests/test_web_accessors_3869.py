#!/usr/bin/env python3
"""TASK-3869 (A1): the web accessors give the text of the request itself instead of a copy of 79 or 159 characters.

HOST evidence, on the REAL code cut out of the sources and compiled: argCompat(), headerCompat(), hostHeaderCompat() and
uriCompat() from webServerCompat.h, isSameOriginRequest() and the first lines of processAPI() (path to 414) from restAPI.ino.
The request is a stub with std::string. NOT run here: the web server and the life of the request object.

SameOrigin and LongPath describe what did NOT change: they are green on the old code too (OTGW_RESTAPI_INO and
OTGW_WEBCOMPAT_H point at older copies). Accessors is red on the old code.
Run: python tests/test_web_accessors_3869.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_settings_decimal_comma_3733 import base, cut, text

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))
COMPAT = Path(os.environ.get("OTGW_WEBCOMPAT_H", FW / "webServerCompat.h"))

CPP = r"""
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <map>
#include <string>
class __FlashStringHelper;
typedef const char* PGM_P;
#define PSTR(s) (s)
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define strcmp_P strcmp
#define strlcpy_P testStrlcpy
static size_t testStrlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy testStrlcpy
static int testStrncasecmp(const char* a, const char* b, size_t n) { for (; n; n--, a++, b++) { int d = tolower((unsigned char)*a) - tolower((unsigned char)*b); if (d || !*a) return d; } return 0; }
#define strncasecmp testStrncasecmp
#define RESTDebugTln(...) do {} while (0)
#define RESTDebugTf(...) do {} while (0)
struct Str { std::string s; const char* c_str() const { return s.c_str(); } };
struct Pair { Str v; const Str& value() const { return v; } };
typedef Pair AsyncWebParameter; typedef Pair AsyncWebHeader;
struct Request {
  std::map<std::string, Pair> post, query, headers; Str hostText, urlText;
  static const Pair* find(const std::map<std::string, Pair>& m, const char* n) { auto i = m.find(n); return i == m.end() ? nullptr : &i->second; }
  const Pair* getParam(const char* n, bool isPost) const { return find(isPost ? post : query, n); }
  const Pair* getHeader(const char* n) const { return find(headers, n); }
  const Str& host() const { return hostText; }
  const Str& url() const { return urlText; }
};
static Request* currentRequest = nullptr;
@@ACCESSORS@@
@@ORIGIN@@
static int g_status;
static void webSendP(int s, const char*, const char*) { g_status = s; }
static void longPath() {
  static struct { char before[8]; char URI[50]; char after[8]; } m;   // the neighbours show a write outside the buffer
  memset(&m, '#', sizeof m); g_status = 0;
  auto& URI = m.URI; static char originalURI[sizeof(URI)];
  [&] {
@@PATH@@
  }();
  printf("%d|%d|%d\n", g_status, (int)strlen(URI), (int)(std::string(m.before, 8) + std::string(m.after, 8) == std::string(16, '#')));
}
// stdin: one line per question, fields separated by a tab; "-" is a header that is not there
int main() {
  std::string line;
  if (*argCompat("a") || *headerCompat("a") || *hostHeaderCompat() || *uriCompat()) { puts("no request: not empty"); return 1; }
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    std::string f[4]; size_t n = 0;
    for (size_t a = 0; n < 4; ) { size_t t = line.find('\t', a); f[n++] = line.substr(a, t == std::string::npos ? t : t - a); if (t == std::string::npos) break; a = t + 1; }
    Request r; currentRequest = &r;
    if (f[0] == "origin") {
      if (f[1] != "-") r.headers["Origin"].v.s = f[1];
      if (f[2] != "-") r.headers["Referer"].v.s = f[2];
      if (f[3] != "-") r.hostText.s = f[3];
      printf("%d\n", (int)isSameOriginRequest());
    } else if (f[0] == "path") { r.urlText.s = f[1]; longPath(); }
    else {   // two results side by side, a value over the old limits, POST before query, absent
      r.post["a"].v.s = f[1]; r.query["a"].v.s = "query"; r.query["b"].v.s = f[2]; r.headers["x"].v.s = f[1]; r.headers["y"].v.s = f[2];
      r.hostText.s = f[1]; r.urlText.s = f[2];
      const char *a = argCompat("a"), *b = argCompat("b"), *x = headerCompat("x"), *y = headerCompat("y"), *h = hostHeaderCompat(), *u = uriCompat();
      printf("%d %d %d %d %d %d %d\n", f[1] == a, f[2] == b, f[1] == x, f[2] == y, f[1] == h, f[2] == u, !*argCompat("none") && !*headerCompat("none"));
    }
  }
  return 0;
}
"""


class Base(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        if Base.exe is None:
            Base.dir = tempfile.TemporaryDirectory()
            unittest.addModuleCleanup(Base.dir.cleanup)
            compat, rest = text(COMPAT), text(RESTAPI)
            acc = "".join(cut(compat, "inline const char* " + n) for n in (
                "argCompat(const char* name)", "headerCompat(const char* name)", "headerCompat(const __FlashStringHelper* name)",
                "hostHeaderCompat()", "uriCompat()"))
            a = rest.index("  const size_t uriLen = strlcpy(URI, uriCompat()")
            path = rest[a:rest.index("  if (platformFreeHeap() < 4096)", a)]
            cpp = Path(Base.dir.name) / "acc.cpp"
            cpp.write_text(CPP.replace("@@ACCESSORS@@", acc).replace("@@ORIGIN@@", cut(rest, "static bool isSameOriginRequest() {"))
                           .replace("@@PATH@@", path.replace("httpMethodToStr(method), ", "")), encoding="utf-8")
            Base.exe = base.compile_cpp(cpp, Path(Base.dir.name) / "acc.exe")
            if Base.exe is None:
                raise unittest.SkipTest("no host C++ compiler, or the code does not compile")

    def ask(self, rows):
        p = subprocess.run([str(self.exe)], input="".join("\t".join(r) + "\n" for r in rows), capture_output=True, text=True, timeout=60)
        out = p.stdout.splitlines()
        self.assertEqual(len(out), len(rows), p.stdout[-300:] + p.stderr[-300:])
        return out


class Accessors(Base):
    def test_long_texts_come_whole_and_side_by_side(self):
        long_a, long_b = "a" * 300, "/" + "b" * 2000
        self.assertEqual(self.ask([("read", "one", "/two"), ("read", long_a, long_b)]), ["1 1 1 1 1 1 1"] * 2)

    def test_no_static_buffer_is_left(self):
        compat = text(COMPAT)
        for n in ("argCompat(const char* name)", "headerCompat(const char* name)", "hostHeaderCompat()", "uriCompat()"):
            self.assertNotRegex(cut(compat, "inline const char* " + n), r"static char")


class SameOrigin(Base):
    """The answers of the old code, written down. Long: Origin and Referer count to 127 characters, Host to 63."""
    H63, H64 = "h" * 63, "h" * 64
    ROWS = [   # Origin, Referer, Host, same origin
        ("http://otgw.local", "-", "otgw.local", 1),
        ("http://OTGW.local", "-", "otgw.LOCAL", 1),
        ("http://otgw.local:8080", "-", "otgw.local:8080", 1),
        ("http://otgw.local:8080", "-", "otgw.local", 0),
        ("http://evil.example", "-", "otgw.local", 0),
        ("http://evil.example", "http://otgw.local/", "otgw.local", 0),      # Origin goes before Referer
        ("http://otgw.local.evil.example", "-", "otgw.local", 0),
        ("http://otgw", "-", "otgw.local", 0),
        ("null", "-", "otgw.local", 0),
        ("http://", "-", "otgw.local", 0),
        ("-", "-", "otgw.local", 1),
        ("", "", "otgw.local", 1),
        ("-", "http://otgw.local/v2.html", "otgw.local", 1),
        ("-", "http://evil.example/otgw.local", "otgw.local", 0),
        ("http://otgw.local", "-", "-", 1),
        ("http://evil.example", "-", "", 1),
        ("-", "http://otgw.local/" + "p" * 500, "otgw.local", 1),
        ("-", "http://evil.example/" + "p" * 500, "otgw.local", 0),
        ("http://" + "e" * 500, "-", "otgw.local", 0),
        ("http://" + H63, "-", H63, 1),
        ("http://" + H64, "-", H64, 0),                                      # Host is cut to 63
        ("http://" + "h" * 200, "-", "h" * 200, 0),
        ("s" * 125 + "://otgw.local", "-", "otgw.local", 0),                 # "://" falls outside the 127
    ]

    def test_answers(self):
        got = self.ask([("origin",) + r[:3] for r in self.ROWS])
        self.assertEqual([(r[0][:40], r[1][:40], r[2][:40], int(g)) for r, g in zip(self.ROWS, got)],
                         [(r[0][:40], r[1][:40], r[2][:40], r[3]) for r in self.ROWS])


class LongPath(Base):
    def test_a_path_over_the_buffer_gives_414_and_stays_inside(self):
        rows = [("path", "/" + "p" * (n - 1)) for n in (10, 49, 50, 79, 80, 160, 2000)]
        self.assertEqual(self.ask(rows), ["0|10|1", "0|49|1"] + ["414|49|1"] * 5)


class Callers(unittest.TestCase):
    def test_every_copy_has_the_size_of_its_target(self):
        bad = []
        for f in sorted(FW.glob("*.ino")) + sorted(FW.glob("*.h")) + sorted(FW.glob("*.cpp")):
            for i, line in enumerate(re.sub(r"//[^\n]*", "", text(f)).split("\n"), 1):
                for m in re.finditer(r"(\w+)\((\w+),\s*(?:arg|header|hostHeader|uri)Compat\(", line):
                    fn, target = m.groups()
                    if re.match(r"(str|mem)", fn) and not (fn == "strlcpy" and re.search(r"sizeof\(%s\)\)" % target, line)):
                        bad.append("%s:%d %s" % (f.name, i, line.strip()))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
