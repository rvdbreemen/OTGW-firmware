#!/usr/bin/env python3
"""TASK-3860 (review of 3d29236ce, TASK-3571): a TT=/TC= in OT-Direct master mode when the command queue is full, lost or switched away.

Five things a sender or the boiler could see, each red on the code before beta.919:
  2  a TC= that does not fit the queue was answered as done, and SAT noted the push as sent and never sent it again;
  3  the MsgID 100 = 0 of a TT=0 was thrown away when the queue was full, and a second TT=0 did not send it again: the flags
     stayed at the boiler;
  4  GW=2 and TC=21 in one pass with OTDenableslave off and a thermostat connected: the override was taken as an answer for
     that thermostat, confirmed, and cleared a moment later by its loss;
  5  a TT=0 just before the first frame of a thermostat left its MsgID 100 = 0 in the queue of gateway mode (ADR-376);
  6  "Dropped" could be answered while the override was in force (MsgID 16 fitted, 100 did not), or for a TT=0 that did end it.
Finding 7 (a frame put into a slot that a waiting flush throws away) is in tests/test_otd_mode_switch_queue_reset.py.

REAL code, cut from src/OTGW-firmware/OTDirect.ino: everything tests/test_otd_late_thermostat_1728.py cuts (the queue, the schedule,
loopOTDirect(), the mode switch, the override functions), the TC= and TT= branches of handleOTDirectCommand() with the number
parser, otdMqttSetRoomSetpoint(); from SATcontrol.ino satEnqueueIfChangedTC().
STUBBED: as in that test (ports, boiler, thermostat, millis(), timers, web socket, logs). addCommandToQueue() is the one line that
turns the handler's answer into Sent or Dropped; tests/test_sat_command_delivery.py (test_source_shape) holds that line.
TIME: since ADR-378 a full queue takes about 24 s to empty (one frame per second, in turns with the table). A scene that must see what
leaves a full queue, or that nothing of it leaves, runs 40 s or longer.
NOT covered: real bus timing, a command that waits in the text ring (Queued) and is refused later, the PIC path.

Old code:  OTGW_OTD_INO=<older OTDirect.ino> OTGW_SAT_INO=<older SATcontrol.ino> python tests/test_otd_override_queue_3860.py
Run:       python tests/test_otd_override_queue_3860.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_otd_late_thermostat_1728 as late  # noqa: E402  (module import: its TestCase is not collected here)

alt = late.alt
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", alt.REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))
# applyOTDirectMode() counts mode changes there once pull request 750 is in; without that header nothing is needed
REVISION_H = alt.REPO / "src" / "OTGW-firmware" / "controlRevision.h"
REVISION_INC = f'#include "{REVISION_H.as_posix()}"\n' if REVISION_H.exists() else ""

TC_HEAD = "  else if (cmd0 == 'T' && cmd1 == 'C') {"
TT_HEAD = "  else if (cmd0 == 'T' && cmd1 == 'T') {"

GLUE = r"""
#include <cmath>
static void synthesizeResponse(const char* c, const char* v) { g_events += std::string(c, 2) + ": " + v + ";"; }
static void otDirectBridgeProcessStatus(const char* s) { g_events += std::string(s) + ";"; }
static bool isOTDirectEnabled() { return true; }
static bool ttcCommand(const char* buf) {
  otdWriteRefused = false;                              // as at the start of handleOTDirectCommand()
  const char cmd0 = buf[0], cmd1 = buf[1]; const char* value = buf + 3; char rspBuf[16];
  if (false) {}
@BRANCHES@
  else { fprintf(stderr, "unexpected command %s\n", buf); exit(3); }
  return !otdWriteRefused;
}
// ---- SAT's side
enum class CmdQueueResult : uint8_t { Queued, Replaced, Sent, Dropped };
#define SATDebugTf(...) ((void)0)
static void satNarratef_P(const char*, ...) {}
static bool _sat_tcPushed = false;
static std::string g_satCmds;
static CmdQueueResult addCommandToQueue(const char* c, size_t, bool, int, bool) {
  const CmdQueueResult r = ttcCommand(c) ? CmdQueueResult::Sent : CmdQueueResult::Dropped;
  g_satCmds += std::string(c) + (r == CmdQueueResult::Sent ? ":Sent," : ":Dropped,");
  return r;
}
@SATTC@
"""

MAIN = r"""
static std::string ringText() {
  std::string s; char b[24];
  for (uint8_t i = otCmdTail; i != otCmdHead; i = (uint8_t)((i + 1) % OT_CMD_QUEUE_SIZE)) {
    const uint32_t f = otCmdQueue[i];
    if (f == OTD_CMD_TOMBSTONE || typeOf(f) != 1 || (idOf(f) != 16 && idOf(f) != 100)) continue;
    snprintf(b, sizeof b, "%u:%04X,", (unsigned)idOf(f), (unsigned)(f & 0xFFFF)); s += b;
  }
  return s;
}
static std::string sentText(size_t from) {             // the WRITE frames for MsgID 16 and 100 that reached the boiler port
  std::string s; char b[24];
  for (size_t i = from; i < otMaster.sent.size(); i++) { const unsigned long f = otMaster.sent[i];
    if (typeOf(f) != 1 || (idOf(f) != 16 && idOf(f) != 100)) continue;
    snprintf(b, sizeof b, "%u:%04X,", (unsigned)idOf(f), (unsigned)(f & 0xFFFF)); s += b; }
  return s;
}
int main(int argc, char** argv) {
  stream(); g_now = 1000; size_t mark = 0;
  settings.otd.bIgnoreTransitions = false; settings.otd.bOverrideHB = false;
  for (int i = 1; i < argc; i++) {
    const std::string a = argv[i]; const size_t c = a.find(':'); const std::string k = a.substr(0, c), v = c == std::string::npos ? "" : a.substr(c + 1);
    if (k == "boot") { if (v == "thermostat") { g_thermostat = true; g_nextT = g_now + 700; } bootTail(); }
    else if (k == "boiler") g_boiler = true;
    else if (k == "thermostat") { g_thermostat = true; g_nextT = g_now; }        // its first frame is there at the next pass
    else if (k == "run") run((uint32_t)atoi(v.c_str()));
    else if (k == "slaveoff") settings.otd.bEnableSlave = false;
    else if (k == "gw2") setOTDirectMode(OTD_MODE_MASTER);
    else if (k == "fill") { for (unsigned id = 40; otCmdQueueDepth() < atoi(v.c_str()); id++) if (!otCmdEnqueue(frameOf(0, id, 0))) return 4; }
    else if (k == "room") otdMqttSetRoomSetpoint((float)atof(v.c_str()));
    else if (k == "cmd") { g_events.clear(); const bool ok = ttcCommand(v.c_str()); printf("CMD|%s|%d|%s\n", v.c_str(), (int)ok, g_events.c_str()); }
    else if (k == "sat") satEnqueueIfChangedTC((float)atof(v.c_str()));
    else if (k == "mark") mark = otMaster.sent.size();
    else if (k == "state") printf("ST|mode=%d|ovr=%d|f88=%04X|written=%d|conn=%d|depth=%u|ring=%s|sent=%s|sat=%s|noted=%d\n", (int)otCurrentMode,
        (int)otRemoteOverride.mode, (unsigned)otRemoteOverride.f88Value, (int)otRemoteOvrWritten, (int)state.otd.bThermostatConnected,
        (unsigned)otCmdQueueDepth(), ringText().c_str(), sentText(mark).c_str(), g_satCmds.c_str(), (int)state.sat.bTCAccountedValid);
    else return 5;
  }
  return 0;
}
"""


def source(mutants=()):
    otd = Path(alt.OTD_INO).read_text(encoding="utf-8").replace("\r\n", "\n")
    sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in mutants:
        if (otd + sat).count(old) != 1:
            raise RuntimeError("wrong variant: anchor occurs %d times: %r" % ((otd + sat).count(old), old))
        otd, sat = otd.replace(old, new), sat.replace(old, new)
    enums, statics, types = alt.lib_and_types()
    p = late.pre().replace("@APPLY@", "static void applyOTDirectMode(OTDirectMode newMode, bool keepState = false);")
    p = p.replace("@LIB_ENUMS@", enums).replace("@LIB_STATICS@", statics).replace("@TYPES@", types)
    p = late.swap(p, "struct { bool bActive; } sat; } state;",
                  "struct { bool bActive; float fLastSentTC = 0; bool bTCAccountedValid = false, bPushRefused = false; uint32_t iTCPushMs = 0; } sat; } state;")
    s = alt.slices(otd)
    tt = late.braced(otd, TT_HEAD)
    branches = otd[otd.index(TC_HEAD):otd.index(TT_HEAD) + len(tt)]
    picfloat = re.search(r"// --- otdPicFloat begin\n(.*?)// --- otdPicFloat end", otd, re.S).group(1)
    glue = GLUE.replace("@BRANCHES@", branches).replace("@SATTC@", late.braced(sat, "static bool satEnqueueIfChangedTC(float tc) {"))
    room = alt.construct(otd, r"^void otdMqttSetRoomSetpoint\([^;{]*\)\s*\{")
    head, _, _ = late.MAIN.partition("int main(int argc, char** argv) {")
    # isOTDirectEnabled() comes with GLUE, before otdMqttSetRoomSetpoint()
    return p + s + late.extra(otd, s) + late.boot_tail(otd) + picfloat + glue + room + head + MAIN


class OverrideQueue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("t")

    @classmethod
    def build(cls, name, mutants=()):
        cpp = Path(cls.tmp.name) / (name + ".cpp")
        cpp.write_text(REVISION_INC + source(mutants), encoding="utf-8-sig")
        exe = alt.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        return exe

    def go(self, steps, exe=None):
        p = subprocess.run([str(exe or self.exe), *steps.split()], capture_output=True, text=True, timeout=60)
        if p.returncode:      # a crash is never a red result
            raise RuntimeError("harness exit %d: %s" % (p.returncode, p.stderr))
        cmds, states = [], []
        for line in p.stdout.splitlines():
            f = line.split("|")
            if f[0] == "CMD":
                cmds.append({"cmd": f[1], "ok": int(f[2]), "answer": f[3]})
            elif f[0] == "ST":
                st = dict(x.split("=", 1) for x in f[1:])
                for k in ("ring", "sent", "sat"):
                    st[k] = [x for x in st[k].split(",") if x]
                states.append(st)
        return cmds, states

    # Each check takes the program, so that the wrong variants below run the same ones.
    # --- finding 2: refused means refused, for the sender and for SAT ------------------------------------------------
    def check_refused_without_an_answer(self, exe=None):
        for cmd in ("TC=21", "TT=21"):
            c, st = self.go("boot:alone boiler run:5000 fill:11 cmd:%s state mark run:40000 state" % cmd, exe)
            self.assertEqual((c[0]["ok"], c[0]["answer"]), (0, ""), "a refused %s must not be answered as done" % cmd)
            self.assertEqual((st[0]["ovr"], st[0]["ring"], st[0]["depth"]), ("0", [], "11"), st)
            self.assertEqual(st[1]["sent"], [], st)

    def check_sat_sends_a_refused_push_again_once(self, exe=None):
        _, st = self.go("boot:alone boiler run:5000 fill:11 sat:21 state mark run:5000 sat:21 run:5000 sat:21 run:40000 sat:21 state", exe)
        self.assertEqual((st[0]["sat"], st[0]["noted"]), (["TC=21.0:Dropped"], "0"), "a push that did not go out is not noted as sent")
        self.assertEqual(st[1]["sat"], ["TC=21.0:Dropped", "TC=21.0:Sent"], "sent at the next tick, and then never again")
        self.assertIn("16:1500", st[1]["sent"], st)

    def test_2_a_command_that_does_not_fit_is_not_confirmed(self):
        self.check_refused_without_an_answer()

    def test_2_sat_sends_a_refused_push_again_and_only_once(self):
        self.check_sat_sends_a_refused_push_again_once()

    # --- finding 3: the clearing frame of a TT=0 is not lost with a full queue ---------------------------------------
    OWED = "boot:alone boiler room:19 run:3000 cmd:TC=21 run:5000 fill:11 cmd:TC=0 state mark run:40000 state"

    def check_owed_clear_goes_out_once(self, exe=None):
        c, st = self.go(self.OWED, exe)
        self.assertEqual(st[0]["ovr"], "0", st)
        self.assertEqual(st[1]["sent"].count("100:0000"), 1, "MsgID 100 = 0 goes out once, as soon as there is room")
        self.assertNotIn("16:1500", st[1]["sent"], st)
        self.assertIn("16:1300", st[1]["sent"], "the room value of before the TC= is back at the boiler")
        self.assertEqual(st[1]["written"], "0", st)

    def check_clear_is_accepted(self, exe=None):            # finding 6, the other way round
        c, _ = self.go(self.OWED, exe)
        self.assertEqual(c[1]["ok"], 1, "the override did end, so the TC=0 is not refused")
        self.assertTrue(c[1]["answer"].startswith("TC: 0"), c)

    def check_a_second_clear_sends_the_flags_alone(self, exe=None):
        for cmd in ("TT=0", "TC=0"):                        # the first one was lost on the wire, or the gateway restarted
            c, st = self.go("boot:alone boiler room:19 run:3000 mark cmd:%s state run:5000 state" % cmd, exe)
            self.assertEqual(st[0]["ring"], ["100:0000"], "MsgID 100 = 0 also without an override; MsgID 16 is left alone")
            self.assertEqual((c[0]["ok"], st[1]["sent"], st[1]["written"]), (1, ["100:0000"], "0"), st)

    def check_a_second_clear_with_a_full_queue(self, exe=None):
        # two clears, no room, a room value that waits: only the MsgID 100 = 0 is owed, the waiting frame is not touched
        c, st = self.go("boot:alone boiler run:3000 room:19 fill:11 mark cmd:TT=0 cmd:TT=0 state run:40000 state", exe)
        self.assertEqual(([x["ok"] for x in c], st[0]["ring"], st[0]["depth"]), ([1, 1], ["16:1300"], "11"), "MsgID 16 is left alone")
        self.assertEqual((set(st[1]["sent"]), st[1]["sent"].count("100:0000")), ({"100:0000", "16:1300"}, 1), "two clears, one MsgID 100 = 0")

    def check_no_clear_to_the_boiler_for_a_thermostat(self, exe=None):
        _, st = self.go("boot:thermostat boiler run:5000 mark cmd:TC=0 state run:5000 state", exe)
        self.assertEqual((st[0]["mode"], st[0]["ring"], st[1]["sent"]), ("1", [], ["16:1500"] * len(st[1]["sent"])),
                         "gateway mode writes no MsgID 100; MsgID 16 is the thermostat's own")

    def test_3_a_second_clear_sends_the_flags_again(self):
        self.check_a_second_clear_sends_the_flags_alone()

    def test_3_a_second_clear_with_a_full_queue(self):
        self.check_a_second_clear_with_a_full_queue()

    def test_3_control_gateway_mode_writes_no_clear(self):
        self.check_no_clear_to_the_boiler_for_a_thermostat()

    def test_3_the_clearing_frame_waits_for_room(self):
        self.check_owed_clear_goes_out_once()

    def test_3_a_new_override_replaces_an_owed_clear(self):
        c, st = self.go("boot:alone boiler run:3000 cmd:TC=21 run:5000 fill:11 cmd:TC=0 mark run:6000 state cmd:TC=22 run:40000 state")
        self.assertEqual((st[0]["ring"], st[0]["sent"]), (["100:0000"], []), "the scene: the clearing frame got a place and still waits")
        self.assertEqual(c[2]["ok"], 1, c)
        self.assertEqual({x for x in st[1]["sent"] if x.startswith("100:")}, {"100:0001"}, "the clear that waited is replaced, not sent before or after")
        self.assertIn("16:1600", st[1]["sent"], st)
        self.assertEqual((st[1]["ovr"], st[1]["written"]), ("2", "1"), st)

    def test_3_control_a_clear_with_room_goes_out_once(self):
        _, st = self.go("boot:alone boiler run:3000 cmd:TC=21 run:5000 mark cmd:TC=0 run:40000 state")
        self.assertEqual(st[0]["sent"].count("100:0000"), 1, st)

    # --- finding 4: GW=2 and TC=21 in one pass -----------------------------------------------------------------------
    ONE_PASS = "boot:thermostat boiler run:5000 slaveoff gw2 cmd:%s=22 state mark run:5000 state"   # the thermostat itself writes 21.0

    def check_override_survives_the_closing_port(self, exe=None):
        for cmd, mode in (("TC", "2"), ("TT", "1")):
            c, st = self.go(self.ONE_PASS % cmd, exe)
            self.assertEqual(st[0]["mode"], "3", "master mode runs: the thermostat port is off")
            self.assertEqual((st[1]["ovr"], st[1]["f88"], st[1]["written"]), (mode, "1600", "1"), "a confirmed override stays")
            self.assertIn("16:1600", st[1]["sent"], st)
            self.assertEqual(c[0]["ok"], 1, c)
            self.assertLess(c[0]["answer"].find("Thermostat disconnected;"), c[0]["answer"].find(cmd + ": 22"), c)
            self.assertIn("Thermostat disconnected;", c[0]["answer"], c)

    def test_4_an_override_right_after_gw2_is_not_lost(self):
        self.check_override_survives_the_closing_port()

    def test_4_control_with_the_port_on_the_thermostat_stays_served(self):
        c, st = self.go("boot:thermostat boiler run:5000 gw2 cmd:TC=22 mark run:5000 state")
        self.assertEqual((st[0]["mode"], st[0]["conn"], st[0]["ovr"], st[0]["written"]), ("1", "1", "2", "0"), st)
        self.assertNotIn("16:1600", st[0]["sent"], "the thermostat gets it as an answer, the boiler gets nothing")

    # --- finding 5: nothing of an override goes out after the switch to a thermostat ---------------------------------
    def check_no_clear_after_the_switch(self, exe=None):
        _, st = self.go("boot:alone boiler run:3000 cmd:TC=21 run:5000 cmd:TC=0 state thermostat mark run:5 state run:20000 state", exe)
        self.assertIn("100:0000", st[0]["ring"], "the scene: the clearing frame still waits")
        self.assertEqual(st[1]["mode"], "1", "the first frame switches to gateway mode")
        self.assertEqual([x for x in st[1]["ring"] + st[2]["sent"] if x.startswith("100:")], [], "ADR-376: no MsgID 100 after the switch")

    def check_no_owed_clear_after_the_switch(self, exe=None):
        _, st = self.go("boot:alone boiler run:3000 cmd:TC=21 run:5000 fill:11 cmd:TC=0 state thermostat mark run:5 state run:60000 state", exe)
        self.assertEqual(st[0]["written"], "1", "the scene: the clearing frame did not fit and is still owed")
        self.assertEqual((st[1]["mode"], st[1]["written"]), ("1", "0"), "gateway mode owes the boiler nothing")
        self.assertEqual([x for x in st[1]["ring"] + st[2]["sent"] if x.startswith("100:")], [], st)

    def test_5_a_waiting_clear_does_not_follow_into_gateway_mode(self):
        self.check_no_clear_after_the_switch()

    def test_5_an_owed_clear_does_not_follow_into_gateway_mode(self):
        self.check_no_owed_clear_after_the_switch()

    def test_5_control_a_waiting_override_becomes_an_answer(self):
        # the TC= itself still waits when the thermostat appears: it is answered to the thermostat and not written to the boiler
        _, st = self.go("boot:alone boiler run:3000 cmd:TC=22 state thermostat mark run:5 state run:20000 state")
        self.assertEqual(st[0]["ring"], ["16:1600", "100:0001"], "the scene: both frames wait")
        self.assertEqual((st[1]["mode"], st[1]["ovr"], st[1]["written"]), ("1", "2", "0"), st)
        self.assertEqual([x for x in st[1]["ring"] + st[2]["sent"] if x != "16:1500"], [], "16:1500 is the thermostat's own")

    def test_5_control_a_waiting_room_value_stays(self):
        _, st = self.go("boot:alone boiler run:3000 room:19 thermostat run:5 state")
        self.assertEqual((st[0]["mode"], st[0]["ring"]), ("1", ["16:1300"]), "only the frames of an override are dropped")

    # --- finding 6: both frames or none ------------------------------------------------------------------------------
    def check_one_place_is_not_enough(self, exe=None):
        c, st = self.go("boot:alone boiler run:5000 fill:10 cmd:TC=21 state", exe)
        self.assertEqual((c[0]["ok"], st[0]["ovr"], st[0]["written"], st[0]["ring"], st[0]["depth"]), (0, "0", "0", [], "10"),
                         "refused means that nothing is in force and nothing waits")

    def check_two_places_are_enough(self, exe=None):
        c, st = self.go("boot:alone boiler run:5000 fill:9 cmd:TC=21 state", exe)
        self.assertEqual((c[0]["ok"], st[0]["ovr"], st[0]["ring"], st[0]["depth"]), (1, "2", ["16:1500", "100:0001"], "11"))

    def check_a_waiting_frame_needs_no_place(self, exe=None):
        c, st = self.go("boot:alone boiler run:5000 cmd:TC=21 fill:11 cmd:TC=22 state", exe)
        self.assertEqual((c[1]["ok"], st[0]["f88"], st[0]["ring"]), (1, "1600", ["16:1600", "100:0001"]), "full, but both are replaced in place")
        c, st = self.go("boot:alone boiler run:5000 room:19 fill:10 cmd:TC=22 state", exe)
        self.assertEqual((c[0]["ok"], st[0]["ring"]), (1, ["16:1600", "100:0001"]), "one is replaced, one takes the last place")
        c, st = self.go("boot:alone boiler run:5000 room:19 fill:11 cmd:TC=22 state", exe)
        self.assertEqual((c[0]["ok"], st[0]["ovr"], st[0]["ring"]), (0, "0", ["16:1300"]), "the room value that waits is left alone")

    def test_6_one_place_refuses_the_whole_override(self):
        self.check_one_place_is_not_enough()

    def test_6_two_places_take_it(self):
        self.check_two_places_are_enough()

    def test_6_a_waiting_frame_is_replaced_in_place(self):
        self.check_a_waiting_frame_needs_no_place()

    def test_6_a_clear_that_works_is_not_refused(self):
        self.check_clear_is_accepted()

    # --- wrong variants: each guard is needed -------------------------------------------------------------------------
    WRONG = {
        "answered although refused": ([("    if (otdWriteRefused) return false;   // TASK-3860: queue full, nothing changed: no answer, as CS=\n", "")],
                                      "check_refused_without_an_answer", "must not be answered as done"),
        "push noted although dropped": ([("false, 0, true) == CmdQueueResult::Dropped) return false;\n  _sat_tcPushed ", "false, 0, true) == CmdQueueResult::Dropped) {}\n  _sat_tcPushed ")],
                                        "check_sat_sends_a_refused_push_again_once", "is not noted as sent"),
        "owed clear not tried again": ([("  if (otRemoteOverride.mode == OT_OVERRIDE_NONE) {\n    otdQueueOverrideClear();\n", "  if (otRemoteOverride.mode == OT_OVERRIDE_NONE) {\n")],
                                       "check_owed_clear_goes_out_once", "MsgID 100 = 0 goes out once"),
        "clear refused for the room value": ([("    otdWriteRefused = false;                   // so a TT=0", "    // so a TT=0")],
                                             "check_clear_is_accepted", "is not refused"),
        "port not closed before the override": ([("    otdCloseThermostatPort();   // TASK-3860: a thermostat whose port", "    // a thermostat whose port")],
                                                "check_override_survives_the_closing_port", "a confirmed override stays"),
        "second clear sends nothing": ([("  if (otCurrentMode == OTD_MODE_MASTER && !otdThermostatServed()) otdQueueOverrideClear();\n", "")],
                                       "check_a_second_clear_sends_the_flags_alone", "also without an override"),
        "second clear does the whole release": ([("&& !otdThermostatServed()) otdQueueOverrideClear();\n", "&& !otdThermostatServed()) otdReleaseRemoteWrites();\n")],
                                                "check_a_second_clear_sends_the_flags_alone", "MsgID 16 is left alone"),
        "an owed clear counts as an override": ([("  const bool atBoiler = otRemoteOvrWritten && otRemoteOverride.mode != OT_OVERRIDE_NONE;", "  const bool atBoiler = otRemoteOvrWritten;")],
                                                "check_a_second_clear_with_a_full_queue", "MsgID 16 is left alone"),
        "clear to the boiler in gateway mode too": ([("  if (otCurrentMode == OTD_MODE_MASTER && !otdThermostatServed()) otdQueueOverrideClear();\n", "  otdQueueOverrideClear();\n")],
                                                    "check_no_clear_to_the_boiler_for_a_thermostat", "gateway mode writes no MsgID 100"),
        "waiting clear kept at the switch": ([("  otCmdDropPendingWrite(100);\n  otRemoteOvrWritten = false;\n", "  otRemoteOvrWritten = false;\n")],
                                             "check_no_clear_after_the_switch", "no MsgID 100 after the switch"),
        "owed clear kept at the switch": ([("  otCmdDropPendingWrite(100);\n  otRemoteOvrWritten = false;\n", "  otCmdDropPendingWrite(100);\n")],
                                          "check_no_owed_clear_after_the_switch", "owes the boiler nothing"),
        "one place counts as enough": ([("  return otCmdQueueDepth() + need < OT_CMD_QUEUE_SIZE;", "  return otCmdQueueDepth() + need <= OT_CMD_QUEUE_SIZE;")],
                                       "check_one_place_is_not_enough", "nothing is in force"),
        "a waiting frame counts as a new one": ([("  return otCmdQueueDepth() + need < OT_CMD_QUEUE_SIZE;", "  return otCmdQueueDepth() + 2 < OT_CMD_QUEUE_SIZE;")],
                                                "check_a_waiting_frame_needs_no_place", "both are replaced in place"),
    }

    def test_wrong_variants_are_seen(self):
        if "otCmdTakesBoth" not in Path(alt.OTD_INO).read_text(encoding="utf-8"):
            self.skipTest("code from before the repair")
        for n, (name, (mutants, check, reason)) in enumerate(self.WRONG.items()):
            with self.subTest(variant=name):
                exe = self.build("w%d" % n, mutants)
                with self.assertRaises(AssertionError) as red:
                    getattr(self, check)(exe)
                self.assertIn(reason, str(red.exception), "red for another reason")


if __name__ == "__main__":
    unittest.main(verbosity=2)
