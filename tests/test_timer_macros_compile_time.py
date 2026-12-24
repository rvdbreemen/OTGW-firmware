#!/usr/bin/env python3
"""TASK-3787: the timer macros of safeTimers.h get their interval and type at compile time.

Every DECLARE_TIMER line of the firmware is run on the host twice: with getParam() as it is in safeTimers.h now, and with
the C function with variable arguments that it replaced. Start interval, start due time and type must be the same, and so must
every moment at which DUE() fires, before and after CHANGE_INTERVAL.
STUB: millis() is a counter that the test moves, random() returns its lower limit, the settings hold fixed test values.
Not covered here: whether the 8 B guards are gone from the image; that is read from the symbol table of the build.

Run: python tests/test_timer_macros_compile_time.py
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
OLD = r"""
#include <cstdarg>
uint32_t getParam(uint32_t i, ...)
{
  uint32_t parm = 0, p;
  va_list vl;
  va_start(vl,i);
  for (p=0; p<=i; p++) parm=va_arg(vl,uint32_t);
  va_end(vl);
  return parm;
}
"""
HEAD = r"""
#include <cstdint>
#include <cstdio>
typedef uint8_t byte;
static uint32_t g_ms = 5000;
static uint32_t millis() { return g_ms; }
static long random(long a, long) { return a; }
static struct { struct { long iInterval = 20; } sensors; struct { long iInterval = 60; } s0; struct { long iControlInterval = 30; } sat; } settings;
"""


# 60 looks at a third of the interval, with a late one of 2.5 intervals in the middle; prints every moment that fires.
WALK = r"""
#define WALK(t) printf("  fires"); for (int k = 0; k < 60; k++) { g_ms += (k == 30) ? t##_interval * 5 / 2 : t##_interval / 3 + 1; \
                if (DUE(t)) printf(" %u", (unsigned)g_ms); } printf("\n");
"""


def rd(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def declared():
    out = []
    for p in sorted(FW.glob("*.ino")):
        for m in re.finditer(r"^\s*(DECLARE_TIMER_(?:MS|SEC|MIN)\((\w+),[^;]*\);)", rd(p), re.M):
            out.append((m.group(1), m.group(2)))
    return out


class TimerMacros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header = rd(FW / "safeTimers.h")
        cls.lines = declared()
        cls.tmp = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_with(self, name, header, extra=""):
        src = "".join(rd(p) for p in [*sorted(FW.glob("*.ino")), *sorted(FW.glob("*.h"))])
        const = ""
        for c in ("DISCOVERY_INTERVAL_NORMAL", "WEATHER_POLL_DEFAULT_SEC"):
            const += "#define %s (%s)\n" % (c, re.search(r"(?:#define\s+" + c + r"\s+|\b" + c + r"\s*=\s*)([\w* ]+)", src).group(1))
        body = "".join('  { g_ms = 5000; %s printf("%s %%u %%u %%u\\n", (unsigned)%s_interval, (unsigned)%s_due, (unsigned)%s_type);'
                       ' WALK(%s) CHANGE_INTERVAL_SEC(%s, 7, SKIP_MISSED_TICKS_WITH_SYNC); WALK(%s) CHANGE_INTERVAL_MS(%s, 250); WALK(%s) }\n'
                       % (line, t, t, t, t, t, t, t, t, t) for line, t in self.lines)
        d = Path(self.tmp.name) / name
        d.mkdir()
        (d / "t.cpp").write_text(HEAD + const + header + WALK + extra + "\nint main() {\n" + body + "}\n", encoding="utf-8")
        exe = hostcc.compile_cpp(d / "t.cpp", d / "t.exe", (), ["/utf-8"])
        if exe is None:
            self.skipTest("no host C++ compiler found")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()

    def test_every_timer_starts_with_the_same_values(self):
        a = self.header.index("template <typename... Args>")
        b = self.header.index("} // getParam()", a) + len("} // getParam()")
        now = self.run_with("now", self.header)
        old = self.run_with("old", self.header[:a] + OLD + self.header[b:])
        self.assertGreater(len(now), 4 * 40)                  # per timer the start values and three walks
        self.assertGreater(min(len(line.split()) for line in now if line.startswith("  fires")), 5)
        self.assertEqual(now, old)
        self.assertIn("timer5min 300000 335000 1", now)       # the 30 s jitter is still added
        self.assertIn("timerSATControl 30000 35000 1", now)   # an interval from a setting is still read at run time

    def test_the_values_are_known_at_compile_time(self):
        extra = ("\nstatic_assert(getParam(0, 30, SKIP_MISSED_TICKS_WITH_SYNC, 0) == 30, \"interval\");"
                 "\nstatic_assert(getParam(1, 30, SKIP_MISSED_TICKS_WITH_SYNC, 0) == 2, \"type\");"
                 "\nstatic_assert(getParam(3, 5, 1, 30000, 60000, 0, 0, 0) == 60000, \"jitter\");"
                 "\nstatic_assert(getParam(3, 5, 0, 0, 0) == 0, \"padding\");\n")
        self.assertTrue(self.run_with("ct", self.header, extra))


if __name__ == "__main__":
    unittest.main(verbosity=1)
