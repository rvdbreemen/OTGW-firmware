#!/usr/bin/env python3
"""TASK-4054: an answer of the web server without content leaves at once.

AsyncBasicResponse of ESPAsyncWebServer 3.11.2 puts the header in the send buffer with add() and then calls write() for the content. With a
length of 0, AsyncClient::write() returns before it sends, so the header of a 204, 303, 304 or 507 waited for a timer of lwIP. Seen on
unit 2 on 2027-01-01: 67 of 172 uploads got their 303 more than 250 ms late, on a period of 512 ms.

Answers   compiles the real write_send_buffs(), _respond() and constructor of AsyncBasicResponse (WebResponses.cpp) with the real add(),
          send() and write() of AsyncClient (AsyncTCP.cpp) against a stand-in for lwIP that counts what is queued and what has left.
          Two versions run on every test run: 3.11.2 as it is (RED: the header stays behind) and with the patch.
          The repair must send once. Upstream commit 4f8f09ec7 sends at every poll; each send() also sets the time of the last send, and
          then the limit of 5 s for an answer that nobody acknowledges (ADR-189) is never reached. That version runs here too and must fail.
          Upstream replaced it the same day by 142b4e442, which sends only after it has queued something.
HashGate  scripts/espasyncws_empty_body_patch.py: known file, patched file, other file, line endings.

What this does not prove: the time on a unit, and the real lwIP. That is for the bench.

The library files come from OTGW_LIBDEPS (a .pio/libdeps/esp32-combo folder), else from this worktree, else from ../OTGW-firmware.
Without them or without a host compiler the compile cases are skipped, they do not pass silently.

Run: python tests/test_espasyncws_empty_body_patch.py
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
sys.path.insert(0, str(REPO / "scripts"))
import asynctcp_patch as tcp  # noqa: E402
import espasyncws_empty_body_patch as emp  # noqa: E402
from hostcc import compile_cpp  # noqa: E402


def read(path):
    return Path(path).read_bytes().decode("utf-8").replace("\r\n", "\n")


def libdeps():
    places = [Path(os.environ["OTGW_LIBDEPS"])] if os.environ.get("OTGW_LIBDEPS") else [
        base / ".pio" / "libdeps" / "esp32-combo" for base in (REPO, REPO.parent / "OTGW-firmware")]
    for p in places:
        if (p / "AsyncTCP" / "src" / "AsyncTCP.cpp").is_file() and (p / "ESPAsyncWebServer" / "src" / "WebResponses.cpp").is_file():
            return p
    return None


def web_texts(text):
    """(WebResponses.cpp 3.11.2, with the patch) from either state of the file."""
    if tcp._sha(text) != emp.BASE_SHA256:
        for old, new in tcp._hunks(read(emp.PATCH_FILE)):
            assert text.count(new) == 1, "the patched block is not found once"
            text = text.replace(new, old)
    assert tcp._sha(text) == emp.BASE_SHA256, "WebResponses.cpp is not the pinned 3.11.2"
    return text, emp.apply_patch(text, read(emp.PATCH_FILE))


def function(text, start):
    """The function that starts with this line, up to the first } in column 0."""
    m = re.search("^" + re.escape(start) + r".*?^\}\n", text, re.S | re.M)
    assert m, start
    return m.group(0)


HARNESS = r"""
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <string>
struct String {
  std::string s;
  String(const char *c = "") : s(c ? c : "") {}
  const char *c_str() const { return s.c_str(); }
  size_t length() const { return s.size(); }
};
static uint32_t g_now = 1000;
static uint32_t millis() { return g_now; }

// The stand-in for lwIP: written bytes are queued, and only tcp_output() lets them leave.
enum { ERR_OK = 0, ERR_MEM = -1 };
struct tcp_pcb { size_t queued = 0, left = 0, room = 5760; int outputs = 0; bool refuse = false; };
static int8_t _tcp_write(tcp_pcb **pcb, const char *, size_t n, uint8_t) { (*pcb)->queued += n; (*pcb)->room -= n; return ERR_OK; }
static int8_t _tcp_output(tcp_pcb **pcb) {
  if ((*pcb)->refuse) return ERR_MEM;
  (*pcb)->outputs++; (*pcb)->left += (*pcb)->queued; (*pcb)->queued = 0;
  return ERR_OK;
}
struct AsyncClient {
  tcp_pcb *_pcb;
  uint32_t _tx_last_packet = 0;
  bool closed = false;
  size_t space() { return _pcb->room; }
  void close() { closed = true; }
  size_t add(const char *data, size_t size, uint8_t apiflags = 1);
  bool send();
  size_t write(const char *data, size_t size, uint8_t apiflags = 1);
};
@@CLIENT@@

enum WebResponseState { RESPONSE_SETUP, RESPONSE_HEADERS, RESPONSE_CONTENT, RESPONSE_WAIT_ACK, RESPONSE_END, RESPONSE_FAILED };
struct AsyncWebServerRequest { AsyncClient *c; AsyncClient *client() { return c; } uint8_t version() { return 1; } };
static const char *T_Connection = "Connection", *T_close = "close", *T_text_plain = "text/plain";
struct AsyncBasicResponse {
  int _code = 0;
  String _content, _contentType, _assembled_headers;
  size_t _contentLength = 0, _writtenHeadersLength = 0, _writtenLength = 0, _sentLength = 0, _ackedLength = 0;
  WebResponseState _state = RESPONSE_SETUP;
  AsyncBasicResponse(int code, const char *contentType, const char *content);
  void addHeader(const char *, const char *, bool) {}
  void _assembleHead(String &h, uint8_t) { h.s.assign(137, 'h'); }   // the header of our 303 is 137 bytes
  void _respond(AsyncWebServerRequest *request);
  size_t write_send_buffs(AsyncWebServerRequest *request, size_t len, uint32_t time);
};
@@RESPONSE@@

static void show(const char *name, const tcp_pcb &p, const AsyncClient &c, const AsyncBasicResponse &r) {
  std::printf("%s queued=%d left=%d outputs=%d end=%d closed=%d sent_at=%d\n", name, (int)p.queued, (int)p.left, p.outputs, r._state == RESPONSE_END, c.closed, (int)c._tx_last_packet);
}
int main() {
  { tcp_pcb p; AsyncClient c{&p}; AsyncWebServerRequest q{&c}; AsyncBasicResponse r(303, "", "");
    r._respond(&q); show("empty", p, c, r);
    g_now += 500; r.write_send_buffs(&q, 0, 0); g_now += 500; r.write_send_buffs(&q, 0, 0); show("empty_two_polls_later", p, c, r); }
  g_now = 1000;
  { tcp_pcb p; AsyncClient c{&p}; AsyncWebServerRequest q{&c}; AsyncBasicResponse r(200, "text/plain", "hello");
    r._respond(&q); show("content", p, c, r);
    g_now += 500; r.write_send_buffs(&q, 0, 0); show("content_a_poll_later", p, c, r); }
  g_now = 1000;
  { tcp_pcb p; p.room = 100; AsyncClient c{&p}; AsyncWebServerRequest q{&c}; AsyncBasicResponse r(304, "", "");
    r._respond(&q); show("empty_header_in_two_parts_1", p, c, r);
    p.room = 5760; g_now += 20; r.write_send_buffs(&q, 100, 0); show("empty_header_in_two_parts_2", p, c, r); }
  g_now = 1000;
  { tcp_pcb p; p.refuse = true; AsyncClient c{&p}; AsyncWebServerRequest q{&c}; AsyncBasicResponse r(304, "", "");
    r._respond(&q); show("empty_send_refused", p, c, r); }
  return 0;
}
"""


def run_answers(web_cpp, tcp_cpp):
    """{case: {counter: value}}, or None without a compiler."""
    client = "".join(function(tcp_cpp, s) for s in ("size_t AsyncClient::add(", "bool AsyncClient::send(", "size_t AsyncClient::write(const char *data, size_t size"))
    response = "".join(function(web_cpp, s) for s in ("AsyncBasicResponse::AsyncBasicResponse(int code, const char *contentType", "void AsyncBasicResponse::_respond(",
                                                      "size_t AsyncBasicResponse::write_send_buffs("))
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "t.cpp").write_text(HARNESS.replace("@@CLIENT@@", client).replace("@@RESPONSE@@", response), encoding="utf-8")
        exe = compile_cpp(d / "t.cpp", d / "t.exe", gcc_flags=("-w",))
        if exe is None:
            return None
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"exit {r.returncode}\n{r.stdout}{r.stderr}"
    return {n: {k: int(v) for k, v in (f.split("=") for f in rest)} for n, *rest in (line.split() for line in r.stdout.splitlines())}


class Answers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lib = libdeps()
        if lib is None:
            raise unittest.SkipTest("no AsyncTCP and ESPAsyncWebServer sources (needs one esp32-combo build, or set OTGW_LIBDEPS)")
        old, new = web_texts(read(lib / "ESPAsyncWebServer" / "src" / "WebResponses.cpp"))
        tcp_cpp = read(lib / "AsyncTCP" / "src" / "AsyncTCP.cpp")
        cls.old = run_answers(old, tcp_cpp)
        if cls.old is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.new = run_answers(new, tcp_cpp)
        # Upstream 4f8f09ec7: the same send, but just before the return, so also at every later call.
        body = function(old, "size_t AsyncBasicResponse::write_send_buffs(")
        every = body.replace("  return payloadlen;\n}\n", "  if (_state == RESPONSE_END && _content.length() == 0) {\n    request->client()->send();\n  }\n  return payloadlen;\n}\n")
        assert every != body
        cls.every_poll = run_answers(old.replace(body, every), tcp_cpp)

    def test_an_answer_without_content_leaves_at_once(self):
        self.assertEqual((self.old["empty"]["queued"], self.old["empty"]["left"]), (137, 0), "3.11.2 must leave the header behind here")
        self.assertEqual((self.new["empty"]["queued"], self.new["empty"]["left"], self.new["empty"]["end"]), (0, 137, 1))

    def test_it_is_sent_once_so_the_limit_of_five_seconds_still_counts_from_there(self):
        at, later = self.new["empty"], self.new["empty_two_polls_later"]
        self.assertEqual((at["outputs"], later["outputs"], at["sent_at"], later["sent_at"]), (1, 1, 1000, 1000))
        self.assertEqual(self.every_poll["empty_two_polls_later"]["sent_at"], 2000, "the version of upstream must move the time here")

    def test_an_answer_with_content_does_not_change(self):
        for case in ("content", "content_a_poll_later"):
            with self.subTest(case):
                self.assertEqual(self.new[case], self.old[case])
        self.assertEqual((self.new["content"]["left"], self.new["content"]["outputs"]), (142, 1))

    def test_a_header_that_fits_in_two_parts_leaves_completely(self):
        self.assertEqual(self.new["empty_header_in_two_parts_1"], self.old["empty_header_in_two_parts_1"])
        self.assertEqual(self.old["empty_header_in_two_parts_2"]["queued"], 37, "3.11.2 must leave the second part behind here")
        got = self.new["empty_header_in_two_parts_2"]
        self.assertEqual((got["queued"], got["left"], got["end"]), (0, 137, 1))

    def test_a_refused_send_keeps_the_header_queued_and_the_connection_open(self):
        self.assertEqual(self.new["empty_send_refused"], self.old["empty_send_refused"])
        self.assertEqual((self.new["empty_send_refused"]["queued"], self.new["empty_send_refused"]["closed"]), (137, 0))


class HashGate(unittest.TestCase):
    def setUp(self):
        lib = libdeps()
        if lib is None:
            self.skipTest("no ESPAsyncWebServer sources")
        self.base, self.patched = web_texts(read(lib / "ESPAsyncWebServer" / "src" / "WebResponses.cpp"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = Path(tmp.name) / "WebResponses.cpp"

    def test_the_known_file_is_patched_once(self):
        self.f.write_bytes(self.base.encode("utf-8"))
        self.assertEqual(emp.ensure_patched(self.f), "applied")
        self.assertEqual(read(self.f), self.patched)
        self.assertEqual(emp.ensure_patched(self.f), "already")

    def test_line_endings_stay(self):
        self.f.write_bytes(self.base.replace("\n", "\r\n").encode("utf-8"))
        emp.ensure_patched(self.f)
        raw = self.f.read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))

    def test_another_file_stops_the_build_and_is_left_alone(self):
        other = self.base.replace("T_Connection", "T_Connections").encode("utf-8")
        self.f.write_bytes(other)
        with self.assertRaises(emp.PatchError):
            emp.ensure_patched(self.f)
        self.assertEqual(self.f.read_bytes(), other)
        self.f.unlink()
        with self.assertRaises(emp.PatchError):
            emp.ensure_patched(self.f)


class Wired(unittest.TestCase):
    def test_every_esp32_build_applies_it_and_stops_when_it_cannot(self):
        text = read(REPO / "scripts" / "patch_pio_libs.py")
        part = text[text.index("import espasyncws_empty_body_patch"):]
        self.assertIn('if env.get("PIOENV", "").startswith("esp32"):\n    import espasyncws_empty_body_patch', text)
        self.assertIn("espasyncws_empty_body_patch.ensure_patched(", part)
        self.assertIn("env.Exit(1)", part[:part.index("FAILED") + 200])

    def test_the_build_ledger_knows_the_script(self):
        self.assertIn('"scripts/espasyncws_empty_body_patch.py"', read(REPO / "scripts" / "buildledger.py"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
