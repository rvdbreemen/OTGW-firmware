#!/usr/bin/env python3
"""TASK-3872: the periodic save of the SAT PID state writes at most once per 15 minutes, and only a change.

Robert decided it on 2026-10-28 (TASK-1415), because of the wear of the flash; the code still wrote every 5 minutes. A planned
restart, switching SAT off and the flush still save at once. The periodic save and the planned restart wait for the clock: before
that the saved state was not read back yet, and a save would overwrite it (Robert, 2026-12-25).

The save, the load and the periodic rule are cut from SATcontrol.ino and SATpid.ino and compiled; only the clock, the file system
and the source of the outside temperature are stand-ins. Time runs in control ticks of 30 s.

Old code: OTGW_SAT_INO, OTGW_SATPID_INO and OTGW_HELPER_INO point at copies of the files before the change.

Run: python tests/test_sat_pid_save_rule_3872.py
"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_sat_pid_persist as P

HELPER_INO = Path(os.environ.get("OTGW_HELPER_INO", P.SRC / "helperStuff.ino"))
FILE = "sat_pid_state.json"
WALL0 = 1800000000

MAIN = r"""
static void periodic() {
@PERIODIC@
}
static void restart() {   // the statement of doRestart()
@RESTART@
}
static void initEnd() {   // the end of initSAT(): do the files count as loaded?
@INITEND@
}
int main(int argc, char** argv) {   // <what changes> <hours> <first uptime ms>
  const char* sc = argv[1];
  const int ticks = atoi(argv[2]) * 120;
  g_ms = (uint32_t)strtoul(argv[3], nullptr, 10); g_now = 1800000000LL;
  _pidLastSaveMs = g_ms;
  _pid_roomSeen = _pid_initialized = true;
  _pid_integral = 1.0f; _pid_lastError = 0.2f; _pid_lastRoomTemp = 20.0f; _pid_lastDerivativeMs = g_ms;
  const bool is_noclock = !strncmp(sc, "noclock", 7);
  if (is_noclock) { g_now = 0; printf("LOAD %d\n", (int)satLoadPidState()); }
  if (!strcmp(sc, "restored")) { g_out = true; g_outMs = g_ms - 600000; }
  if (!strcmp(sc, "simulation")) settings.sat.bSimulation = true;
  if (!strcmp(sc, "noroom")) _pid_roomSeen = false;
  const bool outsideSame = !strcmp(sc, "outside_same");
  int refused = 0;
  for (int k = 1; k <= ticks; k++) {
    g_ms += 30000; if (g_now) g_now += 30;
    const bool once = k == ticks / 2;
    if (!strcmp(sc, "all_the_time") || !strcmp(sc, "simulation") || !strcmp(sc, "noroom") || !strcmp(sc, "refused") || is_noclock) _pid_integral += 0.001f;
    if (once && !strcmp(sc, "integral")) _pid_integral += 0.001f;
    if (once && !strcmp(sc, "derivative")) _pid_rawDerivative += 0.001f;
    if (once && !strcmp(sc, "error")) _pid_lastError = 0.3f;
    if (once && !strcmp(sc, "no_error")) _pid_lastError = NAN;
    if (once && !strcmp(sc, "room")) _pid_lastRoomTemp = 20.1f;
    if (once && !strcmp(sc, "derivative_time")) _pid_lastDerivativeMs = g_ms;
    if (outsideSame && k % 20 == 1) { g_out = true; g_outMs = g_ms; }        // measured every 10 minutes, always the same value
    if (!strcmp(sc, "outside") && k == 1) { g_out = true; g_outMs = g_ms; }
    if (once && !strcmp(sc, "outside")) g_outside = 6.0f;
    if (!strcmp(sc, "noclock_then_set") && k == ticks / 2) { g_now = 1800000000LL; printf("LOAD %d\n", (int)satLoadPidState()); }
    g_refuse = !strcmp(sc, "refused") && k >= 30 && k < 33;
    const int w = g_writes, r = g_refusals;
    periodic();
    if (g_writes != w) { printf("WRITE %d\n", k); g_savedOutMs = g_outMs; }
    refused += g_refusals != r;
    if (outsideSame && g_writes) { const uint32_t age = (g_ms - g_savedOutMs) / 1000; if (age > g_maxAge) g_maxAge = age; }
  }
  printf("REFUSED %d MAXAGE %u\n", refused, g_maxAge);
  if (!strcmp(sc, "restart_cases")) {
    const auto n = [](const char* what) { const int w = g_writes, r = g_refusals; restart(); printf("%s %d\n", what, g_writes - w + g_refusals - r); };
    g_block = 4095;  n("LOWMEM"); g_block = 100000;
    g_flashing = true; n("FLASHING"); g_flashing = false;
    LittleFSmounted = false; n("UNMOUNTED"); LittleFSmounted = true;
    _pid_roomSeen = false; n("NOROOM"); _pid_roomSeen = true;
    g_refuse = true; n("REFUSED_ONCE"); g_refuse = false;
    _sat_stateLoaded = false; state.flash.bFsImageWriting = true; initEnd(); state.flash.bFsImageWriting = false; n("INIT_IN_UPDATE");
    _sat_stateLoaded = false; initEnd(); n("NORMAL");
  }
  if (!strcmp(sc, "restart") || is_noclock) { const int w = g_writes; _pid_integral = 9.0f;
    restart();
    printf("RESTART %d\n", g_writes - w); }
  if (is_noclock || !strcmp(sc, "restart")) { const int w = g_writes; satSavePidState(); printf("DIRECT %d\n", g_writes - w); }
  return 0;
}
"""

SUBMIT = "static bool fsWriterSubmit(const char* p, const char* d, size_t) {"


def build_cpp():
    sat = P.SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    stubs = P.STUBS
    i = stubs.index("static int satPidStateAppendOutside(")
    stubs = stubs[:i] + ("static bool g_out = false; static float g_outside = 5.0f; static uint32_t g_outMs = 0, g_savedOutMs = 0, g_maxAge = 0;\n"
                         "static bool satResolveOutsideTemp(float* v, uint32_t* ms) { *v = g_outside; *ms = g_outMs; return g_out; }\n"
                         "static bool LittleFSmounted = true, _sat_stateLoaded = true; static int g_writes = 0, g_refusals = 0; static bool g_refuse = false;\n"
                         "static uint32_t g_block = 100000; static uint32_t platformMaxFreeBlock() { return g_block; } static bool g_flashing = false; static bool isFlashing() { return g_flashing; }\n"
                         "static bool satPidRoomSeen();\n"
                         + P._between(sat, "static int satPidStateAppendOutside(", "// --- satOutside end")) + stubs[stubs.index("\n", i) + 1:]
    assert SUBMIT in stubs and "struct State { SatState sat; };" in stubs
    stubs = stubs.replace("struct State { SatState sat; };", "struct Flash { bool bFsImageWriting = false; }; struct State { SatState sat; Flash flash; };")
    stubs = stubs.replace(SUBMIT, SUBMIT + " if (g_refuse) { g_refusals++; return false; } g_writes++;")
    new = "// --- satPidSave begin" in sat
    save = P._between(sat, "// --- satPidSave begin", "// --- satPidSave end") if new else ""
    if new:
        periodic = "  satPidPeriodicSave();"
        assert len(re.findall(r"^  satPidPeriodicSave\(\);", P._between(sat, "\nstatic void satControlLoopRun()\n{", "\n}\n"), re.M)) == 1   # the definition, not the forward declaration
    else:
        periodic = P._between(sat, "  // Periodically save PID state", "  {   // TASK-1525")
    helper = P._between(HELPER_INO.read_text(encoding="utf-8").replace("\r\n", "\n"), "void doRestart(", "\n}\n")
    restart = "\n".join(l for l in helper.split("\n") if "satPidSaveForRestart();" in l)
    init_end = "\n".join(l for l in P._between(sat, "\nvoid initSAT()", "\n}\n").split("\n") if "_sat_stateLoaded = true;" in l)
    old_stubs, P.STUBS = P.STUBS, stubs
    old_main, P.MAIN = P.MAIN, "static bool satPidRoomSeen() { return _pid_roomSeen; }\n" + save + MAIN.replace("@PERIODIC@", periodic).replace("@RESTART@", restart).replace("@INITEND@", init_end)
    try:
        return P.build_cpp()
    finally:
        P.STUBS, P.MAIN = old_stubs, old_main


class SaveRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        d = Path(cls.tmp.name)
        (d / "t.cpp").write_text(build_cpp(), encoding="utf-8")
        cls.exe = P.compile_cpp(d / "t.cpp", d / "t.exe")
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    def play(self, what, hours=4, first=1000, saved=None):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        if saved:
            (d / FILE).write_text(saved)
        out = subprocess.run([str(self.exe), what, str(hours), str(first)], capture_output=True, text=True, check=True, cwd=d).stdout
        self.writes = [int(k) / 2 for k in re.findall(r"^WRITE (\d+)", out, re.M)]   # minutes since the start
        self.file = (d / FILE).read_text() if (d / FILE).exists() else None
        return {k: int(v) for k, v in re.findall(r"(REFUSED|MAXAGE|RESTART|DIRECT) (\d+)", out)}

    def test_a_value_that_always_changes_is_written_every_15_minutes(self):
        for first in (1000, 2 ** 32 - 3600000):   # also across the wrap of the uptime counter
            self.play("all_the_time", first=first)
            self.assertEqual(self.writes, [15.0 * k for k in range(1, 17)])

    def test_nothing_changed_writes_nothing(self):
        self.play("nothing", hours=24)
        self.assertEqual(self.writes, [15.0], "the first save after a start, then nothing")

    def test_each_stored_value_counts_as_a_change(self):
        for what in ("integral", "derivative", "error", "no_error", "room", "derivative_time"):
            with self.subTest(what):
                self.play(what)
                self.assertEqual(self.writes, [15.0, 120.0], "saved on the tick of the change: the last save was long ago")

    def test_a_changed_outside_temperature_counts(self):
        self.play("outside")
        self.assertEqual(self.writes, [15.0, 120.0])

    def test_an_equal_outside_temperature_stays_young_enough_for_a_restart(self):
        # The restore takes it for 1 hour (entry 126). Measured every 10 minutes, nothing else changes for a day.
        r = self.play("outside_same", hours=24)
        self.assertLess(r["MAXAGE"], 3600 - 15 * 60, "at least 15 minutes left for the restart itself")
        gaps = [b - a for a, b in zip(self.writes, self.writes[1:])]
        # The rule counts from measurement to measurement. The first save (at 15 minutes) stores one that is already some minutes
        # old, so the second save comes a little earlier; after that every save falls on a new measurement.
        self.assertGreaterEqual(gaps[0], 15.0)
        self.assertEqual(set(gaps[1:]), {30.0}, gaps)

    def test_no_save_before_the_clock_is_set(self):
        good = '{"i":7.5000,"d":0.0000,"rd":0.0000,"err":0.200,"ts":%d}' % (WALL0 - 600)
        r = self.play("noclock", saved=good)
        self.assertEqual(self.writes, [])
        self.assertEqual(r["RESTART"], 0, "a planned restart leaves the good file as well")
        self.assertEqual(r["DIRECT"], 1, "switching off and the flush still store their zeros")
        self.play("noclock", saved=None)
        self.assertEqual(self.writes, [], "also without a file")
        r = self.play("noclock_then_set", saved=good)
        self.assertEqual(self.writes[0], 120.0, "from the moment the state was read back")

    def test_a_restart_saves_at_once(self):
        r = self.play("restart")
        self.assertEqual((r["RESTART"], r["DIRECT"]), (1, 1))
        self.assertEqual(json.loads(self.file)["i"], 9.0)
        body = P._between(HELPER_INO.read_text(encoding="utf-8").replace("\r\n", "\n"), "void doRestart(", "\n}\n")
        order = [body.index(x) for x in ("flushSettings();", "flushDHWWaterMeter();", "satPidSaveForRestart();", "fsWriterDrain(2000)", "prepareForReboot();")]
        self.assertEqual(order, sorted(order), "settings and water total first, then the PID state, then the wait of at most 2 s")

    def test_a_restart_in_trouble_leaves_the_file_alone(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        out = subprocess.run([str(self.exe), "restart_cases", "0", "1000"], capture_output=True, text=True, check=True, cwd=d).stdout
        got = {k: int(v) for k, v in re.findall(r"^([A-Z_]+) (\d+)$", out, re.M)}
        self.assertEqual(got, {"LOWMEM": 0, "FLASHING": 0, "UNMOUNTED": 0, "NOROOM": 0, "REFUSED_ONCE": 1, "INIT_IN_UPDATE": 0, "NORMAL": 1})

    def test_no_periodic_save_in_simulation_or_without_a_room_temperature(self):
        for what in ("simulation", "noroom"):
            self.play(what)
            self.assertEqual(self.writes, [], what)

    def test_a_refused_save_is_tried_again_on_the_next_tick(self):
        r = self.play("refused", hours=1)
        self.assertEqual(r["REFUSED"], 3)
        self.assertEqual(self.writes, [16.5, 31.5, 46.5])


if __name__ == "__main__":
    unittest.main()
