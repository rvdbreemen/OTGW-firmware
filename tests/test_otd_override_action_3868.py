#!/usr/bin/env python3
"""TASK-3868: POST /api/v2/otdirect/overrides?action=sr queued RM= (a response modifier) instead of SR= (a stored response).

argCompat() can give the same buffer for every call. The handler kept the pointer of "action", read "value" and compared the
action again after that: by then the text was the value.

HOST evidence, on the REAL code cut out of the sources and compiled: argCompat() and hasArgCompat() from webServerCompat.h and
the POST part of the overrides route from restAPI.ino. The request, the queue and the answers are stubs.
NOT run here: the web server and what OT-Direct does with the queued command.

Red on the old code: OTGW_RESTAPI_INO points at an older copy.
Run: python tests/test_otd_override_action_3868.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import otd_pic_decimal_block as opd  # TASK-3876: the route checks msgid with otdPicDataIdArg()
from test_settings_decimal_comma_3733 import base, cut, text

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))
COMPAT = Path(os.environ.get("OTGW_WEBCOMPAT_H", FW / "webServerCompat.h"))

CPP = r"""
#include <cctype>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#define PSTR(s) (s)
#define F(s) (s)
#define strcmp_P strcmp
#define snprintf_P snprintf
static size_t testStrlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy testStrlcpy
struct Str { std::string s; const char* c_str() const { return s.c_str(); } };
struct AsyncWebParameter { Str v; const Str& value() const { return v; } };
struct Request {
  std::map<std::string, AsyncWebParameter> post, query;
  const AsyncWebParameter* getParam(const char* n, bool isPost) const { const auto& m = isPost ? post : query; auto i = m.find(n); return i == m.end() ? nullptr : &i->second; }
  bool hasParam(const char* n, bool isPost) const { return getParam(n, isPost) != nullptr; }
};
static Request* currentRequest = nullptr;
@@ACCESSORS@@
enum class CmdQueueResult { Queued, Dropped };
static std::string g_queued; static int g_status = 0;
static CmdQueueResult addCommandToQueue(const char* c, size_t n, bool) { g_queued.assign(c, n); return CmdQueueResult::Queued; }
static void sendApiError(int s, const char*) { g_status = s; }
static void sendCorsOriginHeader() {}
static void sendOTDirectOverridesJSON() { g_status = 200; }
static void post() {
@@ROUTE@@
}
// stdin: <q|p> name=value&name=value   (q: query string, p: POST body)
int main() {
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    std::string rest(line + 2); while (!rest.empty() && (rest.back() == '\n' || rest.back() == '\r')) rest.pop_back();
    Request r; currentRequest = &r; g_queued.clear(); g_status = 0;
    while (!rest.empty()) {
      size_t a = rest.find('&'); std::string one = rest.substr(0, a); rest = a == std::string::npos ? "" : rest.substr(a + 1);
      size_t e = one.find('='); (line[0] == 'p' ? r.post : r.query)[one.substr(0, e)].v.s = one.substr(e + 1);
    }
    post();
    printf("%d|%s\n", g_status, g_queued.c_str());
  }
  return 0;
}
"""


def route(rest):
    a = rest.index('if (!hasArgCompat("action") || !hasArgCompat("msgid"))')
    return rest[a:rest.index("    } else {\n      sendApiMethodNotAllowed(", a)]


class OverrideAction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        compat = text(COMPAT)
        acc = cut(compat, "inline const char* argCompat(const char* name)") + cut(compat, "inline bool hasArgCompat(const char* name)")
        cpp = Path(cls.dir.name) / "override.cpp"
        cpp.write_text(opd.with_block(CPP.replace("@@ACCESSORS@@", acc).replace("@@ROUTE@@", route(text(RESTAPI)))), encoding="utf-8")
        cls.exe = base.compile_cpp(cpp, Path(cls.dir.name) / "override.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")

    def ask(self, *rows):
        p = subprocess.run([str(self.exe)], input="".join(r + "\n" for r in rows), capture_output=True, text=True, timeout=60)
        out = [tuple(l.split("|", 1)) for l in p.stdout.splitlines()]
        self.assertEqual(len(out), len(rows), p.stderr)
        return out

    def test_stored_response_is_queued_as_sr(self):
        # as two decimal bytes since TASK-3876: 1A00 is 26 and 0
        self.assertEqual(self.ask("q action=sr&msgid=25&value=1A00", "p action=sr&msgid=25&value=1A00"), [("200", "SR=25:26,0")] * 2)

    def test_response_modifier_is_queued_as_rm(self):
        self.assertEqual(self.ask("q action=rm&msgid=127&value=F"), [("200", "RM=127:F")])

    def test_actions_without_a_value(self):
        self.assertEqual(self.ask(*("q action=%s&msgid=5" % a for a in ("cr", "cm", "ui", "ki"))),
                         [("200", "%s=5" % a) for a in ("CR", "CM", "UI", "KI")])

    def test_other_actions_are_refused(self):
        # "srx" and "srrrr": a short copy of the action must not turn them into sr
        self.assertEqual(self.ask(*("q action=%s&msgid=5&value=1" % a for a in ("", "s", "srx", "srrrr", "SR", "1"))), [("400", "")] * 6)

    def test_wrong_values_are_refused(self):
        self.assertEqual(self.ask("q action=sr&msgid=5", "q action=sr&msgid=5&value=", "q action=sr&msgid=5&value=12345",
                                  "q action=sr&msgid=5&value=xy", "q action=sr&msgid=128&value=1"), [("400", "")] * 5)


if __name__ == "__main__":
    unittest.main()
