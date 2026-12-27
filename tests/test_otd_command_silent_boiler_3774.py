#!/usr/bin/env python3
"""TASK-3774 (ADR-242, ADR-378): a REST command and a saved mode run while the boiler gives no answer at all.

Both wait for a moment without a frame in flight. A missing answer takes 1000 ms, and the gap between two frames is 1000 ms as well, so the next
frame may start in the very pass in which the timeout is seen. When loopOTDirect() looks for waiting commands only at the start of a pass and a pass
takes 10 ms or more, a frame is in flight at every start: the command waits as long as the boiler is silent.

REAL code: everything tests/test_otd_late_thermostat_1728.py cuts, with loopOTDirect() and scheduleMasterRequest(), and the interval of the schedule timer
from the source. STUBBED: otdCmdTextDrain() only notes when it is called (the ring itself: tests/test_otd_loop_task_commands.py). FAKE: time, the length
of a pass, a boiler that never answers. Not covered: the real length of a pass on a unit (bench).

Old-vs-fix: OTGW_OTD_INO=<older OTDirect.ino>. Run: python tests/test_otd_command_silent_boiler_3774.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_gateway_alt_slots as alt  # noqa: E402
import test_otd_late_thermostat_1728 as late  # noqa: E402

MAIN = r"""
static void otdCmdTextDrain() { if (otMasterRequestActive) g_inFlight++; g_waiting = false; }
// argv: <ms per pass> <command | mode>. 20 times: something starts to wait at another moment, how long until it runs?
int main(int, char** argv) {
  const uint32_t pass = (uint32_t)atoi(argv[1]); const bool mode = argv[2][0] == 'm';
  stream(); g_now = 1000; settings.otd.iMode = OTD_MODE_MASTER; otCurrentMode = OTD_MODE_MASTER; otMaster.open = true;
  for (uint32_t end = g_now + 20000; g_now < end; ) { delay(pass); loopOTDirect(); }
  uint32_t worst = 0; const size_t n0 = otMaster.sent.size(); const uint32_t t0 = g_now;
  for (int k = 0; k < 20; k++) {
    for (uint32_t end = g_now + 137 * k; g_now < end; ) { delay(pass); loopOTDirect(); }
    const uint32_t at = g_now;
    if (mode) { settings.otd.iMode = k % 2 ? OTD_MODE_MASTER : OTD_MODE_GATEWAY; otdModeSettingPending = true; } else g_waiting = true;
    while ((mode ? otdModeSettingPending : g_waiting) && g_now - at < 30000) { delay(pass); loopOTDirect(); }
    if (g_now - at > worst) worst = g_now - at;
  }
  printf("worst=%u inflight=%d frames=%d seconds=%u\n", (unsigned)worst, g_inFlight, (int)(otMaster.sent.size() - n0), (unsigned)((g_now - t0) / 1000));
  return 0;
}
"""


def source():
    text = "static void controlBump() {}\n" + late.source(alt.OTD_INO)
    text = late.swap(text, "static void otdCmdTextDrain() {}",
                     "static bool g_waiting = false; static int g_inFlight = 0;\nstatic void otdCmdTextDrain();")
    return text[:text.index("\nint main(")] + MAIN


class SilentBoiler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "t.cpp"
        cpp.write_text(source(), encoding="utf-8-sig")
        cls.exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    def go(self, pass_ms, what):
        out = subprocess.run([str(self.exe), str(pass_ms), what], capture_output=True, text=True, check=True, timeout=120).stdout.strip()
        print("pass %d ms, %s: %s" % (pass_ms, what, out), file=sys.stderr)
        r = {k: int(v) for k, v in (x.split("=") for x in out.split())}
        self.assertGreater(r["frames"], r["seconds"] // 2, "the gateway keeps asking the silent boiler")
        self.assertEqual(r["inflight"], 0, "never while a frame is in flight")
        return r["worst"]

    def test_a_command_runs_at_the_next_frame_boundary(self):
        for pass_ms in (1, 5, 10, 12, 25, 60):
            with self.subTest(pass_ms=pass_ms):
                self.assertLessEqual(self.go(pass_ms, "command"), 1300)

    def test_a_saved_mode_runs_at_the_next_frame_boundary(self):
        for pass_ms in (1, 5, 10, 12, 25, 60):
            with self.subTest(pass_ms=pass_ms):
                self.assertLessEqual(self.go(pass_ms, "mode"), 1300)


if __name__ == "__main__":
    unittest.main(verbosity=2)
