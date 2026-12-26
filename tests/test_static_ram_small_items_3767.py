#!/usr/bin/env python3
"""TASK-3767: small RAM savings that change no result.

Each part cuts the real code out of the sources and compiles it on the host, or checks the one line it depends on:
  LogLine    the UTF-8 repair in the caller's buffer gives the same text as the repair into a second buffer
  Dallas     the record of a wired sensor is 16 bytes on a 64-bit time_t too
  Replay     the line buffer exists while a replay runs, is freed after it, and a failed allocation turns the replay off
  Telnet     the short line buffer is never reached: no line mode, one character per callback
Run: python tests/test_static_ram_small_items_3767.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
LIB = HERE.parent / "src" / "libraries" / "SimpleTelnet" / "src"


def text(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?^\}", src, re.S | re.M)
    assert m, head
    return m.group(0) + "\n"


def run(code, *args):
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        cpp.write_text(code, encoding="utf-8")
        exe = hostcc.compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        r = subprocess.run([str(exe), *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout.split()


class LogLine(unittest.TestCase):
    def test_repair_in_place_equals_repair_into_a_copy(self):
        out = run('#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n#include "%s"\n' % (FW / "WsUtf8.h").as_posix() + r"""
int main() { srand(3767); unsigned bad = 0, changed = 0;
  static const unsigned char pick[] = {'a', '9', 0xC2, 0xB0, 0xE2, 0x82, 0xAC, 0xF0, 0x9F, 0x98, 0x80, 0xFF, 0xC0, 0xED, 0xF4, 0xE0};
  for (int r = 0; r < 200000; r++) { char in[64], copy[64]; int n = rand() % 60;
    for (int i = 0; i < n; i++) in[i] = (char)(rand() % 4 ? pick[rand() % sizeof(pick)] : 1 + rand() % 255);
    in[n] = 0; char orig[64]; strcpy(orig, in);
    size_t a = wsUtf8Sanitize(in, copy, sizeof(copy)); size_t b = wsUtf8Sanitize(in, in, strlen(in) + 1);
    if (a != b || strcmp(in, copy) || !wsUtf8Valid(in)) bad++; if (strcmp(orig, in)) changed++; }
  printf("%u %d\n", bad, changed > 100000); }""")
        self.assertEqual(out, ["0", "1"])

    def test_every_caller_is_done_with_the_text(self):
        """After the send the caller clears or leaves its buffer; nothing prints the text again."""
        for name, calls in (("OTGW-Core.ino", 5), ("OTDirect.ino", 1)):
            src = text(FW / name)
            tails = [src[m.end():].split("\n}\n", 1)[0] for m in re.finditer(r"^  sendLogToWebSocket\((ot_log_buffer|frame)\);", src, re.M)]
            self.assertEqual(len(tails), calls, name)
            for tail in tails:
                self.assertNotRegex(tail.split("ClrLog();")[0], r"ot_log_buffer|\bframe\b")


class Dallas(unittest.TestCase):
    def test_record_is_16_bytes(self):
        m = re.search(r"struct\n\{([^}]*)\} DallasrealDevice\[MAXDALLASDEVICES\];", text(FW / "OTGW-firmware.h"))
        out = run("#include <cstdint>\n#include <cstdio>\ntypedef uint8_t DeviceAddress[8];\nstruct R {" + m.group(1) + "};\n"
                  'int main() { printf("%u\\n", (unsigned)sizeof(R)); }\n')
        self.assertEqual(out, ["16"])


REPLAY = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define PSTR(s) s
#define HAS_PIC 1
#define DebugTf(...) (g_log++)
struct File {}; enum class OTGWReplaySource { None, Builtin, File };
static OTGWReplaySource otgwReplaySource = OTGWReplaySource::None;
struct { struct { bool bOTGWSimulation = false; uint32_t iOTGWSimulationNextDueMs = 7; } debug; } state;
struct { unsigned getFreeHeap() { return 1; } } ESP;
static bool g_otgwReplayReselect = false, g_fail = false;
static int g_log = 0, g_live = 0, g_park = 0, g_lines = 0, g_off = 0, g_null = 0;
static void* tMalloc(size_t n) { if (g_fail) return nullptr; g_live++; return malloc(n); }
static void tFree(void* p) { if (p) g_live--; free(p); }
static void closeOTGWSimulationSource(File&) { otgwReplaySource = OTGWReplaySource::None; }
static void reopenOTGWSimulationFile(File&) { otgwReplaySource = OTGWReplaySource::Builtin; }
static void otgwFixtureFree() {}
static void resetOTGWLineBuffers(size_t&, size_t&, bool&) {}
static void requestOTGWSimulationEvent(bool on) { if (!on) g_off++; }
static void waitForPICTaskParked() { g_park++; }
static void picSerialFlushRx() {}
static bool otgwReplayDue() { return true; }
static bool replayNextOTGWSimulationLine(File&, char* b, size_t n) { if (!b) g_null++; else { b[0] = 'x'; b[n - 1] = 0; } g_lines++; return true; }
#define malloc tMalloc
#define free tFree
"""


class Replay(unittest.TestCase):
    def test_line_buffer_lives_only_while_a_replay_runs(self):
        src = text(FW / "OTGW-Core.ino")
        self.assertIn("static char*  sReplay = nullptr;", src)
        out = run(REPLAY + cut(src, "static bool handlePICSerialSimulation(File& otgwSimulationFile,") + r"""
int main() { File f; bool was = false, dis = false; size_t r = 0, w = 0; char* b = nullptr;
  auto pump = [&]() { handlePICSerialSimulation(f, was, r, w, dis, b, 512); };
  auto show = [&]() { printf("%d%d%d%d%d%d ", g_live, g_lines, g_park, g_off, g_log, (int)state.debug.bOTGWSimulation); };
  pump(); show();                                              // no replay: nothing allocated
  state.debug.bOTGWSimulation = true; pump(); pump(); show();  // one buffer, two lines
  state.debug.bOTGWSimulation = false; pump(); show();         // freed
  g_fail = true; state.debug.bOTGWSimulation = true; pump(); pump(); show();   // refused: off again, the PIC task is not parked
  g_fail = false; state.debug.bOTGWSimulation = true; pump(); show();
  state.debug.bOTGWSimulation = false; pump(); show(); printf("%d\n", g_null); }""")
        #                live lines parked off log flag
        self.assertEqual(out, ["000000", "122001", "022000", "022110", "133111", "033110", "0"])


    def test_the_buffer_is_freed_only_when_the_replay_ended(self):
        """ADR-421: an uploaded recording that ends is opened again inside the function that then reads into the buffer."""
        src = text(FW / "OTGW-Core.ino")
        self.assertEqual(len(re.findall(r"free\(\s*sReplay\s*\)", src)), 1)
        ended = re.search(r"if \(!state\.debug\.bOTGWSimulation && otgwSimulationWasEnabled\) \{(.*?)^  \}", src, re.S | re.M).group(1)
        self.assertIn("free(sReplay);", ended)


class Telnet(unittest.TestCase):
    def test_line_buffer_is_out_of_reach(self):
        ini = text(HERE.parent / "platformio.ini")
        self.assertEqual(ini.count("-DSIMPLETELNET_LINE_BUF_LEN=4"), 1)
        calls = [m for p in FW.glob("*.*") if p.suffix in (".ino", ".h", ".cpp") for m in re.findall(r"\.setLineMode\((\w+)\)", text(p))]
        self.assertEqual(calls, ["false"])
        core = text(LIB / "SimpleTelnetCore.h")
        self.assertIn(", _lineMode(false)", core)
        self.assertNotIn("_inputBuf", cut(core, "void SimpleTelnetCore<MAX_CLIENTS>::_handleCharInput(char c) {"))
        outside = re.sub(r"^void SimpleTelnetCore<MAX_CLIENTS>::_handleLineInput\(.*?^\}", "", core, flags=re.S | re.M)
        self.assertEqual(re.findall(r".*_inputBuf.*", outside), ["  char        _inputBuf[SIMPLETELNET_LINE_BUF_LEN];", "  memset(_inputBuf, 0, sizeof(_inputBuf));"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
