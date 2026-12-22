"""TASK-3329: the prerelease internal-heap block map (heapMapDiag.h), telnet key 'M'.

Reads the REAL header, compiled on the host, twice: with _VERSION_PRERELEASE (the collector and the line formatters) and without
(nothing survives). The harness plays the heap_caps_walk callback: it feeds blocks region by region, in address order, exactly as
the IDF walker delivers them, and the header must keep per-region counters, the 16 largest free blocks (address, size) and for each
free block the used block before and after it. That neighbour is how a pinned largest block gets a name (the build has no heap
tracing, so a block has an address and a size, no owner).

Checks: counters and totals; the top-16 is the 16 largest and sorted; the neighbours (before, after, none at a region edge); more
than 8 regions are counted as dropped, not written out of bounds; the formatted lines carry address, size and neighbours; the
walker callback never allocates (the header has no new, malloc or String); a stable build compiles to nothing. Text checks on
the wiring: the telnet key 'M' only asks for a dump, the dump is made by the 1 Hz loop-task tick inside _VERSION_PRERELEASE,
walks MALLOC_CAP_INTERNAL, and prints the free heap and largest block before and after as its own effect.
What it cannot reach: the IDF walker itself and the real heap layout (bench: key M on .63 and .76).
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

PRE = r"""
#include <cstdio>
#include <cstring>
#define PSTR(x) x
#define snprintf_P snprintf
#define _VERSION_PRERELEASE beta.1
#include "heapMapDiag.h"

static void feed(HeapMap& m, uint32_t rs, uint32_t re, uint32_t addr, uint32_t size, bool used) { heapMapBlock(m, rs, re, addr, size, used); }

int main() {
  static HeapMap m;
  heapMapReset(m);
  // region A 0x3fc90000..0x3fcb0000: used 100, free 7668 (named neighbours), used 200, free 500, used 64
  feed(m, 0x3fc90000, 0x3fcb0000, 0x3fc90010, 100, true);
  feed(m, 0x3fc90000, 0x3fcb0000, 0x3fc90080, 7668, false);
  feed(m, 0x3fc90000, 0x3fcb0000, 0x3fc91e00, 200, true);
  feed(m, 0x3fc90000, 0x3fcb0000, 0x3fc91ee0, 500, false);
  feed(m, 0x3fc90000, 0x3fcb0000, 0x3fc920f0, 64, true);
  // region B 0x3fce0000..0x3fcf0000: free 3000 first in the region (no block before it), then used 48, then free 900 last (no block after it)
  feed(m, 0x3fce0000, 0x3fcf0000, 0x3fce0010, 3000, false);
  feed(m, 0x3fce0000, 0x3fcf0000, 0x3fce0bd0, 48, true);
  feed(m, 0x3fce0000, 0x3fcf0000, 0x3fce0c10, 900, false);
  std::printf("regions %u blocks %lu top %u dropped_regions %u\n", (unsigned)m.nReg, (unsigned long)m.blocks, (unsigned)m.nTop, (unsigned)m.droppedRegions);
  for (unsigned i = 0; i < m.nReg; i++)
    std::printf("reg %u start %lx end %lx free %lu fb %lu used %lu ub %lu largest %lu\n", i, (unsigned long)m.reg[i].start, (unsigned long)m.reg[i].end,
                (unsigned long)m.reg[i].freeBytes, (unsigned long)m.reg[i].freeBlocks, (unsigned long)m.reg[i].usedBytes,
                (unsigned long)m.reg[i].usedBlocks, (unsigned long)m.reg[i].largestFree);
  for (unsigned i = 0; i < m.nTop; i++) {
    const HeapMapFree& f = m.top[i];
    std::printf("top %u addr %lx size %lu reg %u prev %lx %lu next %lx %lu nextset %d prevset %d\n", i, (unsigned long)f.addr, (unsigned long)f.size, (unsigned)f.region,
                (unsigned long)f.prevAddr, (unsigned long)f.prevSize, (unsigned long)f.nextAddr, (unsigned long)f.nextSize, (int)f.nextSet, (int)f.prevSet);
  }
  char line[200];
  heapMapHeader(line, sizeof line, m);       std::printf("L1 %s\n", line);
  heapMapRegionLine(line, sizeof line, m, 0); std::printf("L2 %s\n", line);
  heapMapFreeLine(line, sizeof line, m, 0);   std::printf("L3 %s\n", line);
  heapMapFreeLine(line, sizeof line, m, 2);   std::printf("L4 %s\n", line);

  // 20 free blocks of distinct sizes in one region: the 16 largest are kept, largest first
  static HeapMap t;
  heapMapReset(t);
  uint32_t a = 0x3fd00000;
  for (uint32_t i = 1; i <= 20; i++) {
    feed(t, 0x3fd00000, 0x3fd80000, a, 32, true); a += 64;
    feed(t, 0x3fd00000, 0x3fd80000, a, 1000 + i * 10, false); a += 4096;
  }
  feed(t, 0x3fd00000, 0x3fd80000, a, 32, true);
  std::printf("t top %u first %lu last %lu\n", (unsigned)t.nTop, (unsigned long)t.top[0].size, (unsigned long)t.top[t.nTop - 1].size);
  bool sorted = true; for (unsigned i = 1; i < t.nTop; i++) if (t.top[i - 1].size < t.top[i].size) sorted = false;
  std::printf("t sorted %d freeblocks %lu\n", (int)sorted, (unsigned long)t.reg[0].freeBlocks);
  // a kept entry still carries the used block after it, also after later inserts moved it
  std::printf("t first_next %lx %lu set %d\n", (unsigned long)t.top[0].nextAddr, (unsigned long)t.top[0].nextSize, (int)t.top[0].nextSet);

  // more regions than slots: counted, no overflow
  static HeapMap r;
  heapMapReset(r);
  for (uint32_t i = 0; i < 12; i++) feed(r, 0x3fc00000 + i * 0x10000, 0x3fc08000 + i * 0x10000, 0x3fc00010 + i * 0x10000, 100, true);
  std::printf("r regions %u dropped %u blocks %lu\n", (unsigned)r.nReg, (unsigned)r.droppedRegions, (unsigned long)r.blocks);
  return 0;
}
"""

STABLE = r"""
#include <cstdio>
#include "heapMapDiag.h"
int main() {
#if defined(HEAPMAP_TOP)
  std::printf("LEAK\n"); return 1;
#endif
  std::printf("EMPTY\n");
  return 0;
}
"""


def lines(out):
    d = {}
    for ln in out.splitlines():
        k, *rest = ln.split(" ", 1)
        d.setdefault(k, []).append(rest[0] if rest else "")
    return d


class Collector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        wd = Path(cls.tmp.name)
        cpp = wd / "pre.cpp"
        cpp.write_text(PRE.replace('#include "heapMapDiag.h"', '#include "' + str(SRC / "heapMapDiag.h").replace("\\", "/") + '"'), encoding="utf-8")
        exe = compile_cpp(cpp, wd / "pre.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        cls.d = lines(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counters_per_region_and_totals(self):
        self.assertEqual(self.d["regions"], ["2 blocks 8 top 4 dropped_regions 0"])
        self.assertIn("0 start 3fc90000 end 3fcb0000 free 8168 fb 2 used 364 ub 3 largest 7668", self.d["reg"])
        self.assertIn("1 start 3fce0000 end 3fcf0000 free 3900 fb 2 used 48 ub 1 largest 3000", self.d["reg"])

    def test_top_free_blocks_are_sorted_and_name_their_neighbours(self):
        top = self.d["top"]
        self.assertEqual(len(top), 4)
        # largest first; the 7668 block has a used block of 100 before it and one of 200 after it
        self.assertEqual(top[0], "0 addr 3fc90080 size 7668 reg 0 prev 3fc90010 100 next 3fc91e00 200 nextset 1 prevset 1")
        self.assertEqual(top[1], "1 addr 3fce0010 size 3000 reg 1 prev 0 0 next 3fce0bd0 48 nextset 1 prevset 0")   # first in its region
        self.assertEqual(top[2], "2 addr 3fce0c10 size 900 reg 1 prev 3fce0bd0 48 next 0 0 nextset 0 prevset 1")      # last in its region
        self.assertTrue(top[3].startswith("3 addr 3fc91ee0 size 500 reg 0 prev 3fc91e00 200 next 3fc920f0 64"))

    def test_only_the_16_largest_are_kept(self):
        self.assertEqual(self.d["t"][0], "top 16 first 1200 last 1050")
        self.assertEqual(self.d["t"][1], "sorted 1 freeblocks 20")
        self.assertTrue(self.d["t"][2].startswith("first_next "))
        self.assertTrue(self.d["t"][2].endswith("32 set 1"))

    def test_too_many_regions_are_counted_not_written(self):
        self.assertEqual(self.d["r"][0], "regions 8 dropped 4 blocks 12")

    def test_formatted_lines_carry_address_size_and_neighbours(self):
        self.assertIn("7668", self.d["L3"][0])
        self.assertIn("3fc90080", self.d["L3"][0])
        self.assertIn("3fc90010", self.d["L3"][0])
        self.assertIn("3fc91e00", self.d["L3"][0])
        self.assertIn("3fc90000", self.d["L2"][0])
        self.assertIn("blocks 8", self.d["L1"][0])
        self.assertIn("none", self.d["L4"][0])     # top[2] sits at the end of its region: no block after it


def static_map_problems(helper_src):
    """TASK-3329 port: the map is allocated on the key press, never a static or global HeapMap (0 B static RAM)."""
    probs = []
    if re.search(r"^\s*(?:static\s+)?HeapMap\s+\w+\s*;", helper_src, re.M):
        probs.append("static or global HeapMap")
    a = re.search(r"static void\* heapMapAlloc\(.*?^\}", helper_src, re.S | re.M)
    if a is None:
        probs.append("heapMapAlloc missing")
    else:
        body = a.group(0)
        sp, it = body.find("MALLOC_CAP_SPIRAM"), body.find("MALLOC_CAP_INTERNAL")
        if sp < 0 or it < 0 or sp > it or "platformHasPsram()" not in body:
            probs.append("heapMapAlloc does not try PSRAM first, then internal")
    if not re.search(r"static void heapMapRelease\(void\* p\) \{ heap_caps_free\(p\); \}", helper_src):
        probs.append("heapMapRelease does not free with heap_caps_free")
    return probs


PAIR = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define PSTR(x) x
#define snprintf_P snprintf
#define _VERSION_PRERELEASE beta.1
#include "heapMapDiag.h"

static int allocs = 0, frees = 0, walks = 0, failNext = 0;
static void* live = nullptr;
static char first[220];
static int emits = 0;
static void* al(size_t n, const char** where) { allocs++; *where = "internal"; if (failNext) return nullptr; live = std::malloc(n); return live; }
static void fr(void* p) { frees++; if (p != live) std::printf("WRONGFREE\n"); std::free(p); live = nullptr; }
static void wk(HeapMap& m) { walks++; heapMapBlock(m, 0x3fc90000, 0x3fcb0000, 0x3fc90010, 100, true); heapMapBlock(m, 0x3fc90000, 0x3fcb0000, 0x3fc90080, 7668, false); }
static void em(const char* l) { if (emits++ == 0) std::snprintf(first, sizeof first, "%s", l); }

int main() {
  bool ok = heapMapDump(al, fr, wk, em);
  std::printf("ok ret %d allocs %d frees %d walks %d emits %d\n", (int)ok, allocs, frees, walks, emits);
  std::printf("ok first %s\n", first);
  allocs = frees = walks = emits = 0; failNext = 1;
  bool bad = heapMapDump(al, fr, wk, em);
  std::printf("fail ret %d allocs %d frees %d walks %d emits %d\n", (int)bad, allocs, frees, walks, emits);
  std::printf("fail first %s\n", first);
  return 0;
}
"""


def run_pair(header_text):
    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        (wd / "heapMapDiag.h").write_text(header_text, encoding="utf-8")
        cpp = wd / "pair.cpp"
        cpp.write_text(PAIR, encoding="utf-8")
        exe = compile_cpp(cpp, wd / "pair.exe")
        if exe is None:
            return None
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout


class AllocateOnRequest(unittest.TestCase):
    """TASK-3329 port: heapMapDump() allocates the map, walks, prints and frees it exactly once; a failed allocation is said, not walked."""

    @classmethod
    def setUpClass(cls):
        cls.hdr = (SRC / "heapMapDiag.h").read_text(encoding="utf-8")
        cls.out = run_pair(cls.hdr)

    def setUp(self):
        if self.out is None:
            self.skipTest("no host C++ compiler")

    def test_one_allocation_one_free_one_walk(self):
        d = lines(self.out)
        self.assertIn("ret 1 allocs 1 frees 1 walks 1", d["ok"][0])
        self.assertNotIn("WRONGFREE", self.out)
        self.assertRegex(d["ok"][1], r"map buffer \d+ B at 0x[0-9a-f]{8,} in internal")

    def test_failed_allocation_is_reported_and_not_walked(self):
        d = lines(self.out)
        self.assertIn("ret 0 allocs 1 frees 0 walks 0 emits 1", d["fail"][0])
        self.assertRegex(d["fail"][1], r"allocation of \d+ B failed \(internal\), no walk")

    def test_a_leaking_variant_is_caught(self):
        mut = self.hdr.replace("  release(m);\n", "")
        self.assertNotEqual(mut, self.hdr)
        out = run_pair(mut)
        self.assertIn("frees 0", lines(out)["ok"][0])
        self.assertNotIn("ret 1 allocs 1 frees 1 walks 1", lines(out)["ok"][0])

    def test_a_static_variant_is_caught(self):
        s = (SRC / "helperStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertEqual(static_map_problems(s), [])
        self.assertIn("static or global HeapMap", static_map_problems(s.replace("static volatile bool s_heapMapReq", "static HeapMap g_heapMap;\nstatic volatile bool s_heapMapReq")))
        swapped = s.replace("MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT", "TMPCAP").replace("MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT", "MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT").replace("TMPCAP", "MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT")
        self.assertTrue(static_map_problems(swapped))


class StableBuild(unittest.TestCase):
    def test_stable_build_has_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            wd = Path(td)
            cpp = wd / "st.cpp"
            cpp.write_text(STABLE.replace('#include "heapMapDiag.h"', '#include "' + str(SRC / "heapMapDiag.h").replace("\\", "/") + '"'), encoding="utf-8")
            exe = compile_cpp(cpp, wd / "st.exe")
            if exe is None:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
            self.assertIn("EMPTY", out)


class Wiring(unittest.TestCase):
    def test_header_never_allocates_inside_the_walker(self):
        h = (SRC / "heapMapDiag.h").read_text(encoding="utf-8")
        for bad in ("malloc(", "new ", "String", "std::vector", "std::string", "Debugf", "Serial"):
            self.assertNotIn(bad, h, bad)

    def test_telnet_key_m_only_asks_for_a_dump_inside_the_prerelease_guard(self):
        s = (SRC / "handleDebug.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"#if defined\(_VERSION_PRERELEASE\)\n\s*case 'H':.*?#endif", s, re.S)
        self.assertIsNotNone(m)
        self.assertRegex(m.group(0), r"(?s)case 'M':.*?heapMapRequestDump\(\);")
        self.assertNotIn("heap_caps_walk", s)

    def test_loop_task_tick_walks_internal_heap_and_reports_its_own_effect(self):
        s = (SRC / "helperStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"^void heapMapTick\(\) \{.*?^\}\s*$", s, re.S | re.M)
        self.assertIsNotNone(m, "heapMapTick() missing in helperStuff.ino")
        body = m.group(0)
        # TASK-3329 port: the tick hands the four steps to heapMapDump(); the walk itself is heapMapWalkInternal()
        self.assertIn("heapMapDump(heapMapAlloc, heapMapRelease, heapMapWalkInternal, heapMapEmit)", body)
        wk = re.search(r"static void heapMapWalkInternal\(HeapMap& m\) \{[^\n]*\}", s)
        self.assertIsNotNone(wk)
        self.assertIn("heap_caps_walk(MALLOC_CAP_INTERNAL", wk.group(0))
        self.assertEqual(static_map_problems(s), [])
        self.assertEqual(body.count("platformMaxFreeBlock()"), 2, "largest block read before and after the dump")
        self.assertEqual(body.count("platformFreeHeap()"), 2, "free heap read before and after the dump")
        self.assertIn("self", body)
        # the walker callback only collects: no print inside it
        cb = re.search(r"static bool heapMapWalker\(.*?^\}\s*$", s, re.S | re.M)
        self.assertIsNotNone(cb)
        self.assertNotIn("Debug", cb.group(0))
        wm = re.search(r"^void sampleHeapWatermark\(\) \{.*?^\}\s*$", s, re.S | re.M)
        self.assertRegex(wm.group(0), r"#if defined\(_VERSION_PRERELEASE\)\n(?:[^\n]*\n)*?\s*heapMapTick\(\);[^\n]*\n(?:[^\n]*\n)*?#endif")

    def test_header_is_included_once(self):
        h = (SRC / "OTGW-firmware.h").read_text(encoding="utf-8")
        self.assertEqual(h.count('#include "heapMapDiag.h"'), 1)


if __name__ == "__main__":
    unittest.main()
