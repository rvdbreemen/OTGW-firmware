#!/usr/bin/env python3
"""TASK-3405: a settings POST that lands while the deferred flush writes settings.ini must not be lost.

Field and bench observation (bench-tester, unit .63, n=3 of 3 with two harmless booleans): POST setting A, POST
setting B 2.07 to 2.14 s later (the flush of A starts about 2.03 s after A, so B lands in the flush window), GET
/ReBoot 5 s after B: after the boot A is kept and B is lost. The reading of the code (architect): flushSettings()
cleared settingsDirty only AFTER writeSettings() returned, so a mark set by an async_tcp POST during the 30 to
80 ms write was wiped, and the service-restart bits had the same shape (pendingSideEffects = 0 after the restarts,
and updateSetting's no-op path restored a snapshot over another task's bits).

What this test compiles: REAL code cut out of src/OTGW-firmware/settingStuff.ino with brace matching:
  - the side-effect defines, settingsDirty, pendingSideEffects and the settings-file guard,
  - settingsMarkClean(), settingsMarkDirty() and flushSettings(),
  - the first lines of updateSetting() (the no-op capture and the side-effect snapshot or mask) and its tail
    (the side-effect check, the no-op skip, the dirty mark and the debounce timer).
What it models instead: writeSettings() is a recording stub whose hook runs after the file content was taken
(the late POST); the start*() service restarts are recording stubs; the cascade of updateSetting() between its first
lines and its tail is one statement (settings.v = new value). So the test proves the real flush and the real tail
of updateSetting, not the real 600-line cascade; the bench pair (same recipe on the old and on the fix binary)
closes that gap.

Cases (printed by the harness, asserted below):
  S1  late POST during the write: after the second flush the file holds B and both service restarts ran
  S2  a failed write keeps the settings dirty and the next flush writes them
  S3  a side-effect bit set while the service restarts run is applied by the next flush
  S4  an update that changes nothing leaves a bit another task set in the meantime
  S5  a real change marks dirty and carries its own bit
  S6  task A runs an update that changes nothing between task L's change and L's no-op compare: L's change is kept
  S7  the real settingsFingerprint(): every single-byte change, every sign-bit pair and random multi-word changes differ

Second class (source gate): no REST handler writes settings.ini itself (restAPI.ino:1351 and :1368 did, on
async_tcp, next to the loop-task flush: shared /settings.tmp and shared cMsg scratch), and the number of
writeSettings() call sites per file equals the table in the TASK-3405 notes, so a new direct call goes red until
it is classified.

Run: python tests/test_settings_flush_race.py
Run against older sources with OTGW_SRC_DIR=<dir holding settingStuff.ino and the other .ino files>.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
sys.path.insert(0, str(TESTS))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))

PRELUDE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <cctype>
#include <atomic>
#include <functional>
#define F(x) x
#define PSTR(x) x
#define DebugTln(...) do {} while (0)
#define DebugTf(...) do {} while (0)
#define Debugln(...) do {} while (0)
#define HAS_REMOTE_TELEMETRY 0
static int strncasecmp_P(const char* a, const char* b, size_t n) {
  for (size_t i = 0; i < n; i++) {
    int d = tolower((unsigned char)a[i]) - tolower((unsigned char)b[i]);
    if (d || !a[i]) return d;
  }
  return 0;
}
struct { int v = 0; struct { bool bEnable = true; } mqtt; struct { float fLat = 0, fLon = 0; } location; char sHostname[8] = "gw"; } settings;
static void locationChangedApply(float, float, bool) {}   // TASK-3341: the location hook is not what this test is about
static int nMdns, nMqtt, nNtp, nStream, nTelnet, nWrites, fileV, timerArms, satRearm;
static bool failWrite = false;
// TASK-4019: the cut code looks for settings.ini only while it was not read; here it always was. the real one: test_read_settings_no_filesystem_4019.py
#define SETTINGS_FILE "/settings.ini"
static struct { bool exists(const char*) { return true; } } LittleFS;
static void noteUploadedBoardMode() {}
static std::function<void()> hookInWrite, hookInMqtt, betweenHook, afterChangeHook;
#define RESTART_TIMER(t) (timerArms++)
static void satEchoRearm() { satRearm++; }
static void startMDNS(const char*) { nMdns++; }
static void startLLMNR(const char*) {}
static void startNTP() { nNtp++; }
static void applyLegacyPort25238Setting() { nStream++; }
static void startTelnet() { nTelnet++; }
static void startMQTT() {
  nMqtt++;
  if (hookInMqtt) { auto h = hookInMqtt; hookInMqtt = nullptr; h(); }
}
static bool writeSettings(bool) {
  nWrites++;
  if (failWrite) return false;
  fileV = settings.v;                      // the file content is taken here ...
  if (hookInWrite) { auto h = hookInWrite; hookInWrite = nullptr; h(); }   // ... a POST lands after it
  return true;
}
"""

MAIN = r"""
static void postSetting(const char* field, int newV) {
@UPDATE_PRELUDE@
  if (betweenHook) { auto h = betweenHook; betweenHook = nullptr; h(); }   // another task acts in this window
  settings.v = newV;
  if (afterChangeHook) { auto h = afterChangeHook; afterChangeHook = nullptr; h(); }   // ... or in this one
@UPDATE_TAIL@
}
static void reset() {
  settingsMarkClean();
  nMdns = nMqtt = nNtp = nStream = nTelnet = nWrites = fileV = timerArms = satRearm = 0;
  failWrite = false;
  hookInWrite = nullptr; hookInMqtt = nullptr; betweenHook = nullptr; afterChangeHook = nullptr;
  settings.v = 0;
}
int main() {
  // S1: POST A, flush starts, POST B lands inside the write, flush again
  reset();
  postSetting("mqttbroker", 1);
  hookInWrite = [] { postSetting("mqttbroker", 2); };
  flushSettings();
  const int s1_file1 = fileV, s1_dirty1 = (int)settingsDirty;
  flushSettings();
  printf("S1 file_after_flush1=%d dirty_after_flush1=%d file_after_flush2=%d writes=%d mqtt_restarts=%d\n",
         s1_file1, s1_dirty1, fileV, nWrites, nMqtt);

  // S2: a failed write keeps the settings dirty; the next flush writes them
  reset();
  postSetting("mqttbroker", 1);
  failWrite = true;
  flushSettings();
  const int s2_dirty = (int)settingsDirty;
  failWrite = false;
  flushSettings();
  printf("S2 dirty_after_fail=%d file_after_retry=%d writes=%d dirty_end=%d\n", s2_dirty, fileV, nWrites, (int)settingsDirty);

  // S3: a POST that lands while the service restarts run
  reset();
  postSetting("mqttbroker", 1);
  hookInMqtt = [] { postSetting("mqttbroker", 3); };
  flushSettings();
  flushSettings();
  printf("S3 mqtt_restarts=%d file=%d dirty_end=%d\n", nMqtt, fileV, (int)settingsDirty);

  // S4: an update that changes nothing, while another task sets a bit
  reset();
  betweenHook = [] { pendingSideEffects |= SIDE_EFFECT_NTP; };
  postSetting("mqttbroker", settings.v);
  printf("S4 ntp_bit_kept=%d mqtt_bit=%d dirty=%d timer_arms=%d\n",
         (int)((pendingSideEffects & SIDE_EFFECT_NTP) != 0), (int)((pendingSideEffects & SIDE_EFFECT_MQTT) != 0),
         (int)settingsDirty, timerArms);

  // S5: a real change marks dirty, carries its own bit and arms the timer; a non-MQTT key carries no MQTT bit
  reset();
  postSetting("mqttbroker", 5);
  const int s5_dirty = (int)settingsDirty, s5_bits = (int)pendingSideEffects, s5_arms = timerArms;
  reset();
  postSetting("other", 5);
  printf("S5 dirty=%d bits=%d timer_arms=%d other_dirty=%d other_bits=%d\n", s5_dirty, s5_bits, s5_arms,
         (int)settingsDirty, (int)pendingSideEffects);

  // S6: task L makes a real change; task A (REST, higher priority) runs an update that changes nothing before L compares
  reset();
  afterChangeHook = [] { postSetting("other", settings.v); };
  postSetting("other", 7);
  printf("S6 dirty=%d bits=%d timer_arms=%d value=%d\n", (int)settingsDirty, (int)pendingSideEffects, timerArms, settings.v);

  // S7: the real fingerprint over a buffer of the size of the settings struct (2460 B) plus 3 bytes, so the byte tail runs
  {
    enum { N = 2463 };
    static unsigned char buf[N], w[N];
    uint32_t seed = 12345u;
    auto rnd = [&seed]() { seed = seed * 1664525u + 1013904223u; return seed >> 8; };
    for (int i = 0; i < N; i++) buf[i] = (unsigned char)rnd();
    const uint64_t base = settingsFingerprint(buf, N);
    memcpy(w, buf, N);
    const bool equal_ok = settingsFingerprint(w, N) == base;
    int byte_misses = 0, tail_misses = 0;
    for (int i = 0; i < N; i++)                 // every bit of every byte, one at a time
      for (int b = 0; b < 8; b++) {
        memcpy(w, buf, N); w[i] ^= (unsigned char)(1u << b);
        if (settingsFingerprint(w, N) == base) { byte_misses++; if (i >= 2460) tail_misses++; }
      }
    int pair31_misses = 0, quad31_misses = 0;
    const int words = N / 4;                    // bit 31 (little endian: bit 7 of byte 3) in two or in four words
    for (int i = 0; i + 1 < words; i++) {
      memcpy(w, buf, N); w[4 * i + 3] ^= 0x80; w[4 * (i + 1) + 3] ^= 0x80;
      if (settingsFingerprint(w, N) == base) pair31_misses++;
    }
    for (int k = 0; k < 400; k++) {
      int a = (int)(rnd() % words), b2 = (int)(rnd() % words);
      if (a == b2) continue;
      memcpy(w, buf, N); w[4 * a + 3] ^= 0x80; w[4 * b2 + 3] ^= 0x80;
      if (settingsFingerprint(w, N) == base) pair31_misses++;
    }
    for (int k = 0; k < 400; k++) {
      int idx[4] = {(int)(rnd() % words), (int)(rnd() % words), (int)(rnd() % words), (int)(rnd() % words)};
      bool distinct = idx[0] != idx[1] && idx[0] != idx[2] && idx[0] != idx[3] && idx[1] != idx[2] && idx[1] != idx[3] && idx[2] != idx[3];
      if (!distinct) continue;
      memcpy(w, buf, N);
      for (int j = 0; j < 4; j++) w[4 * idx[j] + 3] ^= 0x80;
      if (settingsFingerprint(w, N) == base) quad31_misses++;
    }
    int random_misses = 0;                      // 2 to 6 random words replaced by random values
    for (int k = 0; k < 20000; k++) {
      memcpy(w, buf, N);
      const int n = 2 + (int)(rnd() % 5);
      for (int j = 0; j < n; j++) { uint32_t v = rnd(); memcpy(w + 4 * (rnd() % words), &v, 4); }
      if (memcmp(w, buf, N) != 0 && settingsFingerprint(w, N) == base) random_misses++;
    }
    printf("S7 equal_ok=%d byte_misses=%d tail_misses=%d pair31_misses=%d quad31_misses=%d random_misses=%d\n",
           (int)equal_ok, byte_misses, tail_misses, pair31_misses, quad31_misses, random_misses);
  }
  return 0;
}
"""


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def span_braced(src, signature):
    """(start, end) of the function whose head starts with signature, end just after its closing brace."""
    at = src.find(signature)
    if at < 0:
        raise AssertionError(signature + " not found")
    start = src.find("{", at)
    depth = 0
    for i in range(start, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return at, i + 1
    raise AssertionError("unbalanced braces in " + signature)


def build_source(mutations=()):
    s = read("settingStuff.ino")
    for old, new in mutations:
        if s.count(old) != 1:
            raise AssertionError("mutation anchor not found exactly once: " + old[:60])
        s = s.replace(old, new)
    a = s.index("#define SIDE_EFFECT_MQTT")
    b = s.index("static bool isHttpPasswordPlaceholder")
    seg1 = s[a:b]                                              # defines, atomics, settings-file guard
    f0, f1 = span_braced(s, "void flushSettings()")
    seg2 = s[s.index("void settingsMarkClean()"):f1]          # settingsMarkClean, settingsMarkDirty, flushSettings

    u = s.index("void updateSetting(")
    pm = re.compile(r"  [^\n]*settingsFp[^\n]*settingsFingerprint\(&settings, sizeof\(settings\)\);\n(?:[^\n]*\n)*?[^\n]*uint8_t sideEffects[^\n]*\n").search(s, u)   # TASK-3341: two location lines sit between the fingerprint and sideEffects
    if not pm:
        raise AssertionError("the no-op fingerprint lines of updateSetting() not found")
    prelude = pm.group(0)
    t0 = s.index("  // Side-effect checks", u)
    t1 = s.index("} // updateSetting()", t0)
    tail = s[t0:t1]
    main = MAIN.replace("@UPDATE_PRELUDE@", prelude).replace("@UPDATE_TAIL@", tail)
    g0, g1 = span_braced(s, "static uint64_t settingsFingerprint(")
    fp = s[g0:g1] + "\n"                                       # the real fingerprint function, cut out as it is
    if "platformSettingsNoop" in prelude + tail:
        raise AssertionError("updateSetting() still uses the shared platformSettingsNoop*() snapshot")
    return PRELUDE + fp + seg1 + "\n" + seg2 + "\n" + main


def run_harness(mutations=()):
    d = Path(tempfile.mkdtemp(prefix="flushrace_"))
    cpp = d / "flush_race.cpp"
    cpp.write_text(build_source(mutations), encoding="utf-8")
    exe = compile_cpp(cpp, d / "flush_race.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
    if out.returncode:
        raise AssertionError("harness exit %d: %s" % (out.returncode, out.stderr[-500:]))
    res = {}
    for line in out.stdout.splitlines():
        name, *pairs = line.split()
        res[name] = {k: int(v) for k, v in (p.split("=") for p in pairs)}
    return res


class FlushRace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run_harness()

    def test_1_late_post_during_the_write_is_flushed_next(self):
        r = self.r["S1"]
        self.assertEqual(r["file_after_flush1"], 1, "the first flush writes what was set before it started")
        self.assertEqual(r["dirty_after_flush1"], 1,
                         "the POST that landed during the write must leave the settings dirty (cleared after the write wipes it)")
        self.assertEqual(r["file_after_flush2"], 2, "the next flush must write the late POST")
        self.assertEqual(r["writes"], 2)

    def test_2_late_post_gets_its_service_restart(self):
        self.assertEqual(self.r["S1"]["mqtt_restarts"], 2, "one restart per flush that carried an MQTT change")

    def test_3_failed_write_stays_dirty_and_is_retried(self):
        r = self.r["S2"]
        self.assertEqual(r["dirty_after_fail"], 1)
        self.assertEqual(r["file_after_retry"], 1)
        self.assertEqual(r["writes"], 2)
        self.assertEqual(r["dirty_end"], 0)

    def test_4_bit_set_while_the_restarts_run_is_applied_by_the_next_flush(self):
        r = self.r["S3"]
        self.assertEqual(r["mqtt_restarts"], 2, "the bit set during the restarts is wiped by the store of 0 after them")
        self.assertEqual(r["file"], 3)
        self.assertEqual(r["dirty_end"], 0)

    def test_5_update_without_change_keeps_another_tasks_bit(self):
        r = self.r["S4"]
        self.assertEqual(r["ntp_bit_kept"], 1, "the no-op path restored a snapshot over the bit another task set")
        self.assertEqual(r["mqtt_bit"], 0, "a no-op update publishes no bit of its own")
        self.assertEqual(r["dirty"], 0)
        self.assertEqual(r["timer_arms"], 0)

    def test_6_real_change_marks_dirty_with_its_own_bit(self):
        r = self.r["S5"]
        self.assertEqual((r["dirty"], r["bits"], r["timer_arms"]), (1, 1, 1))
        self.assertEqual((r["other_dirty"], r["other_bits"]), (1, 0))


class SharedSnapshot(unittest.TestCase):
    """S6: the no-op snapshot of updateSetting() must not be shared between tasks (architect review of TASK-3405)."""

    @classmethod
    def setUpClass(cls):
        cls.r = run_harness()

    def test_a_no_op_update_of_another_task_does_not_swallow_a_real_change(self):
        r = self.r["S6"]
        self.assertEqual(r["value"], 7)
        self.assertEqual(r["dirty"], 1, "task L's real change was classed as a no-op against the snapshot task A left: "
                                        "it lives in RAM only and is gone after a power cut")
        self.assertEqual(r["timer_arms"], 1)


class Fingerprint(unittest.TestCase):
    """S7: what the no-op check of updateSetting() guarantees (architect review of TASK-3405)."""

    @classmethod
    def setUpClass(cls):
        cls.r = run_harness()["S7"]

    def test_equal_content_gives_an_equal_value(self):
        self.assertEqual(self.r["equal_ok"], 1)

    def test_every_single_bit_change_is_detected_also_in_the_byte_tail(self):
        self.assertEqual(self.r["byte_misses"], 0)
        self.assertEqual(self.r["tail_misses"], 0)

    def test_sign_bit_flips_in_several_words_do_not_cancel(self):
        self.assertEqual(self.r["pair31_misses"], 0, "two words with bit 31 flipped gave the value of the original")
        self.assertEqual(self.r["quad31_misses"], 0)

    def test_random_multi_word_changes_do_not_collide(self):
        self.assertEqual(self.r["random_misses"], 0)


# Mutants of the fix: each one puts one old defect back and must turn a named case red, so the cases above guard what
# they claim to guard. (anchor text in settingStuff.ino, replacement, case that must go wrong)
MUTANTS = [
    ("M1 clear the dirty flag after the write again",
     [("  if (!settingsDirty.exchange(false)) return;\n", "  if (!settingsDirty) return;\n"),
      ("  if (!writeSettings(false)) {\n    settingsDirty = true;\n",
       "  if (writeSettings(false)) {\n    settingsDirty = false;\n  } else {\n")],
     lambda r: r["S1"]["dirty_after_flush1"] == 0 and r["S1"]["file_after_flush2"] == 1),
    ("M2 store 0 over the side-effect bits after the restarts again",
     [("  const uint8_t sideEffects = pendingSideEffects.exchange(0);\n", "  const uint8_t sideEffects = pendingSideEffects;\n"),
      ("startTelnet();   // starts or stops port 23 per settings.bTelnetEnabled (TASK-1644)\n  }\n}\n",
       "startTelnet();   // starts or stops port 23 per settings.bTelnetEnabled (TASK-1644)\n  }\n  pendingSideEffects = 0;\n}\n")],
     lambda r: r["S3"]["mqtt_restarts"] == 1),
    ("M3 the no-op path wipes the bits again",
     [("    DebugTf(PSTR(\"[Settings] no-op skip", "    pendingSideEffects = 0;\n    DebugTf(PSTR(\"[Settings] no-op skip")],
     lambda r: r["S4"]["ntp_bit_kept"] == 0),
    ("M4 a no-op update publishes its bit before the check",
     [("== 0)   sideEffects |= SIDE_EFFECT_MQTT;", "== 0)   pendingSideEffects |= SIDE_EFFECT_MQTT;")],
     lambda r: r["S4"]["mqtt_bit"] == 1),
    ("M5 the fingerprint skips the bytes after the last whole word",
     [("  for (; i < len; i++) {\n", "  for (; i < 0; i++) {\n")],
     lambda r: r["S7"]["tail_misses"] > 0),
    ("M6 updateSetting() keeps its fingerprint in a static shared by every task again",
     [("  const uint64_t settingsFp = settingsFingerprint(&settings, sizeof(settings));\n",
       "  static uint64_t settingsFp; settingsFp = settingsFingerprint(&settings, sizeof(settings));\n")],
     lambda r: r["S6"]["dirty"] == 0),
    ("M7 the downward fold is gone from the word loop (xor-multiply only)",
     [("    h1 = (h1 ^ w) * 16777619u;     h1 ^= h1 >> 16;\n    h2 = (h2 + w) * 0x85EBCA6Bu;   h2 ^= h2 >> 13;\n",
       "    h1 = (h1 ^ w) * 16777619u;\n    h2 = (h2 + w) * 0x85EBCA6Bu;\n")],
     lambda r: r["S7"]["pair31_misses"] > 0),
]


class MutantsGoRed(unittest.TestCase):
    def test_each_old_defect_is_caught(self):
        for name, mutation, went_wrong in MUTANTS:
            with self.subTest(name):
                self.assertTrue(went_wrong(run_harness(mutation)), name + ": the harness did not show the defect")


# writeSettings() call sites per file (TASK-3405 caller table, part 2, section C). A change in this table needs the
# new site classified by task first: the loop task is serial with the flush, async_tcp is not.
WRITE_SITES = {
    "MQTTstuff.ino": 2,                      # topology and thermostat-duplicate cleanup, loop task
    "OTDirect.ino": 2,                       # handleOTDirectCommand, loop task (ADR-242)
    "OTGW-Core.ino": 1,                      # processOT banner path, loop task
    "OTGW-firmware.ino": 4,                  # setup(), before the web server starts (TASK-3524: + 2 in the boardmode 4 branch)
    "OTGW-ModUpdateServer-esp32.h": 1,       # OTA restore on async_tcp, guarded by bESPactive (see the notes)
    "SATcontrol.ino": 1,                     # satOnBoilerDetected, loop task
    "settingStuff.ino": 3,                   # the flush, applyLegacyPinDefaults (setup), readSettings (file missing)
}
CALL = re.compile(r"(?<![A-Za-z0-9_])writeSettings\s*\(\s*(false|true|show)\s*\)")


_TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)


def strip_comments(text):
    """One left-to-right pass, so a // comment that mentions /* or a string that holds // is read the way the compiler does."""
    return _TOKEN.sub(lambda m: m.group(0) if m.group(0)[0] in "\"'" else " ", text)


class WriteSiteGate(unittest.TestCase):
    def sites(self):
        out = {}
        for p in sorted(list(SRC.glob("*.ino")) + list(SRC.glob("*.h")) + list(SRC.glob("*.cpp"))):
            n = len(CALL.findall(strip_comments(p.read_text(encoding="utf-8", errors="replace"))))
            if n:
                out[p.name] = n
        return out

    def test_no_rest_handler_writes_settings_ini_itself(self):
        s = self.sites()
        self.assertNotIn("restAPI.ino", s, "restAPI.ino runs on async_tcp: use updateSetting(), the 2 s flush persists it")
        self.assertNotIn("SATble.ino", s)

    def test_write_sites_match_the_caller_table(self):
        self.assertEqual(self.sites(), WRITE_SITES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
