#!/usr/bin/env python3
"""TASK-3444 (1.x, GH #715): a slow port-25238 client loses whole lines, never half lines.

The OTGW passthrough sends every PIC byte to the ser2net clients. SimpleTelnet::write() hands a chunk to the
TCP stack and, when the send buffer has room for only part of it, the tail is lost (txDropped). The client
then gets "MM: 0" followed directly by the next line: "MM: 0R00390000" as reported in #715.

This test compiles the real SimpleTelnet.h / SimpleTelnet_impl.tpp from src/libraries/SimpleTelnet with a
host compiler, against stub Arduino.h / ESP8266WiFi.h whose WiFiClient has a settable send-buffer size.
Scenario per line: room for the first line, then a send buffer with 3 bytes left for the second line, then
room again. Old path (write()): the second line is cut and glued onto the third. New path
(writeWholeLines()): the second line is dropped whole and every line the client sees is complete.

Fragments (v1.8.0-beta.1 gap): a serial line reaches the passthrough a few bytes at a time. The Fragments
class feeds lines in pieces of 1 to 7 bytes to a client that stops taking data, through a small send buffer
or a full lwIP segment queue (writes refused while availableForWrite() still reports room). No line may be
cut or glued, the bytes stay exact for a client that keeps up, and a hung client may not hold up the caller.
OTGW_TELNET_LIB points at another copy of the SimpleTelnet src directory (old-vs-fix).
Run: python tests/test_simpletelnet_whole_lines.py
"""
import functools
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIB = Path(os.environ.get("OTGW_TELNET_LIB", REPO / "src" / "libraries" / "SimpleTelnet" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ot_log_order import compile_cpp  # noqa: E402

ARDUINO_H = r'''
#pragma once
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <cstdlib>
#include <string>
typedef const char* PGM_P;
#define PROGMEM
#define F(s) (s)
#define PSTR(s) (s)
#define vsnprintf_P vsnprintf
static unsigned long g_ms = 0;
inline unsigned long millis() { return g_ms; }
inline void delay(unsigned long ms) { g_ms += ms; }
inline void yield() {}
class __FlashStringHelper;
class Print {
 public:
  virtual ~Print() {}
  virtual size_t write(uint8_t) = 0;
  virtual size_t write(const uint8_t* b, size_t n) { size_t k = 0; while (n--) k += write(*b++); return k; }
  size_t write(const char* s) { return write(reinterpret_cast<const uint8_t*>(s), strlen(s)); }
  size_t print(const char* s) { return write(s); }
};
class Stream : public Print {
 public:
  virtual int available() = 0; virtual int read() = 0; virtual int peek() = 0; virtual void flush() {}
};
struct IPAddress { uint8_t b[4] {0,0,0,0}; uint8_t operator[](int i) const { return b[i]; }
  bool operator==(const IPAddress& o) const { return memcmp(b, o.b, 4) == 0; }
  bool operator!=(const IPAddress& o) const { return !(*this == o); } bool isSet() const { return b[0]||b[1]||b[2]||b[3]; } };
'''

WIFI_H = r'''
#pragma once
#include <Arduino.h>
#define WL_CONNECTED 3
#define WIFI_AP 2
struct WiFiClass { int status() { return WL_CONNECTED; } IPAddress softAPIP() { return IPAddress(); }
                   int getMode() { return 1; } IPAddress localIP() { return IPAddress(); } };
static WiFiClass WiFi;
// Fake TCP client: `room` is the free TCP send buffer; write() takes what fits, as the ESP8266 core does
// once its wait for progress has timed out.
struct WiFiClient {
  std::string* out = nullptr; size_t* room = nullptr; bool alive = true;
  // segs: free places in the segment queue (-1 = unlimited). A write that does not fit waits for its timeout.
  int* segs = nullptr; unsigned long tmo = 1000; unsigned long* longest = nullptr; int* writes = nullptr;
  size_t write(const uint8_t* b, size_t n) {
    if (writes) ++*writes;
    size_t k = (*room < n) ? *room : n;
    if (segs && *segs == 0) k = 0;
    else if (segs && *segs > 0) --*segs;
    out->append((const char*)b, k); *room -= k;
    if (k < n) { g_ms += tmo; if (longest && tmo > *longest) *longest = tmo; }
    return k; }
  size_t write(uint8_t c) { return write(&c, 1); }
  size_t availableForWrite() { return *room; }
  int available() { return 0; } int read() { return -1; } int peek() { return -1; }
  // As in the ESP8266 core 2.7.4: flush and stop wait for the ACKs of a peer that takes nothing (0 = 300 ms).
  bool stuck() const { return room && (*room == 0 || (segs && *segs == 0)); }
  bool flush(unsigned w = 0) { if (stuck()) g_ms += w ? w : 300; return !stuck(); }
  bool stop(unsigned w = 0) { flush(w); alive = false; return true; } uint8_t connected() { return alive; }
  uint8_t status() { return alive ? 4 : 0; } explicit operator bool() const { return alive; }
  void setNoDelay(bool) {} void setTimeout(unsigned long t) { tmo = t; } IPAddress remoteIP() { return IPAddress(); }
};
struct WiFiServer { explicit WiFiServer(uint16_t) {} void begin() {} void stop() {} void setNoDelay(bool) {}
  bool hasClient() { return false; } WiFiClient available() { return WiFiClient(); } WiFiClient accept() { return WiFiClient(); } };
'''

MAIN = r'''
#define ARDUINO_ARCH_ESP8266 1
#define private public
#define protected public
#include "SimpleTelnet.h"
#undef private
#undef protected
#include <vector>

static std::string runScenario(bool wholeLines, uint32_t& dropped) {
  SimpleTelnet<2> t(25238);
  std::string out; size_t room = 1000;
  t._clients[0].out = &out; t._clients[0].room = &room;
  t._clientActive[0] = true; t._connectedCount = 1;
  const char* lines[] = { "CS: 10.00\r\n", "MM: 0\r\nR00390000\r\n", "CH: 1\r\n", "B40190000\r\n" };
  const size_t rooms[] = { 1000, 3, 1000, 1000 };
  for (int i = 0; i < 4; i++) {
    room = rooms[i];
    // the firmware passthrough cuts its chunks at every '\n'
    const char* p = lines[i];
    while (*p) {
      const char* nl = strchr(p, '\n'); size_t n = nl ? (size_t)(nl - p + 1) : strlen(p);
      if (wholeLines) t.writeWholeLines((const uint8_t*)p, n); else t.write((const uint8_t*)p, n);
      p += n;
    }
  }
  dropped = t.txDroppedTotal();
  return out;
}

// The PIC lines in pieces. mode 0: client keeps up. 1: send buffer nearly full in the middle. 2: segment queue
// full in the middle. 3: never takes anything again after the first lines (hung peer).
static void fragments(int step, int mode) {
  SimpleTelnet<2> t(25238);
  std::string in, out; size_t room = 1000; int segs = -1, writes = 0; unsigned long longest = 0;
  t._clients[0].out = &out; t._clients[0].room = &room; t._clients[0].segs = &segs;
  t._clients[0].longest = &longest; t._clients[0].writes = &writes;
  t._clientActive[0] = true; t._connectedCount = 1;
  const char* lines[] = { "CS: 10.00\r\n", "MM: 0\r\n", "R00390000\r\n", "CH: 1\r\n", "B40190000\r\n" };
  unsigned long blocked = 0; int pos = 0;
  for (int rep = 0; rep < 40; rep++) for (const char* l : lines) {
    for (const char* p = l; *p; ) {
      size_t n = strlen(p) < (size_t)step ? strlen(p) : step;
      const int phase = (pos / step) % 97;                      // 97 is prime: every cut position gets a turn
      const bool tight = pos > 60 && phase >= 40 && phase < 52;
      room = (mode == 1 && tight) ? (size_t)(phase % 4) : 1000;
      segs = (mode == 2 && tight) || (mode == 3 && pos > 60) ? 0 : -1;
      const unsigned long before = g_ms;
      t.writeWholeLines((const uint8_t*)p, n);
      if (g_ms - before > blocked) blocked = g_ms - before;
      in.append(p, n); p += n; pos += (int)n; g_ms += n;        // about 1 ms per byte at 9600 baud
      t.loop();
    }
    g_ms += 200;
  }
  printf("FRAG|%d|%d|%d|%lu|%d|%u|%s|", step, mode, (int)(in == out), blocked, t._clientActive[0] ? 1 : 0,
         (unsigned)t.txDroppedTotal(), out.c_str());
  printf("%d\n", writes);
}

// A PS=1 summary is longer than the collect buffer and goes out in parts. The client takes the first part and
// refuses the next one: it keeps a cut summary, but the lines after it must start on a line of their own.
static void longLine() {
  SimpleTelnet<2> t(25238); std::string out; size_t room = 1000; int segs = -1;
  t._clients[0].out = &out; t._clients[0].room = &room; t._clients[0].segs = &segs;
  t._clientActive[0] = true; t._connectedCount = 1;
  auto feed = [&](const std::string& s) {
    for (size_t p = 0; p < s.size(); p += 7) { t.writeWholeLines((const uint8_t*)s.data() + p, s.size() - p < 7 ? s.size() - p : 7); g_ms += 7; t.loop(); }
  };
  feed(std::string(140, 'x')); segs = 0; feed(std::string(160, 'y') + "\r\n");
  room = 1000; segs = -1;
  feed("CS: 10.00\r\n"); feed("B40190000\r\n");
  printf("LONG|%s|\n", out.c_str());
}

// OTmonitor upgrades the PIC over this port: binary replies that end in 0x04 and need not contain a '\n'.
// One reply is refused. The next ones must arrive byte for byte, nothing swallowed and nothing inserted.
static void binary() {
  SimpleTelnet<2> t(25238); std::string out; size_t room = 1000; int segs = -1;
  t._clients[0].out = &out; t._clients[0].room = &room; t._clients[0].segs = &segs;
  t._clientActive[0] = true; t._connectedCount = 1;
  const std::string a("\x0f\x01\x02\x04", 4), b("\x0f\x05\x0a\x06\x04", 5);
  const std::string replies[] = {a, a, a, b};
  for (int k = 0; k < 4; k++) {
    const std::string& s = replies[k];
    segs = (k == 1) ? 0 : -1;                                 // the second reply is refused
    t.writeWholeLines((const uint8_t*)s.data(), s.size()); t.loop(); g_ms += 25; t.loop();
  }
  printf("BIN|"); for (unsigned char c : out) printf("%02x", c); printf("|\n");
}

// A prompt without a line end must not wait for the next line.
static void prompt() {
  SimpleTelnet<2> t(25238); std::string out; size_t room = 1000;
  t._clients[0].out = &out; t._clients[0].room = &room; t._clientActive[0] = true; t._connectedCount = 1;
  t.writeWholeLines((const uint8_t*)"Enter: ", 7); g_ms += 25; t.loop();
  printf("PROMPT|%s|\n", out.c_str());
}

int main() {
  uint32_t dOld = 0, dNew = 0;
  std::string a = runScenario(false, dOld), b = runScenario(true, dNew);
  printf("OLD|%s|%u\n", a.c_str(), (unsigned)dOld);
  printf("NEW|%s|%u\n", b.c_str(), (unsigned)dNew);
  for (int mode = 0; mode < 4; mode++) for (int step : {1, 2, 3, 5, 7}) fragments(step, mode);
  prompt(); longLine(); binary();
  return 0;
}
'''


@functools.lru_cache(maxsize=None)   # two classes use the same compiled run
def run():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "Arduino.h").write_text(ARDUINO_H)
        (d / "ESP8266WiFi.h").write_text(WIFI_H)
        cpp = d / "t.cpp"
        cpp.write_text(MAIN)
        import shutil
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            raise unittest.SkipTest("no host C++ compiler")
        exe = d / "t.out"
        r = subprocess.run([cc, "-std=c++17", "-w", f"-I{d}", f"-I{LIB}", "-o", str(exe), str(cpp)],
                           capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("host compile failed:\n" + r.stderr[-4000:])
        # Bytes, not text=True: that would turn every CR LF into LF and hide a missing CR.
        out = subprocess.run([str(exe)], capture_output=True, check=True).stdout.decode("latin-1")
    res = {}
    for tag in ("OLD", "NEW"):
        start = out.index(tag + "|") + 4
        end = out.index("|", start)
        res[tag] = (out[start:end], int(out[end + 1:out.index("\n", end)]))
    res["PROMPT"] = out[out.index("PROMPT|") + 7:].split("|")[0]
    for tag in ("LONG", "BIN"):
        start = out.index(tag + "|") + len(tag) + 1
        res[tag] = out[start:out.index("|", start)]
    res["FRAG"] = {}
    for rec in out.split("FRAG|")[1:]:
        f = rec.split("|")
        res["FRAG"][(int(f[0]), int(f[1]))] = dict(exact=f[2] == "1", blocked=int(f[3]), active=f[4] == "1",
                                                   dropped=int(f[5]), out=f[6], writes=int(f[7].split("\n")[0]))
    return res


def lines_of(stream):
    return [l for l in stream.replace("\r", "").split("\n") if l]


CORE = REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino"
VALID = {"CS: 10.00", "MM: 0", "R00390000", "CH: 1", "B40190000"}


class WholeLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = run()

    def test_old_write_glues_lines(self):
        # documents the #715 failure on the plain write() path
        old, dropped = self.res["OLD"]
        self.assertGreater(dropped, 0)
        self.assertTrue(any(l not in VALID for l in lines_of(old)), old)

    def test_whole_lines_only(self):
        new, dropped = self.res["NEW"]
        got = lines_of(new)
        self.assertGreater(dropped, 0, "the scenario must force a drop")
        self.assertEqual([l for l in got if l not in VALID], [], "a client saw a cut or glued line:\n" + new)
        self.assertIn("CS: 10.00", got)
        self.assertIn("CH: 1", got)
        self.assertIn("B40190000", got)


class Fragments(unittest.TestCase):
    """Lines that arrive in pieces, as they do behind the 9600 baud PIC serial port."""

    @classmethod
    def setUpClass(cls):
        cls.res = run()

    def cases(self, mode):
        return {k: v for k, v in self.res["FRAG"].items() if k[1] == mode}

    def check_whole(self, mode):
        for key, c in self.cases(mode).items():
            with self.subTest(step=key[0]):
                self.assertGreater(c["dropped"], 0, "the scenario must force a drop")
                bad = [l for l in lines_of(c["out"]) if l not in VALID]
                self.assertEqual(bad, [], "a client saw a cut or glued line")
                self.assertTrue(c["active"], "a client that recovers must stay connected")

    def test_send_buffer_full(self):
        self.check_whole(1)

    def test_segment_queue_full(self):
        self.check_whole(2)

    def test_fast_client_gets_exact_bytes(self):
        for key, c in self.cases(0).items():
            with self.subTest(step=key[0]):
                self.assertTrue(c["exact"])
                self.assertEqual(c["writes"], 200, "one write per line")

    def test_hung_client_does_not_hold_up_the_loop(self):
        for key, c in self.cases(3).items():
            with self.subTest(step=key[0]):
                self.assertLessEqual(c["blocked"], 50, "ms spent in one call")
                self.assertFalse(c["active"], "a hung client must be dropped in the end")

    def test_cut_long_line_is_closed(self):
        lines = self.res["LONG"].split("\r\n")
        self.assertRegex(lines[0], "^x+$", "the part that was taken")
        self.assertEqual(lines[1:], ["CS: 10.00", "B40190000", ""])

    def test_lost_binary_reply_does_not_touch_the_next(self):
        self.assertEqual(self.res["BIN"], "0f010204" + "0f010204" + "0f050a0604")

    def test_prompt_without_line_end_is_sent(self):
        self.assertEqual(self.res["PROMPT"], "Enter: ")


class PassthroughUsesWholeLines(unittest.TestCase):
    """The OTGW passthrough (OTGW-Core.ino handleOTGW) cuts its chunks at '\\n' and sends them line-atomic."""

    def test_passthrough_is_line_atomic(self):
        import re
        src = CORE.read_text(encoding="utf-8")
        self.assertNotRegex(src, r"OTGWstream\.write\(passthru")
        self.assertEqual(len(re.findall(r"OTGWstream\.writeWholeLines\(passthru, passthruLen\)", src)), 2)
        self.assertIn("passthruLen == sizeof(passthru) || outByte == '\\n'", src)

    def test_serial_drain_runs_before_the_idle_flush(self):
        # A slow pass leaves the rest of a line in the UART buffer. loop() must see it added first,
        # or it sends the first half as if it were a prompt.
        ino = (CORE.parent / "OTGW-firmware.ino").read_text(encoding="utf-8")
        steady = ino[ino.index("//while connected handle everything that uses network stuff"):]
        self.assertLess(steady.index("handleOTGW();"), steady.index("OTGWstream.loop();"))


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(run())
    else:
        unittest.main()
