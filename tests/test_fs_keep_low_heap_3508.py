#!/usr/bin/env python3
"""TASK-3508: a filesystem update keeps the files of KEEP_LIST when the internal heap is fragmented but PSRAM is there.

_keepFiles() took every copy from the internal heap and only while the largest free block stayed 8192 B above it. With a
largest block of 7668 B that refuses even the reboot counter, so all twelve files are gone after the update.
The test cuts the REAL KEEP_LIST, _keepFiles(), _restoreKeptFiles() and _dropKeptFiles() out of the update server and runs
them on a file system in memory. It models the heap by one number (the largest block) and by a PSRAM that works, is full
or is absent. Not proven here: the write of a PSRAM buffer to LittleFS on a unit.
Run: python tests/test_fs_keep_low_heap_3508.py   (OTGW_UPD_H points at another copy of the header)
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

UPD = Path(os.environ.get("OTGW_UPD_H", REPO / "src" / "OTGW-firmware" / "OTGW-ModUpdateServer-esp32.h"))

PROG = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <set>
#include <string>
#define PSTR(s) (s)
#define F(s) (s)
static int lowHeap = 0;
template <class... A> static void DebugTf(const char* f, A...) { if (strstr(f, "low heap")) lowHeap++; }
static const size_t REBOOT_LOG_FILE_MAX = 4780;
static bool LittleFSmounted = true;

static std::map<std::string, std::string> disk;
struct File {
  std::string path; bool open = false; size_t pos = 0;
  explicit operator bool() const { return open; }
  size_t size() const { return disk[path].size(); }
  size_t read(uint8_t* b, size_t n) {
    const std::string& s = disk[path]; if (n > s.size() - pos) n = s.size() - pos;
    memcpy(b, s.data() + pos, n); pos += n; return n;
  }
  size_t write(const uint8_t* b, size_t n) { disk[path].append((const char*)b, n); return n; }
  void close() { open = false; }
};
static struct {
  File open(const char* p, const char* mode, bool = false) {
    File f; f.path = p;
    if (mode[0] == 'w') { disk[p].clear(); f.open = true; } else f.open = disk.count(p) != 0;
    return f;
  }
} LittleFS;

static uint32_t largest = 0;
static int psram = 0;            // 0 absent, 1 works, 2 full
static int internalAllocs = 0;
static std::set<void*> live;
static uint32_t platformMaxFreeBlock() { return largest; }
static void* hostTake(size_t n) { void* p = malloc(n); live.insert(p); return p; }
static void* platformPsramAllocOnce(size_t n) { return psram == 1 ? hostTake(n) : nullptr; }
static void* hostMalloc(size_t n) { internalAllocs++; return n <= largest ? hostTake(n) : nullptr; }
static void hostFree(void* p) { if (p) { live.erase(p); free(p); } }
#define malloc hostMalloc
#define free hostFree
struct Upd {
  bool _serial_output = true;
@@CODE@@
};
#undef malloc
#undef free

int main(int argc, char** argv) {
  (void)argc; (void)platformPsramAllocOnce;
  largest = (uint32_t)atoi(argv[1]); psram = atoi(argv[2]);
  static Upd u;
  for (size_t i = 0; i < Upd::KEEP_COUNT; i++) {
    std::string s; const size_t n = Upd::KEEP_LIST[i].maxLen;   // the largest file the list allows
    for (size_t k = 0; k < n; k++) s += (char)('A' + (i * 7 + k) % 26);
    disk[Upd::KEEP_LIST[i].path] = s;
  }
  const std::map<std::string, std::string> before = disk;
  u._keepFiles();
  disk.clear();                  // the new image has none of them
  u._restoreKeptFiles();
  int back = 0;
  for (const auto& e : before) if (disk.count(e.first) && disk[e.first] == e.second) back++;
  printf("files=%d back=%d internal=%d low=%d leaked=%d\n", (int)before.size(), back, internalAllocs, lowHeap, (int)live.size());
}
"""


class KeepOnLowHeap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = UPD.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"^  struct KeepEntry \{.*?^  uint16_t _keepLen\[KEEP_COUNT\] = \{\};\n", src, re.M | re.S)
        if not m:
            raise AssertionError("the keep code was not found")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cpp = d / "keep.cpp"
        cpp.write_text(PROG.replace("@@CODE@@", m.group(0)), encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, d / ("keep.exe" if os.name == "nt" else "keep"))
        if cls.exe is None:
            cls.tmp.cleanup()
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_keep(self, largest, psram):
        out = subprocess.run([str(self.exe), str(largest), str(psram)], capture_output=True, text=True, timeout=20).stdout
        r = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", out)}
        self.assertEqual(r["files"], 12, out)
        self.assertEqual(r["leaked"], 0, "a copy was not freed")
        return r

    def test_psram_board_keeps_every_file_on_a_fragmented_heap(self):
        r = self.run_keep(7668, 1)
        self.assertEqual((r["back"], r["low"]), (12, 0))
        self.assertEqual(r["internal"], 0, "a copy came from the internal heap although PSRAM had room")

    def test_full_psram_falls_back_to_the_internal_heap(self):
        r = self.run_keep(40000, 2)
        self.assertEqual((r["back"], r["internal"], r["low"]), (12, 12, 0))

    def test_full_psram_and_a_fragmented_heap_skip_and_say_so(self):
        r = self.run_keep(7668, 2)
        self.assertEqual((r["back"], r["internal"], r["low"]), (0, 0, 12))

    def test_board_without_psram_is_unchanged(self):
        """Known limit: without PSRAM the reserve still refuses every copy at 7668 B; with room all files come back."""
        r = self.run_keep(7668, 0)
        self.assertEqual((r["back"], r["internal"], r["low"]), (0, 0, 12))
        r = self.run_keep(40000, 0)
        self.assertEqual((r["back"], r["internal"], r["low"]), (12, 12, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
