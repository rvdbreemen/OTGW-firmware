#!/usr/bin/env python3
"""TASK-3021 (entries 460, 461), TASK-3772 (ADR-379, entry 699): the frost guard while nobody asks for heat.

Room <= 6.0 C -> the gateway sends CS=30 with CH=1 itself; room >= 7.0 C -> CS=0; no room temperature -> it does not start, and one that is on
goes on until 6 hours after the last reading (ADR-379 point 8). A thermostat
that asks for heat, SAT controlling, or a user CS= of 8 C or more in force keep the guard out; SAT or such a CS= taking over ends it without
a CS=0. A thermostat that asks for no heat, and a user CS= below 8 C, do not keep it out (TASK-3772).

Nothing is re-implemented: the test cuts the real block from src/OTGW-firmware/SATcontrol.ino (the types between the satFrostTypes markers in SATtypes.h, and from the SAT_FROST_ON_C
constant to the '// --- satFrostGuard end' marker: satFrostGuardStep(), satFrostUserCsInForce(), satFrostGuardDecide()) and
compiles it with a stub SAT_CS_REPEAT_MS (30 s, SATcontrol.ino). The glue satFrostGuardService() (the room source, the command
queue, the debug lines) is not compiled here; the bench covers it.

Red on the code before TASK-3021 (the block does not exist: the gateway never asks for heat with SAT off and no thermostat),
green on the fix. The TASK-3772 cases do not compile against the code before it (new inputs); the behaviour itself is shown red on the old
code by tests/test_sat_frost_thermostat_3772.py. Run: python tests/test_sat_frost_guard.py
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SAT_INO = HERE.parent / "src" / "OTGW-firmware" / "SATcontrol.ino"
TYPES_H = HERE.parent / "src" / "OTGW-firmware" / "SATtypes.h"   # SatFrostAction, SatFrostIn

PRE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <cmath>
static const uint32_t SAT_CS_REPEAT_MS = 30000UL;
@CODE@
static const char* name(SatFrostAction a) {
  switch (a) { case SAT_FROST_ENTER: return "enter"; case SAT_FROST_REPEAT: return "repeat";
               case SAT_FROST_RELEASE: return "release"; case SAT_FROST_DROP: return "drop"; default: return "none"; }
}
int main(int argc, char** argv) {
  const char* sc = argv[1];
  if (!strcmp(sc, "step")) {            // the hysteresis alone: active room
    const bool active = atoi(argv[2]) != 0;
    const float room = !strcmp(argv[3], "nan") ? NAN : (float)atof(argv[3]);
    printf("%d\n", satFrostGuardStep(active, room) ? 1 : 0);
    return 0;
  }
  if (!strcmp(sc, "usercs")) {          // seen value ageMs
    printf("%d\n", satFrostUserCsInForce(atoi(argv[2]) != 0, (float)atof(argv[3]), (uint32_t)atol(argv[4])) ? 1 : 0);
    return 0;
  }
  if (!strcmp(sc, "userlow")) {         // seen value
    printf("%d\n", satFrostUserCsLow(atoi(argv[2]) != 0, (float)atof(argv[3])) ? 1 : 0);
    return 0;
  }
  if (!strcmp(sc, "asks")) {            // connected statusSeen chOn setpointSeen setpoint
    printf("%d\n", satFrostThermostatAsks(atoi(argv[2]) != 0, atoi(argv[3]) != 0, atoi(argv[4]) != 0, atoi(argv[5]) != 0,
                                           (float)atof(argv[6])) ? 1 : 0);
    return 0;
  }
  if (!strcmp(sc, "state")) {           // guard-on-now room mayAct otherOwner thermostatAsks
    SatFrostIn st = {};
    st.room           = !strcmp(argv[3], "nan") ? NAN : (float)atof(argv[3]);
    st.mayAct         = atoi(argv[4]) != 0;
    st.otherOwner     = atoi(argv[5]) != 0;
    st.thermostatAsks = atoi(argv[6]) != 0;
    static const char* const names[] = {"off", "active", "active_no_room", "ready", "no_room"};
    printf("%s\n", names[satFrostGuardStateOf(atoi(argv[2]) != 0, st)]);
    return 0;
  }
  // decide: active room mayAct thermostatAsks otherOwner sinceSendMs sinceRoomMs userLowCs csReplaced satControls fault hold
  SatFrostIn in = {};
  in.satControls = argc > 11 && atoi(argv[11]) != 0;
  in.fault       = argc > 12 && atoi(argv[12]) != 0;
  in.hold        = argc > 13 && atoi(argv[13]) != 0;
  in.userLowCs   = argc > 9 && atoi(argv[9]) != 0;
  in.csReplaced  = argc > 10 && atoi(argv[10]) != 0;
  in.sinceRoomMs = argc > 8 ? (uint32_t)strtoul(argv[8], nullptr, 10) : 0;
  in.active      = atoi(argv[2]) != 0;
  in.room        = !strcmp(argv[3], "nan") ? NAN : (float)atof(argv[3]);
  in.mayAct      = atoi(argv[4]) != 0;
  in.thermostatAsks = atoi(argv[5]) != 0;
  in.otherOwner  = atoi(argv[6]) != 0;
  in.sinceSendMs = (uint32_t)atol(argv[7]);
  printf("%s\n", name(satFrostGuardDecide(in)));
  return 0;
}
"""


def cut_block(src):
    src = src.replace("\r\n", "\n")
    a = src.index("static const float    SAT_FROST_ON_C")
    b = src.index("// --- satFrostGuard end", a)
    types = TYPES_H.read_text(encoding="utf-8").replace("\r\n", "\n")
    ta = types.index("// --- satFrostTypes begin")
    tb = types.index("// --- satFrostTypes end", ta)
    return types[ta:tb] + "\n" + src[a:b]


class FrostGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="sat_frost_"))
        cpp = cls.d / "frost.cpp"
        cpp.write_text(PRE.replace("@CODE@", cut_block(SAT_INO.read_text(encoding="utf-8"))), encoding="utf-8")
        cls.exe = compile_cpp(cpp, cls.d / "frost.exe")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def run_exe(self, *args):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        return subprocess.run([str(self.exe), *[str(a) for a in args]], capture_output=True, text=True,
                              check=True).stdout.strip()

    def decide(self, active, room, may=1, asks=0, other=0, since=0, since_room=0, user_low=0, replaced=0, sat=0, fault=0, hold=0):
        return self.run_exe("decide", active, room, may, asks, other, since, since_room, user_low, replaced, sat, fault, hold)

    # AC1: SAT off, no thermostat, room <= 6.0 -> CS=30 + CH=1; >= 7.0 -> back to CH off (CS=0)
    def test_cold_room_without_thermostat_enters(self):
        self.assertEqual(self.decide(0, 5.0), "enter")
        self.assertEqual(self.decide(0, 6.0), "enter")

    def test_between_the_thresholds_keeps_the_state(self):
        self.assertEqual(self.decide(0, 6.5), "none")            # not yet on
        self.assertEqual(self.decide(1, 6.5, since=1000), "none")  # on, repeat not due
        self.assertEqual(self.decide(1, 6.9, since=30000), "repeat")

    def test_warm_room_releases(self):
        self.assertEqual(self.decide(1, 7.0, since=1000), "release")
        self.assertEqual(self.decide(0, 7.0), "none")

    # TASK-3772 AC2: a thermostat that asks for heat -> no frost demand; one that starts asking while the guard is on ends it with CS=0
    def test_thermostat_that_asks_for_heat_keeps_it_out(self):
        self.assertEqual(self.decide(0, 4.0, asks=1), "none")
        self.assertEqual(self.decide(1, 4.0, asks=1), "release")

    # ADR-379 point 1: CH enable on and a setpoint above 10.0 C; not known yet counts as asking
    def test_when_a_thermostat_asks_for_heat(self):
        for connected, status, ch, sp_seen, sp, want in (
                (1, 1, 1, 1, 10.1, "1"), (1, 1, 1, 1, 10.0, "0"), (1, 1, 1, 1, 0.0, "0"), (1, 1, 0, 1, 45.0, "0"),
                (1, 0, 0, 1, 0.0, "1"), (1, 1, 0, 0, 0.0, "1"), (0, 1, 1, 1, 45.0, "0"), (0, 0, 0, 0, 0.0, "0")):
            self.assertEqual(self.run_exe("asks", connected, status, ch, sp_seen, sp), want, (connected, status, ch, sp_seen, sp))

    # ADR-379 point 5: a user CS= below 8 C overrules the thermostat, and the guard overrules it
    def test_a_user_cs_below_8_does_not_keep_it_out(self):
        self.assertEqual(self.decide(0, 4.0, asks=1, user_low=1), "enter")
        self.assertEqual(self.decide(1, 4.0, asks=1, user_low=1, since=1000), "none")
        self.assertEqual(self.decide(1, 7.0, asks=1, user_low=1, since=1000), "release")
        for seen, value, want in ((1, 7.9, "1"), (1, 0.5, "1"), (1, 8.0, "0"), (1, 0, "0"), (0, 5, "0")):
            self.assertEqual(self.run_exe("userlow", seen, value), want, (seen, value))

    # a user CS= that took the place of our CS=30 is answered at the next evaluation, not after 30 s
    def test_a_replaced_cs30_is_sent_again_at_once(self):
        self.assertEqual(self.decide(1, 5.0, since=1000, replaced=1), "repeat")
        self.assertEqual(self.decide(1, 7.0, since=1000, replaced=1), "release")
        self.assertEqual(self.decide(0, 6.5, since=1000, replaced=1), "none")

    # ADR-379 point 6: what the page says
    def test_the_state_for_the_page(self):
        for on, room, may, other, asks, want in (
                (1, 5.0, 1, 0, 0, "active"), (1, "nan", 1, 0, 0, "active_no_room"), (0, 18.0, 1, 0, 0, "ready"), (0, 18.0, 1, 0, 1, "ready"),
                (0, "nan", 1, 0, 0, "no_room"), (0, "nan", 1, 0, 1, "no_room"), (0, 18.0, 0, 0, 0, "off"), (0, "nan", 0, 0, 0, "off"),
                (0, 18.0, 1, 1, 0, "off"), (0, "nan", 1, 1, 0, "off")):
            self.assertEqual(self.run_exe("state", on, room, may, other, asks), want, (on, room, may, other, asks))

    # AC3: no room temperature known -> the guard does not start. ADR-379 point 8 (TASK-3771): a guard that is on goes on for 5 h 55 min
    def test_no_room_temperature(self):
        limit = (6 * 60 - 5) * 60 * 1000
        self.assertEqual(self.decide(0, "nan"), "none")
        self.assertEqual(self.decide(1, "nan", since=1000, since_room=limit - 1), "none")
        self.assertEqual(self.decide(1, "nan", since=30000, since_room=limit - 1), "repeat")
        self.assertEqual(self.decide(1, "nan", since=1000, since_room=limit), "release")
        self.assertEqual(self.decide(1, "nan", asks=1, since_room=1000), "release")
        self.assertEqual(self.decide(1, "nan", may=0, since_room=1000), "release")
        self.assertEqual(self.decide(1, "nan", other=1, since_room=1000), "drop")

    def test_while_sat_controls_only_the_state_changes(self):       # ADR-381 points 5, 6 and 8 (TASK-3780)
        self.assertEqual(self.decide(0, 6.0, sat=1), "enter")
        self.assertEqual(self.decide(0, 6.1, sat=1), "none")
        self.assertEqual(self.decide(1, 6.9, sat=1, since=99999, replaced=1), "none")    # no repeat: SAT sends
        self.assertEqual(self.decide(1, 7.0, sat=1), "drop")                             # no CS=0: SAT sends its own values
        self.assertEqual(self.decide(0, 5.0, sat=1, asks=1), "enter")                    # what the thermostat asks does not count
        self.assertEqual(self.decide(1, 5.0, sat=1, asks=1), "none")
        self.assertEqual(self.decide(1, 5.0, sat=1, fault=1), "drop")
        self.assertEqual(self.decide(0, 5.0, sat=1, fault=1), "none")
        self.assertEqual(self.decide(1, 5.0, sat=1, may=0), "drop")                      # monitor mode
        limit = 21300000                                                                 # six hours minus the age of a reading, as with SAT off (TASK-3772)
        self.assertEqual(self.decide(1, "nan", sat=1, since_room=limit - 1), "none")
        self.assertEqual(self.decide(1, "nan", sat=1, since_room=limit), "drop")

    def test_when_nobody_can_send_the_state_stays(self):            # a hand-back waits, or SAT has had no tick yet
        for sat in (0, 1):
            self.assertEqual(self.decide(0, 5.0, sat=sat, hold=1), "none")
            self.assertEqual(self.decide(1, 5.0, sat=sat, hold=1, since=99999), "none")
            self.assertEqual(self.decide(1, 7.5, sat=sat, hold=1), "none")

    def test_a_fault_counts_only_while_sat_controls(self):
        self.assertEqual(self.decide(0, 5.0, fault=1), "enter")

    def test_a_user_cs_owns_the_setpoint(self):
        self.assertEqual(self.decide(0, 4.0, other=1), "none")
        self.assertEqual(self.decide(1, 4.0, other=1), "drop")    # no CS=0: their setpoint stays

    def test_boot_grace_and_monitor_mode_wait(self):
        self.assertEqual(self.decide(0, 4.0, may=0), "none")

    def test_step_hysteresis(self):
        self.assertEqual(self.run_exe("step", 0, 6.0), "1")
        self.assertEqual(self.run_exe("step", 1, 6.99), "1")
        self.assertEqual(self.run_exe("step", 1, 7.0), "0")
        self.assertEqual(self.run_exe("step", 1, "nan"), "0")

    def test_user_cs_in_force(self):
        self.assertEqual(self.run_exe("usercs", 0, 40, 0), "0")
        self.assertEqual(self.run_exe("usercs", 1, 40, 129999), "1")
        self.assertEqual(self.run_exe("usercs", 1, 40, 130000), "0")   # expired, not repeated
        self.assertEqual(self.run_exe("usercs", 1, 8.0, 0), "1")
        self.assertEqual(self.run_exe("usercs", 1, 7.9, 0), "0")       # below 8 C asks for no heat, so it does not keep the guard out (ADR-379 point 5)
        self.assertEqual(self.run_exe("usercs", 1, 0, 0), "0")         # CS=0 released it


class FrostGuardWiring(unittest.TestCase):
    """Static checks on the glue that is not compiled above."""

    def setUp(self):
        self.sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_service_runs_every_pass_also_with_sat_off(self):
        i = self.sat.index("void satControlLoop()\n{")
        body = self.sat[i:self.sat.index("\n}\n", i)]
        self.assertIn("satControlLoopRun();\n  satFrostGuardService();", body)

    def test_room_source_is_measured_only_and_keeps_room_src(self):
        i = self.sat.index("static float satFrostRoomTemp(uint8_t* srcOut)")
        body = self.sat[i:self.sat.index("\n}\n", i)]
        self.assertNotIn("satGetRoomTemp", body)
        self.assertNotIn("bSimulation", body)
        self.assertIn("_sat_roomSrc = keepSrc;", body)

    def test_guard_commands_are_own_and_outside_the_sat_cs_cache(self):
        i = self.sat.index("static void satFrostGuardService()")
        body = self.sat[i:self.sat.index("\n}\n", i)]
        self.assertNotIn("satSendCS", body)
        self.assertNotIn("fLastSentCS", body)
        self.assertEqual(body.count("satFrostSendHeat()"), 2)      # start and repeat: CH=1 goes with every CS=30 (ADR-379 point 9)
        self.assertIn('if (satFrostSend("CS=30.0") && satFrostSend("CH=1")) return true;', self.sat)
        self.assertIn('char cmd[12] = "CS=0";', body)

    def test_external_cs_is_noted_in_the_queue(self):
        core = (HERE.parent / "src" / "OTGW-firmware" / "OTGW-Core.ino").read_text(encoding="utf-8")
        self.assertIn("satNoteExternalCS(v);", core)



class FrostGuardDecidedPoints(unittest.TestCase):
    """One test per point of the register (entries 460, 461, 485) and per implementation choice (marked as such)."""

    def setUp(self):
        self.sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    # entry 485: fixed 6 C on, 7 C off, no setting
    def test_thresholds_are_fixed_6_and_7(self):
        self.assertRegex(self.sat, r"static const float\s+SAT_FROST_ON_C\s+= 6\.0f;")
        self.assertRegex(self.sat, r"static const float\s+SAT_FROST_OFF_C\s+= 7\.0f;")

    def test_no_setting_for_the_frost_guard(self):
        root = HERE.parent / "src" / "OTGW-firmware"
        for name in ("settingStuff.ino", "OTGW-firmware.h", "SATtypes.h", "SATsettings.h"):
            p = root / name
            if not p.exists():
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            # the guard's state flag in the SAT state struct is allowed; a threshold or enable setting is not
            self.assertNotRegex(text, r"(?i)\b(f|b|i)Frost(Threshold|Guard(Enable|On|Min|Max)|Temp|On|Off)\b", name)
            self.assertNotRegex(text, r"(?i)frost_?(threshold|enable|min|max)", name)

    # entries 460/461: both boards through the command queue, CS=30 + CH=1, release CS=0
    def test_both_boards_use_the_command_queue_with_cs30_ch1_and_release_cs0(self):
        i = self.sat.index("static bool satFrostSend(")
        self.assertIn("addCommandToQueue(", self.sat[i:i + 200])
        j = self.sat.index("static void satFrostGuardService()")
        body = self.sat[j:self.sat.index("\n}\n", j)]
        self.assertEqual(body.count("satFrostSendHeat()"), 2)      # start and repeat: CH=1 goes with every CS=30 (ADR-379 point 9)
        self.assertIn('if (satFrostSend("CS=30.0") && satFrostSend("CH=1")) return true;', self.sat)
        self.assertIn('char cmd[12] = "CS=0";', body)
        self.assertNotIn("OTD", body)          # no board-specific path: the queue serves both
        self.assertNotIn("PICreturn", body)

    # ADR-381 (entry 700, replaces entry 460 here): with SAT controlling the guard only keeps its state
    def test_sat_owning_the_setpoint_is_an_input_of_the_guard(self):
        j = self.sat.index("static void satFrostGuardService()")
        body = self.sat[j:self.sat.index("\n}\n", j)]
        self.assertIn("satOwnsControlSetpoint()", body)

    # ADR-379 points 1 and 2: connected = the bus thermostat state; what it asks comes from its own frames
    def test_the_thermostat_input_uses_its_own_frames(self):
        j = self.sat.index("static void satFrostGuardService()")
        body = self.sat[j:self.sat.index("\n}\n", j)]
        self.assertIn("satFrostThermostatAsks(state.otBus.bThermostatState, _sat_frostTh.statusSeen", body)
        self.assertIn("in.thermostatAsks = asks;", body)
        self.assertNotIn("OTcurrentSystemState", body)   # those can hold what the gateway sent instead (CS=, RT=)

    # entry 460: no room temperature -> nothing (decide, hysteresis and the room source returning NAN)
    def test_no_room_temperature_means_nothing_at_all(self):
        i = self.sat.index("static float satFrostRoomTemp(uint8_t* srcOut)")
        body = self.sat[i:self.sat.index("\n}\n", i)]
        self.assertIn("return *srcOut ? v : NAN;", body)
        self.assertNotIn("satThermostatRoomTemp", body)

    # ADR-379 point 4: the chosen source, then BLE, external, thermostat; no averaged areas
    def test_room_chain_is_ble_external_thermostat(self):
        i = self.sat.index("static float satFrostRoomTemp(uint8_t* srcOut)")
        body = self.sat[i:self.sat.index("\n}\n", i)]
        self.assertIn("{ settings.sat.iRoomSource, SAT_ROOMSRC_BLE, SAT_ROOMSRC_EXTERNAL, SAT_ROOMSRC_THERMOSTAT }", body)
        self.assertNotIn("SAT_ROOMSRC_AREAS", body)

    # implementation choices, each marked in the code as ours
    def test_implementation_choices_are_marked_as_such(self):
        self.assertIn("Implementation choices (NOT in the register; ours, TASK-3021)", self.sat)
        for word in ("monitor mode", "60 s grace", "130 s", "hand-back", "5 s", "about every 30 s"):
            self.assertIn(word, self.sat[self.sat.index("Implementation choices (NOT in the register"):][:900])

    def test_boot_grace_user_cs_window_and_eval_period_values(self):
        self.assertRegex(self.sat, r"SAT_FROST_BOOT_GRACE_MS\s+= 60000UL")
        self.assertRegex(self.sat, r"SAT_FROST_USER_CS_MS\s+= 130000UL")
        self.assertRegex(self.sat, r"SAT_FROST_EVAL_MS\s+= 5000UL")

    def test_monitor_mode_flashing_and_pending_handback_block_it(self):
        j = self.sat.index("static void satFrostGuardService()")
        body = self.sat[j:self.sat.index("\n}\n", j)]
        for part in ("in.hold        = _sat_releasePending ||", "bootGraceOver", "!monitorMode", "!isFlashing()"):
            self.assertIn(part, body)
        self.assertIn("bootGraceOver = satOn ? satBootSilenceOver() : platformUptimeSeconds() >= SAT_FROST_BOOT_GRACE_MS / 1000UL;", body)   # TASK-3786

    def test_cs30_repeats_at_the_sat_cs_period_not_before(self):
        fg = FrostGuard
        fg.setUpClass()
        try:
            t = fg("test_cold_room_without_thermostat_enters")
            self.assertEqual(t.decide(1, 5.0, since=29999), "none")
            self.assertEqual(t.decide(1, 5.0, since=30000), "repeat")
        finally:
            fg.tearDownClass()


OWNER_PRE = PRE.replace("  const char* sc = argv[1];", """  const char* sc = argv[1];
  if (!strcmp(sc, "chain")) {           // satOwns handedBack userCs active room mayAct thermostat sinceSendMs
    SatFrostIn in = {};
    in.satControls = satFrostOwnerInput(atoi(argv[2]) != 0, atoi(argv[3]) != 0);
    in.otherOwner  = atoi(argv[4]) != 0;
    in.active      = atoi(argv[5]) != 0;
    in.room        = (float)atof(argv[6]);
    in.mayAct      = atoi(argv[7]) != 0;
    in.thermostatAsks = atoi(argv[8]) != 0;
    in.sinceSendMs = (uint32_t)atol(argv[9]);
    printf("%s\\n", name(satFrostGuardDecide(in)));
    return 0;
  }""", 1)


class FrostGuardHandBack(unittest.TestCase):
    """TASK-3336 (ADR-334, entries 608/609): SAT controls when it is 'enabled and not handed back'; a user CS= in force is an input of its own.
    The pure owner function and the real decision are compiled from the marked block; the glue line is a source guard.
    Case 2 (the flow hand-back flag of TASK-3036) is proved on the real control loop in tests/test_sat_frost_flow_handback_3336.py; the glue
    line that feeds both hand-back flags to the owner function is pinned below."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="sat_frost_owner_"))
        cpp = cls.d / "owner.cpp"
        cpp.write_text(OWNER_PRE.replace("@CODE@", cut_block(SAT_INO.read_text(encoding="utf-8"))), encoding="utf-8")
        cls.exe = compile_cpp(cpp, cls.d / "owner.exe")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def chain(self, sat_owns, handed_back, user_cs, active, room, may=1, asks=0, since=0):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        return subprocess.run([str(self.exe), "chain", *[str(a) for a in (sat_owns, handed_back, user_cs, active, room, may,
                              asks, since)]], capture_output=True, text=True, check=True).stdout.strip()

    def test_case1_outside_handback_without_thermostat_enters(self):       # AC1
        self.assertEqual(self.chain(1, 1, 0, 0, 5.9), "enter")

    def test_case3_a_thermostat_on_the_bus_blocks_it(self):                # AC3
        self.assertEqual(self.chain(1, 1, 0, 0, 5.9, asks=1), "none")

    def test_case4_sat_controlling_the_guard_goes_on_too(self):            # AC4 as changed by ADR-381 (TASK-3780): it was "none"
        self.assertEqual(self.chain(1, 0, 0, 0, 5.9), "enter")

    def test_case5_the_handback_ends_and_the_guard_stays_on(self):         # AC5 as changed by ADR-381 point 8: it was "drop"
        self.assertEqual(self.chain(1, 1, 0, 1, 5.9, since=1000), "none")
        self.assertEqual(self.chain(1, 0, 0, 1, 5.9, since=1000), "none")
        self.assertEqual(self.chain(1, 0, 0, 1, 7.0, since=1000), "drop")

    def test_case6_a_pending_release_gives_no_action(self):                # AC6
        self.assertEqual(self.chain(1, 1, 0, 0, 5.9, may=0), "none")

    def test_a_user_cs_in_force_still_owns_during_a_handback(self):
        self.assertEqual(self.chain(1, 1, 1, 0, 5.9), "none")
        self.assertEqual(self.chain(1, 1, 1, 1, 5.9), "drop")

    def test_sat_off_is_unchanged(self):
        self.assertEqual(self.chain(0, 0, 0, 0, 5.9), "enter")
        self.assertEqual(self.chain(0, 1, 0, 0, 5.9), "enter")

    def test_the_glue_feeds_the_owner_function_with_the_hand_back_flags(self):      # ADR-334: handed back = outside OR flow temperature missing; TASK-3780: OR a safety stop
        sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        j = sat.index("static void satFrostGuardService()")
        body = sat[j:sat.index("\n}\n", j)]
        self.assertIn("satFrostOwnerInput(satOn, state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing || state.sat.bConfirmHandedBack || state.sat.bSafetyTripped)", body)
        self.assertIn("satFrostUserCsInForce(", body)
        self.assertEqual(body.count("bOtLinkLost"), 1)   # ADR-334 OQ5: a lost link is not a hand-back; it only takes "on" off the page (TASK-3780)

    def test_drop_sends_no_command(self):
        sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        j = sat.index("    case SAT_FROST_DROP:")
        branch = sat[j:sat.index("      break;", j)]
        self.assertNotIn("satFrostSend", branch)

    def test_owner_function_and_its_callers_are_untouched(self):             # AC7 part: satOwnsControlSetpoint() keeps its body
        sat = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        j = sat.index("bool satOwnsControlSetpoint()")
        self.assertIn("return satIsEnabled();", sat[j:j + 160])


if __name__ == "__main__":
    unittest.main()
