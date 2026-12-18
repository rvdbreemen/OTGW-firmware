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
Run: python tests/test_simpletelnet_whole_lines.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIB = REPO / "src" / "libraries" / "SimpleTelnet" / "src"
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
  size_t write(const uint8_t* b, size_t n) { size_t k = (*room < n) ? *room : n; out->append((const char*)b, k); *room -= k; return k; }
  size_t write(uint8_t c) { return write(&c, 1); }
  size_t availableForWrite() { return *room; }
  int available() { return 0; } int read() { return -1; } int peek() { return -1; }
  void flush(unsigned = 0) {} bool flush(int) { return true; } void stop() { alive = false; } uint8_t connected() { return alive; }
  uint8_t status() { return alive ? 4 : 0; } explicit operator bool() const { return alive; }
  void setNoDelay(bool) {} void setTimeout(unsigned long) {} IPAddress remoteIP() { return IPAddress(); }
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

int main() {
  uint32_t dOld = 0, dNew = 0;
  std::string a = runScenario(false, dOld), b = runScenario(true, dNew);
  printf("OLD|%s|%u\n", a.c_str(), (unsigned)dOld);
  printf("NEW|%s|%u\n", b.c_str(), (unsigned)dNew);
  return 0;
}
'''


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
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    res = {}
    for tag in ("OLD", "NEW"):
        start = out.index(tag + "|") + 4
        end = out.index("|", start)
        res[tag] = (out[start:end], int(out[end + 1:out.index("\n", end)]))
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


class PassthroughUsesWholeLines(unittest.TestCase):
    """The OTGW passthrough (OTGW-Core.ino handleOTGW) cuts its chunks at '\\n' and sends them line-atomic."""

    def test_passthrough_is_line_atomic(self):
        import re
        src = CORE.read_text(encoding="utf-8")
        self.assertNotRegex(src, r"OTGWstream\.write\(passthru")
        self.assertEqual(len(re.findall(r"OTGWstream\.writeWholeLines\(passthru, passthruLen\)", src)), 2)
        self.assertIn("passthruLen == sizeof(passthru) || outByte == '\\n'", src)


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(run())
    else:
        unittest.main()
