#!/usr/bin/env python3
"""TASK-4056: a filesystem that mounts late in the boot does not cost the DHW water total.

setup() reads the total from /dhw_water.json. Without a filesystem at that moment the total started at 0, and when a
later step of the same boot mounted the filesystem, the next save wrote that low value over the file. Home Assistant
then also saw a meter that had started again. Now the file is read at the first chance after the mount, the litres
counted in the meantime are added, and until then nothing is written and nothing is published.

The test compiles the whole REAL dhwWaterMeter.ino and the real publishDHWWaterMeter() and sendDHWWaterTotal() of
MQTTstuff.ino against a small LittleFS in memory, and runs a list of steps. The minute step does what
doTaskEvery60s() does, in the same order: publish, then save (test_the_minute_task_... reads that order).

NOT covered: a real late mount; it was found by reading the code and was never seen on a unit. Not solved: a file that is
there but does not open (no memory) counts as no file, as before; exists() of the core opens the file too, so it cannot tell.

OTGW_FW_DIR points at another src/OTGW-firmware (old-vs-fix).
Run: python tests/test_dhw_water_total_late_mount_4056.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR", Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"))


def read(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def function(src, head):
    return re.search(r"^%s\n\{\n.*?^\}\n" % re.escape(head), src, re.M | re.S).group(0)


STUBS = r"""
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using std::isnan;
#define PROGMEM
#define F(s) (s)
#define PSTR(s) (s)
#define FPSTR(s) (s)
#define snprintf_P snprintf
#define strstr_P strstr
#define strlen_P strlen
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)

// LittleFS with one file. Without a mount every call fails, as in the Arduino core (vfs_api.cpp).
static bool mounted = false, there = false, flashing = false;
static std::string content;
static bool LittleFSmounted = false;
struct File {
  bool ok = false;
  explicit operator bool() const { return ok; }
  size_t print(const char *s) { content += s; return strlen(s); }
  size_t readBytes(char *b, size_t n) { const size_t k = content.size() < n ? content.size() : n; memcpy(b, content.data(), k); return k; }
  void close() {}
};
struct {
  File open(const char *, const char *mode) {
    File f;
    if (!mounted || (mode[0] == 'r' && !there)) return f;
    if (mode[0] == 'w') { there = true; content.clear(); }
    f.ok = true;
    return f;
  }
  bool exists(const char *p) { return (bool)open(p, "r"); }   // the core opens the file too
} LittleFS;
static bool isFlashing() { return flashing; }

static uint32_t now = 1000;
static uint32_t millis() { return now; }
struct { struct { bool bEnable = true; } mqtt; } settings;
static const int OTGWdhwmeterid = 241;
static bool getMQTTConfigDone(int) { return true; }
static void setMQTTConfigPending(int) {}
static void sendMQTTData(const char *, const char *v, bool) { printf("PUB %s\n", v); }
"""

MAIN = r"""
int main(int argc, char **argv) {
  for (int i = 1; i < argc; i++) {
    const std::string s = argv[i];
    const size_t e = s.find('=');
    const std::string k = s.substr(0, e);
    const double v = e == std::string::npos ? 0 : atof(s.c_str() + e + 1);
    if (k == "file") { there = true; content = s.substr(e + 1); }
    else if (k == "mount") mounted = LittleFSmounted = v != 0;
    else if (k == "flash") { flashing = v != 0; mounted = !flashing; }   // an upload unmounts and leaves LittleFSmounted set
    else if (k == "boot") loadDHWWaterMeter();
    else if (k == "litres") {   // drawn at 10 L/min, one reading every 6 s
      updateDHWWaterMeter(0.0f, now);
      for (int n = 0; n < (int)v; n++) { now += 6000; updateDHWWaterMeter(10.0f, now); }
    }
    else if (k == "minute") { now += 60000; publishDHWWaterMeter(); saveDHWWaterMeterIfDue(now); }
    else if (k == "reset") { queueDHWWaterMeterReset(); handlePendingDHWWaterMeterReset(); }
    else if (k == "loop") handlePendingDHWWaterMeterReset();
    else if (k == "restart") flushDHWWaterMeter();
    else return 3;
  }
  printf("FILE %s\n", there ? content.c_str() : "none");
  return 0;
}
"""

OLD = 'file={"litres":1234.500}'


class LateMount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mqtt = read("MQTTstuff.ino")
        declared = re.findall(r"^(?:void|bool) \w*(?:DHWWater|dhwWater)\w*\([^;\n]*\);", read("OTGW-firmware.h"), re.M)
        program = STUBS + "\n".join(declared) + "\n" + read("dhwWaterMeter.ino") + function(mqtt, "void sendDHWWaterTotal()") + \
            function(mqtt, "void publishDHWWaterMeter()") + MAIN
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "water.cpp"
        cpp.write_text(program, encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "water.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def steps(self, *steps):
        out = subprocess.run([str(self.exe), *steps], capture_output=True, text=True, check=True).stdout.splitlines()
        return [line[4:] for line in out if line.startswith("PUB ")], out[-1][5:]

    def test_a_normal_boot_goes_on_from_the_file(self):
        self.assertEqual(self.steps(OLD, "mount=1", "boot", "litres=20", "minute"), (["1254.5"], '{"litres":1254.500}'))

    def test_a_new_unit_starts_at_zero(self):
        self.assertEqual(self.steps("mount=1", "boot", "litres=20", "minute"), (["20.0"], '{"litres":20.000}'))
        self.assertEqual(self.steps("boot", "mount=1", "litres=20", "minute", "minute")[1], '{"litres":20.000}')

    def test_a_late_mount_keeps_the_total_and_adds_the_litres_of_this_boot(self):
        published, file = self.steps(OLD, "boot", "litres=20", "minute", "mount=1", "minute", "minute")
        self.assertEqual(file, '{"litres":1254.500}')
        self.assertEqual(published[-1], "1254.5")

    def test_home_assistant_never_sees_the_low_value(self):
        # total_increasing: a low value and then the whole total would count the total as new use
        published, _ = self.steps(OLD, "boot", "litres=20", "minute", "minute", "mount=1", "minute", "minute", "minute")
        self.assertEqual(set(published), {"1254.5"})

    def test_a_restart_right_after_a_late_mount_keeps_the_total(self):
        self.assertEqual(self.steps(OLD, "boot", "litres=20", "mount=1", "restart")[1], '{"litres":1254.500}')
        self.assertEqual(self.steps(OLD, "boot", "mount=1", "restart")[1], '{"litres":1234.500}')

    def test_a_reset_after_a_late_mount_also_clears_the_file(self):
        self.assertEqual(self.steps(OLD, "boot", "mount=1", "reset"), (["0.0"], '{"litres":0.000}'))
        self.assertEqual(self.steps(OLD, "boot", "reset", "mount=1", "loop"), (["0.0"], '{"litres":0.000}'))

    def test_an_upload_that_runs_does_not_count_as_a_missing_file(self):
        steps = (OLD, "boot", "litres=20", "mount=1", "flash=1", "minute", "restart", "flash=0", "minute", "minute")
        self.assertEqual(self.steps(*steps), (["1254.5"], '{"litres":1254.500}'))

    def test_the_total_is_read_once(self):
        steps = (OLD, "boot", "mount=1", "minute", "litres=20", "minute", "minute", "restart")
        self.assertEqual(self.steps(*steps)[1], '{"litres":1254.500}')

    def test_the_minute_task_publishes_before_it_saves(self):
        self.assertRegex(read("OTGW-firmware.ino"), r"\n  publishDHWWaterMeter\(\);\n  saveDHWWaterMeterIfDue\(millis\(\)\);\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
