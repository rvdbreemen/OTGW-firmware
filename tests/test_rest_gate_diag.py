"""TASK-3104 parts A to C: the prerelease switches and the statistics of the REST admission gate.

Three checks on the real code (restGateDiag.h and the pieces of restAPI.ino, cut out and compiled on the host):

 1. Header: without _VERSION_PRERELEASE restGateDiag.h holds only the admission rule of ADR-300 (three constants, RestGateReason,
    restRuleVerdict()); with it the endpoint rows, the percentile and the knob parser behave as the spec says (task3104_ac5_spec.md,
    parts A to C).
 2. restEffectiveInflightCap() compiled as a prerelease build against the same function of the pinned base commit
    (BASE_REV, the release commit 2bf4b3ab8; the pin works only while that commit stays reachable): with restrule = 0 (the A/B arm of
    ADR-300) it answers exactly as the base on a grid of block, free heap, in-flight and cap values; with restrule = 1 (the default)
    the answer follows the ADR-300 rule. The stable build is covered by tests/test_rest_admission_rule.py.
 3. Guard: every new symbol of TASK-3104 in restAPI.ino, OTGW-firmware.ino and OTGW-firmware.h sits inside an
    '#if defined(_VERSION_PRERELEASE)' region, so a stable build has no restrule, txcap, restgate, cbufprobe or sampler line.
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
BASE_REV = os.environ.get("OTGW_REST_BASE", "2bf4b3ab8")   # the release commit before TASK-3104; must stay reachable
STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define REST_MAX_INFLIGHT 2
struct { struct { uint8_t iRestCap = 2; } debug; } state;
static uint32_t g_maxBlock = 40000, g_freeHeap = 60000;
static uint32_t platformMaxFreeBlock() { return g_maxBlock; }
static uint32_t platformFreeHeap() { return g_freeHeap; }
static bool g_force = false;
static inline bool restForceStarved() { return g_force; }
static uint8_t restInFlight = 0;
"""


def cut(src, signature):
    m = re.search(r"^" + re.escape(signature) + r".*?^\}\s*$", src, re.S | re.M)
    if not m:
        raise AssertionError(signature + " not found")
    return m.group(0)


def cap_base_block(src):
    m = re.search(r"^#if defined\(_VERSION_PRERELEASE\)\nstatic inline uint8_t restCapBase\(\).*?^#endif\n", src, re.S | re.M)
    if not m:
        raise AssertionError("restCapBase() block not found")
    return m.group(0)


def base_text():
    return subprocess.run(["git", "show", f"{BASE_REV}:src/OTGW-firmware/restAPI.ino"], cwd=REPO, capture_output=True,
                          text=True, check=True).stdout.replace("\r\n", "\n")


def gate_state_block(src):
    m = re.search(r"^#if defined\(_VERSION_PRERELEASE\)\n// TASK-3104 parts A to C.*?^#endif\n", src, re.S | re.M)
    if not m:
        raise AssertionError("TASK-3104 state block not found in restAPI.ino")
    return m.group(0)


GRID_MAIN = r"""
int main(int argc, char** argv) {
  const int rule = argc > 1 ? atoi(argv[1]) : 0;
  const int rmax = argc > 2 ? atoi(argv[2]) : 12288;
#if defined(HAS_KNOBS)
  g_restKnobs.rule = (uint16_t)rule; g_restKnobs.rmax = (uint16_t)rmax;
#else
  (void)rule; (void)rmax;
#endif
  const uint32_t blocks[] = {0, 15999, 16000, 20000, 23999, 24000, 30000};
  const uint32_t frees[]  = {4000, 16000, 20479, 20480, 30000};
  for (uint32_t mb : blocks) for (uint32_t fh : frees) for (int inf = 0; inf <= 3; ++inf) for (int cap = 2; cap <= 8; cap += 3) for (int fs = 0; fs < 2; ++fs) {
    g_maxBlock = mb; g_freeHeap = fh; restInFlight = (uint8_t)inf; state.debug.iRestCap = (uint8_t)cap; g_force = fs != 0;
    std::printf("%u %u %d %d %d %u\n", (unsigned)mb, (unsigned)fh, inf, cap, fs, (unsigned)restEffectiveInflightCap());
  }
  return 0;
}
"""


def run_grid(text, prerelease, with_knobs, rule=0, rmax=12288, tag="x"):
    define = "#define _VERSION_PRERELEASE \"beta.1\"\n" if prerelease else ""
    knobs = "#define HAS_KNOBS 1\n" if with_knobs else ""
    hdr = '#include "restGateDiag.h"\n' if with_knobs else ""
    tmp = tempfile.TemporaryDirectory()
    cpp = Path(tmp.name) / f"grid_{tag}.cpp"
    cpp.write_text(define + knobs + "#include <cstdint>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n"
                   + STUBS + hdr + text + GRID_MAIN, encoding="utf-8")
    (Path(tmp.name) / "restGateDiag.h").write_text((SRC / "restGateDiag.h").read_text(encoding="utf-8"), encoding="utf-8")
    exe = compile_cpp(cpp, Path(tmp.name) / f"grid_{tag}.exe")
    if exe is None:
        tmp.cleanup()
        return None
    r = subprocess.run([str(exe), str(rule), str(rmax)], capture_output=True, text=True, check=True)
    tmp.cleanup()
    return r.stdout.splitlines()


def old_pieces():
    s = base_text()
    return cap_base_block(s) + cut(s, "static inline uint8_t restEffectiveInflightCap(") + "\n"


def new_pieces():
    s = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    return cap_base_block(s) + gate_state_block(s) + cut(s, "static inline uint8_t restEffectiveInflightCap(") + "\n"


class Header(unittest.TestCase):
    def build_and_run(self, define, main, tag):
        define_txt = "#define _VERSION_PRERELEASE \"beta.1\"\n" if define else ""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / f"hdr_{tag}.cpp"
        cpp.write_text(define_txt + '#include <cstdio>\n#include "restGateDiag.h"\n' + main, encoding="utf-8")
        (Path(tmp.name) / "restGateDiag.h").write_text((SRC / "restGateDiag.h").read_text(encoding="utf-8"), encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp.name) / f"hdr_{tag}.exe")
        if exe is None:
            self.skipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_stable_build_has_only_the_admission_rule(self):
        # ADR-300: the rule is in every build; everything else of the header stays prerelease only.
        text = (SRC / "restGateDiag.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        stable_part = text.split("#if defined(_VERSION_PRERELEASE)")[0]
        for name in ("REST_ROWS", "RestGateKnobs", "RestGateRow", "restKnobSet", "REST_RMAX_DEFAULT"):
            self.assertNotIn(name, stable_part, name + " must stay prerelease only")
        out = self.build_and_run(False, r"""
int main() {
  std::printf("rule %u %u %u v %d %d %d\n", (unsigned)REST_RULE_BNEED, (unsigned)REST_RULE_FNEED_BASE, (unsigned)REST_RMAX,
              (int)restRuleVerdict(8191, 60000, REST_RMAX), (int)restRuleVerdict(8192, 22527, REST_RMAX), (int)restRuleVerdict(8192, 22528, REST_RMAX));
  return 0;
}
""", "stable")
        self.assertIn("rule 8192 8192 14336 v 2 3 0", out)

    def test_requirement_rule_and_rows(self):
        out = self.build_and_run(True, r"""
int main() {
  // the rule: floor, block, free, admit
  std::printf("v %d %d %d %d %d\n", restRuleVerdict(7000, 60000, 12288), restRuleVerdict(15999, 60000, 12288),
              restRuleVerdict(30000, 20479, 12288), restRuleVerdict(30000, 20480, 12288), restRuleVerdict(8192, 20480, 12288));
  RestGateRow rows[REST_ROWS]; memset(rows, 0, sizeof(rows));
  const uint8_t a = restRowFor(rows, "otgw", "otmonitor"), b = restRowFor(rows, "sat", "status"), c = restRowFor(rows, "otgw", "otmonitor");
  std::printf("r %u %u %u\n", a, b, c);
  for (int i = 0; i < 20; ++i) { char nm[8]; std::snprintf(nm, sizeof(nm), "e%d", i); restRowFor(rows, nm, "y"); }   // more endpoints than rows: the last row collects
  const uint8_t o = restRowFor(rows, "zzz", "zzz2");
  std::printf("o %u %s\n", o, rows[REST_ROWS - 1].name);
  // handler durations always; the Rmax and life sample only for requests that ran alone (taken at the slot release)
  for (int i = 1; i <= 10; ++i) { restRowRecordHandler(rows[0], 10u * i); if ((i % 2) == 0) restRowRecordSample(rows[0], 1000u * i, 100u * i); }
  std::printf("n %u %u max %u dmax %u life %u\n", rows[0].n, rows[0].rn, rows[0].rmaxMax, rows[0].durMax, rows[0].lifeMax);
  std::printf("size %zu\n", sizeof(rows));
  // knobs
  RestGateKnobs k;
  std::printf("k %d %d %d %d %d %d %d %d\n", restKnobSet(k, "restrule", "1"), restKnobSet(k, "restrule", "2"),
              restKnobSet(k, "TXCAP", "10"), restKnobSet(k, "txcap", "11"), restKnobSet(k, "restrmax", "4095"),
              restKnobSet(k, "restrmax", "20480"), restKnobSet(k, "restlog", "x"), restKnobSet(k, "unknown", "1"));
  std::printf("kv %u %u %u %u\n", k.rule, k.txcap, k.rmax, k.log);
  std::printf("nagle %d\n", restKnobSet(k, "wsnagle", "1"));
  std::printf("cut %u ", k.cut);
  std::printf("%d ", restKnobSet(k, "restcut", "20001")); std::printf("%u ", k.cut);
  std::printf("%d ", restKnobSet(k, "restcut", "20000")); std::printf("%u\n", k.cut);
  return 0;
}
""", "pre")
        lines = {ln.split()[0]: ln.split()[1:] for ln in out.splitlines()}
        # RGR_NONE 0, FLOOR 1, BLOCK 2, FREE 3. Under the requirement rule there is no 16000 B floor (architect 2026-11-26), so the
        # block test can answer BLOCK (below 8192 B).
        self.assertEqual(lines["v"], ["2", "0", "3", "0", "0"])
        self.assertEqual(lines["r"], ["0", "1", "0"])
        self.assertEqual(lines["o"][0], "7")
        self.assertEqual(lines["o"][1], "other")
        self.assertEqual(lines["n"][:2], ["10", "5"])          # 10 requests, 5 ran alone
        self.assertEqual(lines["n"][3], "10000")               # rmax max of the even i: 10 -> 10000
        self.assertEqual(lines["n"][4:], ["dmax", "100", "life", "1000"])   # the longest handler, and the longest life of the five samples
        self.assertEqual(lines["size"], ["224"])               # TASK-3755: counts and maxima only, no series per row
        self.assertEqual(lines["k"], ["1", "-1", "1", "-1", "-1", "1", "-1", "0"])
        self.assertEqual(lines["kv"], ["1", "10", "20480", "0"])
        self.assertEqual(lines["nagle"], ["0"], "the switch wsnagle is gone (TASK-3849, ADR-267 is Rejected)")
        self.assertEqual(lines["cut"], ["0", "-1", "0", "1", "20000"])       # TASK-3710: 0..20000, off by default


class Gate(unittest.TestCase):
    def grids(self):
        old_pre = run_grid(old_pieces(), True, False, tag="oldpre")
        old_prod = run_grid(old_pieces(), False, False, tag="oldprod")
        if old_pre is None:
            self.skipTest("no host C++ compiler")
        return old_pre, old_prod

    def test_restrule_0_answers_as_the_base(self):
        old_pre, _ = self.grids()
        self.assertGreater(len(old_pre), 100)
        new_pre = run_grid(new_pieces(), True, True, rule=0, tag="newpre")
        self.assertEqual(new_pre, old_pre, "prerelease with restrule = 0 must answer exactly as before ADR-300 (the A/B arm)")

    def test_requirement_rule_follows_the_spec(self):
        new_pre = run_grid(new_pieces(), True, True, rule=1, rmax=12288, tag="rule1")
        if new_pre is None:
            self.skipTest("no host C++ compiler")
        for ln in new_pre:
            mb, fh, inf, cap, fs, got = (int(x) for x in ln.split())
            if fs:
                want = 1
            elif inf == 0:
                want = 1   # nothing in flight: one request is always admitted (ADR-300)
            elif mb < 8192 or fh < 8192 + 12288:
                want = inf   # memory short: nothing new while these run
            else:
                want = cap
            self.assertEqual(got, want, ln)


class SharedWindow(unittest.TestCase):
    """The sample window of the REST gate uses the platform shim (platformHeapWindow*), like MQTTstuff.ino: it never opens a
    window while another one is open, and it never touches the IDF monitor directly (that hid the since-boot minimum)."""

    MAIN = r"""
static int g_starts = 0, g_stops = 0, g_samples = 0;
static bool g_winActive = false;
static uint32_t g_winMin = 5000, g_freeAtAdm = 30000, g_ms = 0;
static bool platformHeapWindowActive() { return g_winActive; }
static bool platformHeapWindowStart() { ++g_starts; g_winActive = true; return true; }
static uint32_t platformHeapWindowMin() { return g_winActive ? g_winMin : 0; }
static void platformHeapWindowStop() { if (!g_winActive) return; ++g_stops; g_winActive = false; }
static uint32_t millis() { return g_ms; }
static uint8_t webFileInFlight = 0;
static bool g_restMonitorOn = false, g_restAlone = false;
static uint32_t g_restAdmFree = 0, g_restAdmMs = 0;
static int8_t g_restPendingRow = -1;
static uint16_t g_restRmaxN1Last = 0;
static uint16_t restClamp16(uint32_t v) { return v > 65535 ? 65535 : (uint16_t)v; }
struct RowStub { int x; };
static RowStub g_rowTable[8];
static RowStub* g_restRows = g_rowTable;
static const int API_WORD_LEN = 32;
static int g_handled = 0;
static uint8_t restRowFor(RowStub* r, const char*, const char*) { r[3].x++; return 3; }        // a null table crashes here
static void restRowRecordHandler(RowStub& r, uint32_t) { r.x++; ++g_handled; }
static void restRowRecordSample(RowStub& r, uint32_t, uint32_t) { r.x++; ++g_samples; }
""" + "@@PIECES@@" + r"""
int main() {
  // other window open (MQTT burst): REST admits alone, but must not open, sample or stop
  g_winActive = true; restInFlight = 1; g_freeHeap = g_freeAtAdm;   // ADR-300: the admission free value comes from platformFreeHeap()
  restGateAdmitNote();
  std::printf("a own=%d alone=%d starts=%d\n", (int)g_restMonitorOn, (int)g_restAlone, g_starts);
  g_restPendingRow = 0; restInFlight = 0;
  restGateReleaseNote();
  std::printf("a samples=%d stops=%d still_active=%d\n", g_samples, g_stops, (int)g_winActive);
  // no window: REST opens its own, samples, closes it
  g_winActive = false; g_starts = g_stops = g_samples = 0; restInFlight = 1;
  restGateAdmitNote();
  std::printf("b own=%d alone=%d starts=%d\n", (int)g_restMonitorOn, (int)g_restAlone, g_starts);
  g_restPendingRow = 0; restInFlight = 0;
  restGateReleaseNote();
  std::printf("b samples=%d stops=%d still_active=%d rmax=%u\n", g_samples, g_stops, (int)g_winActive, (unsigned)g_restRmaxN1Last);
  // TASK-3755: before the first GET of debug/restgate there is no table; the last sample still counts, nothing is written
  const char words[5][API_WORD_LEN] = {"", "api", "v2", "sat", "status"};
  for (int table = 0; table < 2; table++) {
    g_restRows = table ? g_rowTable : nullptr; g_samples = g_handled = 0; g_restRmaxN1Last = 0; restInFlight = 1;
    restGateAdmitNote(); restGateDone(words, 5, 7); restInFlight = 0; restGateReleaseNote();
    std::printf("table=%d handled=%d samples=%d rmax=%u pending=%d\n", table, g_handled, g_samples, (unsigned)g_restRmaxN1Last, (int)g_restPendingRow);
  }
  return 0;
}
"""

    def test_no_direct_idf_monitor_calls(self):
        s = REST_INO.read_text(encoding="utf-8")
        self.assertNotIn("heap_caps_monitor_local_minimum_free_size", s)

    def test_admission_path_reads_the_heap_through_the_shim(self):
        # ADR-300: the free value the gate decides on and the one it logs at admission both come from platformFreeHeap(); no heap_caps_
        # call in restEffectiveInflightCap(), restGateAdmitNote() or restGateReleaseNote(). Other reads (the device-info snapshot, the
        # cbufprobe, which reads PSRAM that has no shim) stay as they are.
        s = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        for sig in ("static inline uint8_t restEffectiveInflightCap(", "static void restGateAdmitNote()\n{", "static void restGateReleaseNote()\n{"):
            self.assertNotIn("heap_caps_", cut(s, sig), sig.strip())

    def test_window_is_shared_with_other_users(self):
        s = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        # the signature includes the opening brace line: the forward declaration of restGateReleaseNote() must not match
        pieces = (cut(s, "static void restGateAdmitNote()\n{") + "\n" + cut(s, "static void restGateReleaseNote()\n{") + "\n" + cut(s, "static void restGateDone(") + "\n")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "win.cpp"
        cpp.write_text(STUBS + self.MAIN.replace("@@PIECES@@", pieces), encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp.name) / "win.exe")
        if exe is None:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        self.assertIn("a own=0 alone=0 starts=0", out)
        self.assertIn("a samples=0 stops=0 still_active=1", out)
        self.assertIn("b own=1 alone=1 starts=1", out)
        self.assertIn("b samples=1 stops=1 still_active=0 rmax=25000", out)
        self.assertIn("table=0 handled=0 samples=0 rmax=25000 pending=-1", out)
        self.assertIn("table=1 handled=1 samples=1 rmax=25000 pending=-1", out)

    def test_the_row_table_exists_only_after_the_first_get(self):
        # TASK-3755: only a bench reads this table. The GET makes it before the answer starts and copes without memory.
        s = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertRegex(s, r"static RestGateRow\*\s+g_restRows = nullptr;")
        self.assertEqual(len(re.findall(r"g_restRows\s*=\s*\(", s)), 1)
        get = cut(s, "static void handleDebugRestGate(")
        self.assertLess(get.index("if (!g_restRows) g_restRows = (RestGateRow*)calloc(REST_ROWS, sizeof(RestGateRow));"), get.index("restBeginStream("))
        self.assertLess(get.index("checkHttpAuth()"), get.index("calloc("))
        self.assertIn("for (uint8_t i = 0; g_restRows && i < REST_ROWS; i++)", get)


class Guard(unittest.TestCase):
    TOKENS = re.compile(r"restrule|restlog|restrmax|txcap|restgate|cbufprobe|restGate\w*|g_restKnobs|g_restRows|g_restRefused|"
                        r"RestGate\w*|webForcedCut\(size_t total\)|restRowFor|REST_ROWS|psramhold|PsramHold|[rR]estHold\w*|g_holdPsram|g_holdInt|REST_HOLD_\w*")   # TASK-3429 adds the hold route

    def guarded_violations(self, path):
        stack = []   # True when the region is the prerelease branch of an '#if defined(_VERSION_PRERELEASE)'
        bad = []
        for n, line in enumerate(path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"), 1):
            t = line.strip()
            if t.startswith("#if") or t.startswith("#ifdef") or t.startswith("#ifndef"):
                stack.append(t.startswith("#if defined(_VERSION_PRERELEASE)"))
            elif t.startswith("#else") or t.startswith("#elif"):
                if stack:
                    stack[-1] = False
            elif t.startswith("#endif"):
                if stack:
                    stack.pop()
            elif t.startswith('#include "restGateDiag.h"'):
                continue   # the header is empty in a stable build
            elif self.TOKENS.search(line) and not any(stack):
                code = line.split("//")[0]
                if self.TOKENS.search(code):
                    bad.append((path.name, n, t[:100]))
        return bad

    def test_every_new_symbol_is_inside_a_prerelease_region(self):
        bad = []
        for name in ("restAPI.ino", "OTGW-firmware.ino", "OTGW-firmware.h"):
            p = REST_INO if name == "restAPI.ino" else SRC / name
            bad += self.guarded_violations(p)
        self.assertEqual(bad, [], "TASK-3104 symbol outside _VERSION_PRERELEASE")

    def test_the_scan_catches_an_unguarded_symbol(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name) / "x.ino"
        p.write_text("\n".join(["#if defined(_VERSION_PRERELEASE)", "int a = restrule;", "#else", "int b = restrule;", "#endif",
                                "int c = txcap;", ""]), encoding="utf-8")
        bad = self.guarded_violations(p)
        self.assertEqual([n for _, n, _ in bad], [4, 6])


    def test_psramhold_route_outside_the_guard_is_caught(self):
        """TASK-3429 AC2: the real restAPI.ino has no psramhold line outside the prerelease region; a mutant that moves the route
        line behind the closing #endif is reported."""
        src = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        route = [l for l in src.split("\n") if 'PSTR("psramhold")' in l]
        self.assertEqual(len(route), 1, "exactly one psramhold route line expected")
        self.assertEqual([v for v in self.guarded_violations(REST_INO) if "psramhold" in v[2].lower() or "PsramHold" in v[2]], [])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        i = src.index(route[0])
        end = src.index("#endif", i)
        mutant = src[:i] + src[i + len(route[0]) + 1:end] + "#endif\n" + route[0] + "\n" + src[end + len("#endif\n"):]
        p = Path(tmp.name) / "restAPI.ino"
        p.write_text(mutant, encoding="utf-8")
        bad = self.guarded_violations(p)
        self.assertTrue(any("PsramHold" in t or "psramhold" in t for _, _, t in bad), bad)

if __name__ == "__main__":
    unittest.main()
