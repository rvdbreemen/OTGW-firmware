#!/usr/bin/env python3
"""TASK-3571 AC2: Push setpoint and Follow thermostat setpoint after a thermostat appears while master mode runs (ADR-376).

A unit with SAT starts without a thermostat, so the boot detection chooses OT-Direct master mode. Later a thermostat is
connected and the gateway switches to gateway mode by itself (TASK-1728). From then on, without a new command from SAT or
the user:
  Push    the thermostat's read of MsgID 9 is answered with the setpoint SAT had pushed;
  Follow  a setpoint dialled on the thermostat becomes SAT's target, and no TC= goes back for it.

REAL code: everything tests/test_otd_late_thermostat_1728.py cuts out of OTDirect.ino (detection, switch, relay, answers, bus
loop), here with the real release rule onThermostatMsgID16(); the if-block of the frame decoder in OTGW-Core.ino that hands
a thermostat WRITE of MsgID 16 to SAT; and from SATcontrol.ino the Follow functions, satEnqueueIfChangedTC() and
satTCNoteAdopted(). The SAT part sits in a namespace of its own, with the settings and state of
tests/test_sat_follow_thermostat.py, so that the two sets of stubs do not mix.
STUBBED: the two ports, the boiler, the thermostat, millis(), the queue between bridgeFrameToParser() and the decoder, the text
parser of TC= (the harness calls what it calls), the SAT control loop (here only its push line, once a second), settings, MQTT, logs.
NOT covered: real bus timing, a real thermostat or boiler, the rest of processOT() and of the SAT control loop, the PIC path.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_follow_after_switch_3571.py
Run:       python tests/test_otd_follow_after_switch_3571.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_late_thermostat_1728 as late  # noqa: E402  (module imports: their TestCases are not collected here)
import test_otd_master_dial_3571 as dial      # noqa: E402
import test_sat_follow_thermostat as follow   # noqa: E402

alt, swap = late.alt, late.swap
# applyOTDirectMode() counts mode changes there once pull request 750 is in; without that header nothing is needed
REVISION_H = alt.REPO / "src" / "OTGW-firmware" / "controlRevision.h"
REVISION_INC = f'#include "{REVISION_H.as_posix()}"\n' if REVISION_H.exists() else ""
STUB16 = "static void onThermostatMsgID16(uint8_t, uint16_t) {}\n"
RULE16 = r"^static void onThermostatMsgID16\([^;{]*\)\s*\{"

# name: (anchor in OTDirect.ino, replacement). The anchor must occur exactly once. Each one breaks one link of the chain.
WRONG = {
    "switch_wipes_commands": late.NAIVE,
    "no_t_frame_in_gateway_mode": ("(origin == OT_DIRECT_ORIGIN_THERMOSTAT) ? 'T' : 'R', request);", "'R', request);"),
    "no_release_rule_in_gateway_mode": ("        if (slaveMsgId == 16) onThermostatMsgID16(", "        if (false) onThermostatMsgID16("),
    "switch_eats_the_first_frame": ("    otdFollowLateThermostat();\n", "    otdFollowLateThermostat();\n    otSlaveFramePending = false;\n"),
}

GLUE = r"""
static int g_tc = 0;                                                       // TC= commands SAT gave
enum class CmdQueueResult : uint8_t { Queued, Replaced, Sent, Dropped };
static CmdQueueResult addCommandToQueue(const char* buf, size_t, bool, int, bool) {  // SAT's TC= text to what the TC= command calls
  if (strncmp(buf, "TC=", 3) != 0) { fprintf(stderr, "unexpected command %s\n", buf); exit(3); }
  g_tc++;
  const float v = (float)atof(buf + 3);
  ::otdWriteRefused = false;
  if (v == 0.0f) ::clearRemoteOverride(); else ::setRemoteOverride(OT_OVERRIDE_CONSTANT, v);
  return ::otdWriteRefused ? CmdQueueResult::Dropped : CmdQueueResult::Sent;   // refused with a full command queue (TASK-3860)
}
"""

HOOK = r"""
static void followStep();
#define FROST_STEP() followStep()
"""

MAIN = r"""
// The model thermostat: it writes its own setpoint in MsgID 16. One that honours the override takes a new MsgID 9 value over
// as its own setpoint, until its user dials another one.
static bool g_honours = false;
static uint16_t g_dial = 0, g_taken = 0, g_first9 = 0, g_last9 = 0;
static int g_n9 = 0;
static size_t g_frameAt = 0, g_replyAt = 0;
static uint32_t g_satAt = 0;
static void setDial(uint16_t f88) { g_dial = f88; for (auto& f : g_stream) if (idOf(f) == 16) f = frameOf(1, 16, f88); }
static void followStep() {
  for (; g_frameAt < g_log.size(); g_frameAt++) {      // the frame queue: every logged frame goes to the decoder, in order
    char line[16]; snprintf(line, sizeof line, "%c%08lX", g_log[g_frameAt].prefix, g_log[g_frameAt].frame);
    satpart::coreDecode(line);
  }
  for (; g_replyAt < otSlave.sent.size(); g_replyAt++) {
    const unsigned long a = otSlave.sent[g_replyAt];
    if (idOf(a) != 9 || typeOf(a) != 4) continue;
    g_last9 = (uint16_t)(a & 0xFFFF); if (g_n9++ == 0) g_first9 = g_last9;
    if (g_honours && g_last9 != g_taken) { g_taken = g_last9; if (g_last9) setDial(g_last9); }
  }
  if (g_now - g_satAt >= 1000) {                       // the push line of the SAT control loop
    g_satAt = g_now;
    if (satpart::settings.sat.bPushSetpoint) satpart::satEnqueueIfChangedTC(satpart::settings.sat.fTargetTemp);
  }
}

// argv: push follow honours first(id of the first frame) settle(ms before the user dials)
int main(int, char** argv) {
  g_sat = true;
  satpart::settings.sat.bEnabled = true; satpart::settings.sat.fTargetTemp = 21.0f;
  satpart::settings.sat.bPushSetpoint = atoi(argv[1]) != 0; satpart::settings.sat.bFollowThermostat = atoi(argv[2]) != 0;
  g_honours = atoi(argv[3]) != 0;
  const unsigned ids[][3] = { {0,0,0x0B00}, {0,9,0}, {1,16,0}, {0,25,0}, {1,1,0x2D00}, {0,17,0} };
  for (auto& e : ids) g_stream.push_back(frameOf(e[0], e[1], (uint16_t)e[2]));
  while (idOf(g_stream[g_pos]) != atoi(argv[4])) g_pos++;
  setDial(0x1200);                                     // 18.0 C, the thermostat's own setpoint
  g_now = 1000; g_boiler = true;
  bootTail();                                          // the real detection: no thermostat, so master mode
  run(20000);
  const int aloneMode = (int)otCurrentMode, aloneTc = satpart::g_tc;
  int alone16 = 0; for (unsigned long f : otMaster.sent) if (typeOf(f) == 1 && idOf(f) == 16 && (f & 0xFFFF) == 0x1500) alone16++;

  g_thermostat = true; g_nextT = g_now + 137;          // the thermostat appears
  const uint32_t first = g_nextT;
  run((uint32_t)atoi(argv[5]));
  const int before9 = g_last9, beforeAdopted = satpart::g_adopt, beforeTarget = (int)lroundf(satpart::settings.sat.fTargetTemp * 10);
  const int beforeOverride = (int)otRemoteOverride.mode;
  setDial(0x1300);                                     // the user dials 19.0 C
  run(30000);
  size_t from = 0; while (from < otMaster.sent.size() && otMaster.sentAt[from] < first) from++;
  const Win w = window(from, otMaster.sent.size());
  int w100 = 0, w16 = 0, w16own = 0;
  for (size_t i = from; i < otMaster.sent.size(); i++) { const unsigned long f = otMaster.sent[i]; if (typeOf(f) != 1) continue;
    if (idOf(f) == 100) w100++;
    if (idOf(f) == 16) { w16++; bool his = false; for (const TFrame& t : g_t) if (t.frame == f && t.at <= otMaster.sentAt[i]) his = true; if (!his) w16own++; } }
  printf("alone_mode=%d alone_tc=%d alone16=%d n9=%d first9=%d before9=%d before_adopted=%d before_target=%d before_override=%d\n",
         aloneMode, aloneTc, alone16, g_n9, (int)g_first9, before9, beforeAdopted, beforeTarget, beforeOverride);
  printf("mode=%d own=%d w16=%d w16own=%d w100=%d tc=%d target=%d adopted=%d last9=%d override=%d\n", (int)otCurrentMode, w.own, w16, w16own, w100,
         satpart::g_tc, (int)lroundf(satpart::settings.sat.fTargetTemp * 10), satpart::g_adopt, (int)g_last9, (int)otRemoteOverride.mode);
  return 0;
}
"""


def sat_part():
    """The SAT side as one block in a namespace. F() and PSTR() mean something else there, so they are put back behind it."""
    sat, core = dial.read(follow.SAT_INO), dial.read(dial.SRC / "OTGW-Core.ino")
    s = "\n".join(line for line in follow.STUBS.split("\n") if not line.startswith("#include"))
    s = swap(s, "static uint32_t millis() { return 0; }", "static uint32_t millis() { return ::g_now; }")
    s = swap(s, "static void satTCNoteAdopted(float) { }", "static void satTCNoteAdopted(float);")
    block = dial.span(core, "  if (OTdata.id == OT_TrSet && OTdata.rsptype == OTGW_THERMOSTAT && OTdata.type == OT_WRITE_DATA", "\n  }\n")
    if "satOnThermostatSetpoint(" not in block:
        raise RuntimeError("the OTGW-Core.ino block no longer calls satOnThermostatSetpoint()")
    return ("\n#include <cmath>\n#ifndef _MSC_VER\n#include <strings.h>\n#endif\n#undef F\n#undef PSTR\nnamespace satpart {\n"
            + s + "static bool _sat_tcPushed = false;\n" + GLUE + follow.extract(sat) + "\n"
            + dial.fn(sat, "static void satTCNoteAdopted(float target) {") + dial.fn(sat, "static bool satEnqueueIfChangedTC(float tc) {")
            + dial.CORE_GLUE.replace("@CORE_BLOCK@", block)
            + "}\n#undef F\n#undef PSTR\n#define F(s) ((const __FlashStringHelper*)(s))\n#define PSTR(s) (s)\n")


def source(ino, wrong=None):
    """The program of the 1728 test with the real release rule, the SAT side and another main()."""
    src = dial.read(Path(ino))
    if wrong:
        src = swap(src, *WRONG[wrong])
    enums, statics, types = alt.lib_and_types()
    keep = ", bool keepState = false" if "bool keepState" in src else ""
    p = late.pre().replace("@APPLY@", "static void applyOTDirectMode(OTDirectMode newMode%s);" % keep)
    p = p.replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    p = swap(p, STUB16, "static void onThermostatMsgID16(uint8_t msgType, uint16_t f88);\n")
    s = alt.slices(src)
    rule = "" if re.search(RULE16, s, re.M) else alt.construct(src, RULE16) + "\n"
    world = swap(late.MAIN[:late.MAIN.index("int main(int argc")], "    if (id == 127) otMaster.response",
                 "    if (id == 127 || id == 9 || id == 100) otMaster.response")     # a boiler that does not know the remote override
    return p + s + late.extra(src, s) + rule + late.boot_tail(src) + sat_part() + HOOK + world + MAIN


class FollowAfterSwitch(unittest.TestCase):
    """Values are f8.8: 0x1500 = 21.0 C (SAT's target), 0x1200 = 18.0 C (the thermostat's own), 0x1300 = 19.0 C (dialled)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("real")

    @classmethod
    def build(cls, name, wrong=None):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(REVISION_INC + source(alt.OTD_INO, wrong), encoding="utf-8-sig")
        exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe

    def go(self, push, foll, honours=0, first=0, settle=20000, exe=None):
        p = subprocess.run([str(exe or self.exe)] + [str(v) for v in (push, foll, honours, first, settle)],
                           capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        r = {k: int(v) for k, v in (t.split("=") for t in p.stdout.split())}
        self.assertEqual((r["alone_mode"], r["alone_tc"]), (3, push), "precondition: alone in master mode, one TC= if Push is on: %s" % r)
        if push:
            self.assertGreater(r["alone16"], 0, "precondition: alone the pushed setpoint is written to the boiler: %s" % r)
        return r

    def wrong(self, name):
        if "static void otdFollowLateThermostat() {" not in dial.read(alt.OTD_INO):
            self.skipTest("code from before the fix")
        return self.build(name, name)

    # --- the switch itself: red on the code before TASK-1728 --------------------------------------------------------
    def test_the_gateway_follows_the_thermostat_and_sends_nothing_of_its_own(self):
        for push, foll in ((1, 0), (0, 1), (1, 1)):
            with self.subTest(push=push, follow=foll):
                r = self.go(push, foll)
                self.assertEqual((r["mode"], r["own"], r["w16own"], r["w100"]), (1, 0, 0, 0), r)
                self.assertGreater(r["w16"], 2, r)          # the thermostat's own setpoint does reach the boiler

    # --- Push ----------------------------------------------------------------------------------------------------------
    def test_push_shows_the_setpoint_of_sat_without_a_new_command(self):
        r = self.go(1, 0, honours=1)
        self.assertEqual((r["first9"], r["before9"], r["before_override"]), (0x1500, 0x1500, 2), r)   # from the first read on
        self.assertEqual((r["tc"], r["target"]), (1, 210), r)

    def test_push_a_thermostat_that_never_takes_it_over_ends_the_override(self):
        r = self.go(1, 0, settle=40000)
        self.assertEqual((r["first9"], r["before9"], r["before_override"], r["tc"]), (0x1500, 0, 0, 1), r)

    def test_push_off_shows_nothing(self):                                # control
        r = self.go(0, 0)
        self.assertGreater(r["n9"], 2, r)
        self.assertEqual((r["first9"], r["last9"], r["tc"]), (0, 0, 0), r)

    # --- Follow --------------------------------------------------------------------------------------------------------
    def test_follow_adopts_the_dialled_setpoint(self):
        r = self.go(0, 1)
        self.assertEqual((r["before_adopted"], r["before_target"]), (0, 210), r)     # what it shows at first is no dial change
        self.assertEqual((r["adopted"], r["target"], r["tc"]), (1, 190, 0), r)

    def test_follow_with_push_adopts_the_dialled_setpoint_and_sends_no_tc_back(self):
        for honours in (1, 0):                                            # 0: a thermostat that never shows the override (entry 2)
            with self.subTest(honours=honours):
                r = self.go(1, 1, honours=honours)
                self.assertEqual((r["first9"], r["before_adopted"], r["before_target"]), (0x1500, 0, 210), r)
                self.assertEqual((r["adopted"], r["target"], r["tc"]), (1, 190, 1), r)
                self.assertEqual((r["last9"], r["override"]), (0, 0), r)  # the dial change released the override

    def test_follow_counts_the_frame_that_made_the_gateway_switch(self):
        r = self.go(0, 1, first=16, settle=1500)                          # the first frame ever is the write of 18.0; then the dial
        self.assertEqual((r["adopted"], r["target"]), (1, 190), r)

    def test_follow_off_adopts_nothing(self):                             # control
        r = self.go(0, 0)
        self.assertEqual((r["adopted"], r["target"]), (0, 210), r)

    # --- every check above can go red -----------------------------------------------------------------------------------
    def test_can_go_red_push_is_lost_when_the_switch_wipes_the_commands(self):
        r = self.go(1, 0, honours=1, exe=self.wrong("switch_wipes_commands"))
        self.assertEqual((r["mode"], r["first9"], r["tc"]), (1, 0, 1), r)

    def test_can_go_red_follow_is_deaf_when_the_frame_is_not_logged_as_the_thermostats(self):
        r = self.go(0, 1, exe=self.wrong("no_t_frame_in_gateway_mode"))
        self.assertEqual((r["mode"], r["adopted"], r["target"]), (1, 0, 210), r)

    def test_can_go_red_the_override_stays_without_the_release_rule(self):
        r = self.go(1, 1, honours=1, exe=self.wrong("no_release_rule_in_gateway_mode"))
        self.assertEqual((r["mode"], r["last9"], r["override"]), (1, 0x1500, 2), r)

    def test_can_go_red_the_first_frame_is_lost_at_the_switch(self):
        r = self.go(0, 1, first=16, settle=1500, exe=self.wrong("switch_eats_the_first_frame"))
        self.assertEqual((r["mode"], r["adopted"], r["target"]), (1, 0, 210), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
