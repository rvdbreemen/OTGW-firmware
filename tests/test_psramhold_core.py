"""TASK-3429: the prerelease debug route /api/v2/debug/psramhold and the health field psram_maxblk.

Three layers of evidence:

 1. Core (AC1): the real hold core of restAPI.ino (the region between "TASK-3429 hold core begin" and "... end") is cut out and
    compiled on the host against a fake heap with two pools (PSRAM and internal RAM), first fit, a per-block header and
    pre-fragmented, behind stubbed heap_caps_malloc / heap_caps_free / heap_caps_get_free_size / heap_caps_get_largest_free_block.
    Every number below comes from that fake heap. Red on the code before: OTGW_RESTAPI_INO pointing at a restAPI.ino without
    the core makes the cut fail. Mutants of the real text must each fail at least one case.
 2. Handler and route (AC1/AC2): the handler is not executed on the host; its route line, auth, method, argument and field names
    are pinned by source regex (as tests/test_rest_advertised_inflight_3230.py does).
 3. Health field (AC3): the field name and its expression are pinned in sendHealth(), and docs/api/openapi.yaml describes it.
    The pin proves the code line, not the value; the value is shown on the bench.
"""
import os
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

REST_INO = Path(os.environ.get("OTGW_RESTAPI_INO", SRC / "restAPI.ino"))
OPENAPI = REPO / "docs" / "api" / "openapi.yaml"

FAKE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <string>
#define MALLOC_CAP_SPIRAM   1u
#define MALLOC_CAP_INTERNAL 2u
#define MALLOC_CAP_8BIT     4u

// Fake heap: a pool is a byte arena plus a block list (first fit, 8 B header per block, 4 B rounding, coalescing on free).
struct Blk { uint32_t off, size; bool used; };
struct Pool {
  std::vector<char> mem; std::vector<Blk> b; uint32_t allocs = 0, frees = 0;
  void init(uint32_t n) { mem.assign(n, 0); b.clear(); b.push_back({0, n, false}); allocs = frees = 0; }
  uint32_t freeSize() const { uint32_t t = 0; for (auto& x : b) if (!x.used) t += x.size; return t; }
  uint32_t largest() const { uint32_t m = 0; for (auto& x : b) if (!x.used && x.size > m) m = x.size; return m > 8 ? m - 8 : 0; }
  void* alloc(uint32_t n) {
    const uint32_t need = ((n + 3) & ~3u) + 8;
    for (size_t i = 0; i < b.size(); ++i) if (!b[i].used && b[i].size >= need) {
      const uint32_t rest = b[i].size - need;
      if (rest >= 16) { b[i].size = need; b.insert(b.begin() + i + 1, {b[i].off + need, rest, false}); }
      b[i].used = true; allocs++;
      return mem.data() + b[i].off + 8;
    }
    return nullptr;
  }
  void release(void* p) {
    if (!p) return;
    const uint32_t off = (uint32_t)((char*)p - mem.data()) - 8;
    for (size_t i = 0; i < b.size(); ++i) if (b[i].off == off) {
      b[i].used = false; frees++;
      if (i + 1 < b.size() && !b[i + 1].used) { b[i].size += b[i + 1].size; b.erase(b.begin() + i + 1); }
      if (i > 0 && !b[i - 1].used) { b[i - 1].size += b[i].size; b.erase(b.begin() + i); }
      return;
    }
  }
  bool owns(void* p) const { return (char*)p >= mem.data() && (char*)p < mem.data() + mem.size(); }
};
static Pool gPs, gIn;
static uint32_t gMaxAlloc = 0xFFFFFFFFu;   // an allocation above this size fails (the halving path)
static Pool& poolFor(uint32_t caps) { return (caps & MALLOC_CAP_INTERNAL) ? gIn : gPs; }
static size_t heap_caps_get_free_size(uint32_t caps) { return poolFor(caps).freeSize(); }
static size_t heap_caps_get_largest_free_block(uint32_t caps) { return poolFor(caps).largest(); }
static void* heap_caps_malloc(size_t n, uint32_t caps) { return n > gMaxAlloc ? nullptr : poolFor(caps).alloc((uint32_t)n); }
static void heap_caps_free(void* p) { if (!p) return; if (gPs.owns(p)) gPs.release(p); else gIn.release(p); }

// other users of the heap: small blocks that stay, with gaps between them (a fragmented heap)
static void fragment(Pool& p, uint32_t pieces, uint32_t keep, uint32_t gap) {
  std::vector<void*> tmp;
  for (uint32_t i = 0; i < pieces; ++i) { tmp.push_back(p.alloc(keep)); tmp.push_back(p.alloc(gap)); }
  for (size_t i = 1; i < tmp.size(); i += 2) p.release(tmp[i]);
  p.allocs = p.frees = 0;
}
"""

MAIN = r"""
static void line(const char* tag, int res) {
  std::printf("%s res=%d ps_free=%u ps_max=%u in_free=%u in_max=%u ps_alloc=%u ps_fr=%u in_alloc=%u in_fr=%u "
              "hp_blocks=%u hi_blocks=%u\n", tag, res, (unsigned)gPs.freeSize(), (unsigned)gPs.largest(), (unsigned)gIn.freeSize(),
              (unsigned)gIn.largest(), gPs.allocs, gPs.frees, gIn.allocs, gIn.frees, g_holdPsram.blocks, g_holdInt.blocks);
}
int main(int argc, char** argv) {
  const std::string sc = argc > 1 ? argv[1] : "";
  gPs.init(2u * 1024 * 1024); gIn.init(160u * 1024);
  fragment(gPs, 300, 700, 1500);     // PSRAM: 300 pieces kept, 300 gaps of 1500 B
  fragment(gIn, 40, 900, 1200);      // internal: the same idea, smaller; the rest of the arena stays one big block
  if (sc == "psram_hold") { line("before", 0); int r = restHoldFill(false, 100000); line("after", r); }
  else if (sc == "psram_hold_above_free") { line("before", 0); int r = restHoldFill(false, 3u * 1024 * 1024); line("after", r); }
  else if (sc == "psram_halving") { gMaxAlloc = 65536; line("before", 0); int r = restHoldFill(false, 100000); line("after", r); }
  else if (sc == "psram_second_hold") { restHoldFill(false, 100000); line("first", 0); int r = restHoldFill(false, 100000); line("second", r); }
  else if (sc == "psram_leave_low") { line("before", 0); int r = restHoldFill(false, 512); line("after", r); }
  else if (sc == "internal_hold") { line("before", 0); int r = restHoldFill(true, 20480); line("after", r); }
  else if (sc == "internal_floor") { line("before", 0); int r = restHoldFill(true, 18432); line("after", r); }
  else if (sc == "internal_leave_low") { line("before", 0); int r = restHoldFill(true, 18431); line("after", r); }
  else if (sc == "internal_leave_4096") { line("before", 0); int r = restHoldFill(true, 4096); line("after", r); }
  else if (sc == "internal_no_reserve") {
    // fill the internal arena with 8 KB blocks so that no block of 16384 B exists
    gIn.init(160u * 1024); std::vector<void*> keep; void* p; while ((p = gIn.alloc(8000)) != nullptr) keep.push_back(p);
    for (size_t i = 0; i < keep.size(); i += 2) gIn.release(keep[i]);        // every second block free again: many holes of 8 KB, none of 16 KB
    gIn.allocs = gIn.frees = 0; line("before", 0); int r = restHoldFill(true, 20480); line("after", r);
  }
  else if (sc == "both_then_release") {
    line("before", 0);
    restHoldFill(false, 100000); restHoldFill(true, 20480); line("held", 0);
    restHoldRelease(0); restHoldRelease(1); line("released", 0);
  }
  else return 2;
  return 0;
}
"""


def core_text(src):
    m = re.search(r"^// TASK-3429 hold core begin[^\n]*\n(.*?)^// TASK-3429 hold core end", src, re.S | re.M)
    if not m:
        raise AssertionError("TASK-3429 hold core not found in restAPI.ino")
    return m.group(1)


def run(core, scenario, tag):
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / f"hold_{tag}.cpp"
        cpp.write_text(FAKE + "\n" + core + "\n" + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / f"hold_{tag}.exe")
        if exe is None:
            return None
        r = subprocess.run([str(exe), scenario], capture_output=True, text=True, check=True)
    out = {}
    for ln in r.stdout.splitlines():
        name, _, rest = ln.partition(" ")
        out[name] = {k: int(v) for k, v in (kv.split("=") for kv in rest.split())}
    return out


def src_text():
    return REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")


TOL = 200   # leave + 2 * REST_HOLD_SLACK (64) + one allocator header (8) + rounding: stated tolerance of the hold


class HoldCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = core_text(src_text())

    def need(self, r):
        if r is None:
            self.skipTest("no host C++ compiler")
        return r

    def test_psram_hold_ends_at_leave(self):
        o = self.need(run(self.core, "psram_hold", "a"))
        self.assertGreater(o["before"]["ps_free"], 1_000_000)
        self.assertLess(o["before"]["ps_max"], o["before"]["ps_free"])           # fragmented: the largest block is below free
        self.assertEqual(o["after"]["res"], 0)
        self.assertGreaterEqual(o["after"]["ps_free"], 100000)
        self.assertLessEqual(o["after"]["ps_free"], 100000 + TOL)
        self.assertEqual(o["after"]["in_alloc"], 0)                              # internal RAM untouched
        self.assertGreater(o["after"]["hp_blocks"], 0)
        self.assertEqual(o["after"]["hi_blocks"], 0)

    def test_psram_leave_above_free_allocates_nothing(self):
        o = self.need(run(self.core, "psram_hold_above_free", "b"))
        self.assertEqual(o["after"]["res"], 0)
        self.assertEqual(o["after"]["ps_alloc"], 0)
        self.assertEqual(o["after"]["ps_free"], o["before"]["ps_free"])

    def test_psram_failing_big_allocation_halves_and_still_ends_at_leave(self):
        o = self.need(run(self.core, "psram_halving", "c"))
        self.assertGreaterEqual(o["after"]["ps_free"], 100000)
        self.assertLessEqual(o["after"]["ps_free"], 100000 + TOL)

    def test_second_hold_adds_nothing(self):
        o = self.need(run(self.core, "psram_second_hold", "d"))
        self.assertEqual(o["second"]["ps_alloc"], o["first"]["ps_alloc"])
        self.assertEqual(o["second"]["hp_blocks"], o["first"]["hp_blocks"])

    def test_psram_leave_under_1024_is_refused(self):
        o = self.need(run(self.core, "psram_leave_low", "e"))
        self.assertEqual(o["after"]["res"], 1)
        self.assertEqual(o["after"]["ps_alloc"], 0)

    def test_internal_hold_keeps_floor_and_a_16k_block(self):
        o = self.need(run(self.core, "internal_hold", "f"))
        self.assertEqual(o["after"]["res"], 0)
        self.assertGreaterEqual(o["after"]["in_free"], 20480)
        self.assertLessEqual(o["after"]["in_free"], 20480 + TOL)
        self.assertGreaterEqual(o["after"]["in_max"], 16384)
        self.assertEqual(o["after"]["ps_alloc"], 0)                              # PSRAM untouched
        self.assertGreater(o["after"]["hi_blocks"], 0)

    def test_internal_at_the_floor(self):
        o = self.need(run(self.core, "internal_floor", "g"))
        self.assertEqual(o["after"]["res"], 0)
        self.assertGreaterEqual(o["after"]["in_free"], 18432)                    # never below the floor
        self.assertLessEqual(o["after"]["in_free"], 18432 + TOL)
        self.assertGreaterEqual(o["after"]["in_max"], 16384)

    def test_internal_leave_under_floor_is_refused_and_allocates_nothing(self):
        for sc, tag in (("internal_leave_low", "h"), ("internal_leave_4096", "i")):
            o = self.need(run(self.core, sc, tag))
            self.assertEqual(o["after"]["res"], 1, sc)
            self.assertEqual(o["after"]["in_alloc"], 0, sc)
            self.assertEqual(o["after"]["in_free"], o["before"]["in_free"], sc)

    def test_internal_without_a_16k_block_is_refused_and_allocates_nothing(self):
        o = self.need(run(self.core, "internal_no_reserve", "j"))
        self.assertLess(o["before"]["in_max"], 16384)
        self.assertEqual(o["after"]["res"], 2)
        self.assertEqual(o["after"]["in_alloc"], 0)

    def test_release_frees_every_block_of_both_pools(self):
        o = self.need(run(self.core, "both_then_release", "k"))
        self.assertGreater(o["held"]["ps_alloc"], 0)
        self.assertGreater(o["held"]["in_alloc"], 0)
        # the reserve block is one more alloc and one more free on the internal side; the rest is the held list
        self.assertEqual(o["released"]["ps_fr"], o["released"]["ps_alloc"])
        self.assertEqual(o["released"]["in_fr"], o["released"]["in_alloc"])
        self.assertEqual(o["released"]["ps_free"], o["before"]["ps_free"])
        self.assertEqual(o["released"]["in_free"], o["before"]["in_free"])
        self.assertEqual(o["released"]["ps_max"], o["before"]["ps_max"])
        self.assertEqual(o["released"]["hp_blocks"] + o["released"]["hi_blocks"], 0)


class Mutants(unittest.TestCase):
    """Each mutant of the real core text must fail at least one case of HoldCore."""

    @classmethod
    def setUpClass(cls):
        cls.core = core_text(src_text())

    def failing(self, mutated, scenarios):
        for sc, tag in scenarios:
            try:
                o = run(mutated, sc, "m" + tag)
            except (subprocess.CalledProcessError, AssertionError):
                return True
            if o is None:
                self.skipTest("no host C++ compiler")
            yield_ok = self.check(sc, o)
            if not yield_ok:
                return True
        return False

    @staticmethod
    def check(sc, o):
        if sc == "internal_hold":
            return 20480 <= o["after"]["in_free"] <= 20480 + TOL and o["after"]["in_max"] >= 16384
        if sc == "internal_leave_low":
            return o["after"]["res"] == 1 and o["after"]["in_alloc"] == 0
        if sc == "both_then_release":
            r = o["released"]
            return r["ps_fr"] == r["ps_alloc"] and r["in_fr"] == r["in_alloc"] and r["ps_free"] == o["before"]["ps_free"]
        return True

    def test_reserve_not_taken_first(self):
        m = self.core.replace("void* reserve = heap_caps_malloc(REST_HOLD_INT_RESERVE, caps);", "void* reserve = nullptr;")
        self.assertNotEqual(m, self.core)
        self.assertTrue(self.failing(m, [("internal_hold", "1")]))

    def test_floor_check_removed(self):
        m = self.core.replace("if (leave < (internal ? REST_HOLD_INT_FLOOR : REST_HOLD_PSRAM_MIN_LEAVE)) return REST_HOLD_LEAVE_TOO_LOW;", "")
        self.assertNotEqual(m, self.core)
        self.assertTrue(self.failing(m, [("internal_leave_low", "2")]))

    def test_release_skips_the_last_block(self):
        m = self.core.replace("while (pool.head) {", "while (pool.head && *(void**)pool.head) {")
        self.assertNotEqual(m, self.core)
        self.assertTrue(self.failing(m, [("both_then_release", "3")]))


class HandlerAndHealthPins(unittest.TestCase):
    """Source pins: the handler is not executed on the host (see the module docstring)."""

    @classmethod
    def setUpClass(cls):
        cls.src = src_text()

    def handler(self):
        m = re.search(r"^static void handleDebugPsramHold\(.*?^\}\s*$", self.src, re.S | re.M)
        self.assertIsNotNone(m, "handleDebugPsramHold not found")
        return m.group(0)

    def test_no_user_type_in_a_hold_function_signature(self):
        # The Arduino .ino prototype generator hoists a declaration of every function above the type definitions. A signature that
        # names RestHoldPool or RestHoldResult then fails the esp32-combo build ("not declared in this scope"); the host test cannot
        # see it because it never runs the generator (found on the first build of TASK-3429).
        core = core_text(self.src)
        sigs = re.findall(r"^static\s+[\w:<>\s\*&]+?\s+(restHold\w+)\s*\(([^)]*)\)", core, re.M)
        self.assertGreaterEqual(len(sigs), 4, sigs)
        for name, args in sigs:
            self.assertNotIn("RestHold", args, name)
        for m in re.finditer(r"^static\s+(RestHold\w+)[\s&\*]+restHold\w+\s*\(", core, re.M):
            self.fail("return type %s in a hold function signature" % m.group(1))

    def test_route_sits_next_to_cbufprobe_in_the_prerelease_region(self):
        m = re.search(r"^#if defined\(_VERSION_PRERELEASE\)\n(  if \(wc > 4 && strcasecmp_P\(words\[4\], PSTR\(\"restgate\"\)\).*?)^#endif", self.src, re.S | re.M)
        self.assertIsNotNone(m)
        self.assertIn('PSTR("psramhold")', m.group(1))
        self.assertIn("handleDebugPsramHold(words, wc, method)", m.group(1))

    def test_handler_is_admin_post_only_with_the_named_arguments(self):
        h = self.handler()
        self.assertLess(h.index("checkHttpAuth()"), h.index("HTTP_POST"))
        self.assertLess(h.index("HTTP_POST"), h.index("restBeginStream"))
        for needle in ('hasArgCompat("release")', 'hasArgCompat("leave")', 'hasArgCompat("caps")', "REST: debug psramhold",
                       "restHoldRelease(0)", "restHoldRelease(1)"):
            self.assertIn(needle, h)
        # the stream is opened before the hold takes PSRAM
        self.assertLess(h.index("restBeginStream"), h.index("restHoldFill(internal, leave)"))
        for f in ("free_before", "free_after", "maxblk_before", "maxblk_after", "held_blocks_psram", "held_blocks_internal"):
            self.assertIn('F("%s")' % f, h)

    def test_health_field_name_and_source(self):
        m = re.search(r'je\.field\(F\("psram_maxblk"\),\s*\(uint32_t\)\(platformHasPsram\(\) \? heap_caps_get_largest_free_block\(MALLOC_CAP_SPIRAM\) : 0\)\);',
                      self.src)
        self.assertIsNotNone(m, "psram_maxblk health field with its source not found")
        health = re.search(r"^void sendHealth\(\)\n\{.*?^\} // sendHealth\(\)", self.src, re.S | re.M)
        self.assertIsNotNone(health)
        self.assertIn(m.group(0), health.group(0))

    def test_openapi_describes_the_field(self):
        text = OPENAPI.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"/v2/health:.*?\n  /", text, re.S)
        self.assertIsNotNone(m)
        self.assertIn("psram_maxblk:", m.group(0))
        self.assertIn("MALLOC_CAP_SPIRAM", m.group(0))


if __name__ == "__main__":
    unittest.main()
