#!/usr/bin/env python3
"""TASK-3036 AC1: SAT hands control back when the boiler flow temperature (MsgID 25) is not fresh.

Register entries 471 (point 2) and 472 (Q-471a = A, 2026-11-22), ADR-333 (Proposed): a flow temperature that
satFlowFeedClass() does not class as fresh (Data-Invalid for 60 s, Unknown-DataID, no valid sample for 60 s) makes SAT
send the entry-47 hand-back once (CS=0, CH=1, MM=T) and stay quiet; the first pass with a fresh flow takes SAT back
in the mode it had (entries 471, 472, 622 to 624, 626; ADR-333, ADR-338): from PWM the paused PWM continues, from continuous it is
the normal start. That resume is pinned on the whole control loop in tests/test_sat_flow_resume_3036.py (this harness has no PWM schedule).
ONE 60 s limit: it is the one inside satFlowFeedClass() (SAT_FLOW_VALID_MS), no second timer.
Before this task the rule was "keep control" (entries 218/241): PWM idle and the continuous setpoint.

Nothing is re-implemented. The harness of tests/test_sat_restart_quiet.py compiles the real satRestartStep(), satDisable(),
the senders and the control-loop gate span from SATcontrol.ino; this file adds the real SATboilerFeed.h and the real
satFlowFeedClass() slice, and drives the feed the way processOT() does (satFeedNote() once per second).

Not executed here: processOT() itself (it stamps the feed; covered by the SATboilerFeed tests), the control tick (a
stand-in sends CS/MM/CH when the gate lets it through), status JSON and MQTT publishing (source guards only), and the
boot case "ID25 never received" (ADR-333 exception, our interpretation: not pinned until it is built).

Run: python tests/test_sat_flow_missing_handback_3036.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_restart_quiet as rq  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", SRC / "SATcontrol.ino"))

MAIN = r"""
static unsigned g_pmSeen = 0, g_pmAnswerAt = 0;
int main(int argc, char** argv) {
  const char* sc = argv[1];
  const unsigned endS = (unsigned)atoi(argv[2]);
  const long long wall0 = 1800000000LL;
  FILE* f = fopen("sat_pid_state.json", "wb");   // a valid restored state: the boot sends nothing, SAT takes over
  fprintf(f, "{\"i\":1.5000,\"d\":0.0000,\"rd\":0.0000,\"err\":0.20,\"ts\":%lld,\"ot\":7.50,\"ots\":%lld}", wall0 - 120, wall0 - 600);
  fclose(f);
  g_ms = 1000;
  bootInit();
  for (; g_ms / 1000 < endS; g_ms += 1000) {
    const unsigned t = g_ms / 1000;
    g_now = wall0 + t;
    state.otBus.iBoilerLastSeenMs = g_ms;
    state.sat.bExternalOutdoorValid = true; state.sat.iExternalOutdoorLastMs = g_ms; state.sat.fExternalOutdoor = 4.0f;
    // the flow feed, one boiler reply per second
    bool valid = true;
    if (!strcmp(sc, "invalid"))    valid = t <= 5;                     // valid until 5 s, then Data-Invalid for good
    if (!strcmp(sc, "short_gap"))  valid = !(t >= 5 && t < 35);        // 30 s of Data-Invalid, then valid again
    if (!strcmp(sc, "resume"))     valid = t <= 5 || t >= 100;         // Data-Invalid from 6 s to 99 s
    if (!strcmp(sc, "flap"))       valid = (t % 70) < 2;               // an answer every 70 s: 68 s of silence, longer than the 60 s limit
    if (!strcmp(sc, "fault_invalid") || !strcmp(sc, "fault_clears")) valid = t <= 5;   // flow Data-Invalid from 6 s, as "invalid"
    // entry 623 / ADR-333 OQ6: the boiler fault bit (MsgID 0 slave status bit 0) is set the whole run, or until 99 s
    OTcurrentSystemState.SlaveStatus = (!strcmp(sc, "fault_invalid") || (!strcmp(sc, "fault_clears") && t < 100)) ? 1 : 0;
    if (!strcmp(sc, "unsupported")) { g_unsupported25 = true; }
    const bool pmBoard = !strcmp(sc, "pm25board") || !strcmp(sc, "pm25_after_loss");
    if (pmBoard) {                            // PIC board, the thermostat never reads MsgID 25, an alternative slot is on the bus
      state.otBus.pm25.slotMs = satFeedStamp(g_ms);
    }
    const bool pmAnswered = g_pmAnswerAt != 0 && t >= g_pmAnswerAt;     // the boiler answers SAT's own PM=25 two seconds after it was sent
    if (!strcmp(sc, "never")) {}                                 // ID25 never received since boot: no feed note at all
    else if (pmBoard) { if (pmAnswered || (!strcmp(sc, "pm25_after_loss") && t <= 5)) { satFeedNote(state.otBus.feedTboiler, SatFeedEvent::Valid, g_ms); OTcurrentSystemState.Tboiler = 50.0f; } }
    else if (!strcmp(sc, "unsupported")) satFeedNote(state.otBus.feedTboiler, SatFeedEvent::UnknownDataId, g_ms);
    else if (valid) { satFeedNote(state.otBus.feedTboiler, SatFeedEvent::Valid, g_ms); OTcurrentSystemState.Tboiler = 50.0f; }
    else satFeedNote(state.otBus.feedTboiler, SatFeedEvent::DataInvalid, g_ms);
    if (prePass()) {                                                    // control tick stand-in
      state.sat.bActive = true;
      satSendCS(40.0f - 4.0f);
      satSendMM(100);
      satSendCH(1);
    }
    if (state.sat.iPm25Sent > g_pmSeen) { g_pmSeen = state.sat.iPm25Sent; g_pmAnswerAt = t + 2; }
  }
  printf("END pm25sent=%u\n", (unsigned)state.sat.iPm25Sent);
  printf("END handbacks=%u\n", (unsigned)state.sat.iFlowHandBacks);
  printf("END flowmissing=%d\n", (int)state.sat.bFlowTempMissing);
  return 0;
}
"""


def real_pm25(cpp: str, src: str) -> str:
    """Swap the restart harness's empty satPm25PollStep() for the real one, with the real SATpm25Poll.h decision (TASK-3036 deadlock)."""
    hdr = (SRC / "SATpm25Poll.h").read_text(encoding="utf-8").replace("\r\n", "\n").replace("#pragma once", "").replace("#include <stdint.h>", "")
    hdr = hdr.replace('#include "SATboilerFeed.h"', "")
    m = re.search(r"^static uint32_t _sat_pm25SentMs.*?^static void satPm25PollStep\(\)\n\{.*?^\}\n", src, re.S | re.M)
    step = m.group(0)
    own_decl = "static bool     _sat_pm25Unanswered = false;  // the last PM=25 went unanswered and no valid flow sample came since\n"
    assert own_decl in step, "the slice declares _sat_pm25Unanswered; the harness stub already does"
    step = step.replace(own_decl, "")
    stub = "static void satPm25PollStep() {}   // TASK-1653: own PM=25 is tested in test_sat_pm25_poll.py\n"
    decl = "static bool _sat_pm25Unanswered = false;   // TASK-1653: satDisable() resets it\n"
    assert stub in cpp and decl in cpp and "struct OtBusState { SatBoilerFeed feedTboiler;" in cpp
    cpp = cpp.replace(stub, "", 1)
    cpp = cpp.replace("struct OtBusState { SatBoilerFeed feedTboiler;",
                      hdr + "\nstruct OtBusState { SatPm25Bus pm25; bool bGatewayModeKnown = true, bGatewayMode = true; SatBoilerFeed feedTboiler;", 1)
    cpp = cpp.replace("bPm25NoSlot=false;", "bPm25NoSlot=false; uint32_t iPm25Sent=0, iPm25Answered=0, iPm25Unanswered=0;", 1)
    stubs = "static uint32_t platformUptimeSeconds() { return millis() / 1000UL; }\nstatic bool picPrioSlotBusy() { return false; }\nstatic bool pmChainBusy() { return false; }\n"
    cpp = cpp.replace(decl, decl + stubs, 1)
    assert "// --- satRestart begin" in cpp   # satRestartStep() now calls satPm25PollStep(): the real one goes in front of it
    return cpp.replace("// --- satRestart begin", step + "// --- satRestart begin", 1)


def build_cpp(src: str) -> str:
    cpp = real_pm25(rq.build_cpp(src), src)   # the restart harness, with the real SATboilerFeed.h and satFlowFeedClass() (TASK-3036)
    return cpp[:cpp.index("int main(int argc")] + MAIN


class Harness:
    exe = None
    dir = None

    @classmethod
    def setup(cls):
        if cls.exe is not None or cls.dir is not None:
            return
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        cpp = d / "t.cpp"
        cpp.write_text(build_cpp(SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "t.exe")


COUNT = [0]


def run(sc, end_s):
    Harness.setup()
    if not Harness.exe:
        raise unittest.SkipTest("no host C++ compiler")
    cwd = tempfile.mkdtemp(dir=Harness.dir.name)
    out = subprocess.run([str(Harness.exe), sc, str(end_s)], capture_output=True, text=True, check=True, cwd=cwd).stdout
    cmds = []
    for line in out.splitlines():
        m = re.match(r"^(\d+) (\S+)$", line)
        if m:
            cmds.append((int(m.group(1)), m.group(2)))
    COUNT[0] = int(re.search(r"END handbacks=(\d+)", out).group(1))   # state.sat.iFlowHandBacks of the run
    flag = re.search(r"END flowmissing=(\d)", out)
    return cmds, int(flag.group(1)) if flag else None


def handbacks(cmds):
    """Times of the hand-back: a CS=0 followed by CH=1 and MM=T in the same second."""
    return [t for t, c in cmds if c == "CS=0"]


def own_sends(cmds, after=0):
    return [(t, c) for t, c in cmds if t > after and c.startswith("CS=") and c != "CS=0"]


class FlowMissingHandBack(unittest.TestCase):
    def test_fresh_flow_never_hands_back(self):
        cmds, flag = run("ok", 200)
        self.assertEqual(handbacks(cmds), [])
        self.assertTrue(own_sends(cmds, 10), "SAT controls while the flow is fresh")
        self.assertEqual(flag, 0)

    def test_data_invalid_for_60_s_hands_back_once_at_the_first_pass_the_class_is_not_fresh(self):
        # last valid sample at 5 s; satFlowFeedClass() is fresh while age < 60 s, so the first not-fresh pass is 65 s
        cmds, flag = run("invalid", 200)
        hb = handbacks(cmds)
        self.assertEqual(hb, [65], f"one hand-back at 65 s (the 60 s of the feed class, no second timer): {cmds}")
        sec = [c for t, c in cmds if t == 65]
        self.assertEqual(sec[:3], ["CS=0", "CH=1", "MM=T"])
        self.assertEqual(own_sends(cmds, 65), [], "SAT sends nothing of its own after the hand-back")
        self.assertEqual(flag, 1)

    def test_no_hand_back_before_the_60_s_are_over(self):
        cmds, _ = run("invalid", 65)    # ends before the pass at 65 s
        self.assertEqual(handbacks(cmds), [])

    def test_a_short_gap_under_60_s_does_not_hand_back(self):
        cmds, flag = run("short_gap", 200)
        self.assertEqual(handbacks(cmds), [])
        self.assertEqual(flag, 0)

    def test_a_valid_flow_resumes_and_a_second_period_would_hand_back_again_only_once_per_period(self):
        cmds, flag = run("resume", 200)
        self.assertEqual(handbacks(cmds), [65], cmds)
        self.assertTrue(own_sends(cmds, 100), "SAT takes control back at the first fresh pass")
        self.assertEqual(own_sends(cmds, 65)[0][0] >= 100, True, "nothing of SAT's own between hand-back and resume")
        self.assertEqual(flag, 0)

    def test_a_flow_that_comes_and_goes_counts_every_hand_back(self):
        # an answer every 70 s against the 60 s limit: hand-back, resume, hand-back, ... The count is what bench and field read
        # (telnet narration "hand-back N since boot"); there is no hysteresis here, that is Sergeant D's design (ADR-333).
        cmds, flag = run("flap", 300)
        hb = handbacks(cmds)
        self.assertGreaterEqual(len(hb), 3, cmds)
        self.assertEqual(COUNT[0], len(hb), "the counter equals the number of hand-backs sent")
        self.assertEqual([hb[i + 1] - hb[i] for i in range(len(hb) - 1)], [70] * (len(hb) - 1), "one hand-back per 70 s period")
        for t in hb:
            self.assertTrue(own_sends(cmds, t), "SAT resumed between the hand-backs")
        cmds, _ = run("ok", 300)
        self.assertEqual(COUNT[0], 0, "a steady flow never counts")

    def test_boot_without_any_id25_reply_waits_for_sats_own_pm25_before_it_counts_as_missing(self):
        # ADR-333 exception, our interpretation: NeverReceived is not fresh, but the count is 360 s from the boot (SAT_FLOW_NEVER_GRACE_MS)
        cmds, flag = run("never", 360)
        self.assertEqual(handbacks(cmds), [], "no hand-back before SAT's own PM=25 had its chance")
        cmds, flag = run("never", 420)
        self.assertEqual(handbacks(cmds), [361], cmds)
        self.assertEqual(flag, 1)

    def test_unknown_dataid_hands_back_at_once_and_never_takes_over(self):
        cmds, flag = run("unsupported", 200)
        hb = handbacks(cmds)
        self.assertEqual(len(hb), 1, cmds)
        self.assertLess(hb[0], 10)
        self.assertEqual(own_sends(cmds, hb[0]), [])
        self.assertEqual(flag, 1)


class FaultFirst(unittest.TestCase):
    # A fault that appears DURING a hand-back ends it (TASK-3386, ADR-344): tests/test_sat_fault_after_handback_3386.py.
    """Entry 623 (Q-FAULTSTOP1 = A, release 2.0.0 by entry 625): while the boiler fault bit is set there is no hand-back for a missing flow;
    the fault stop of satControlLoopRun() (CS=10, CH=0, TASK-3328) acts instead. Without this the flow gate of satRestartStep()
    returns before the fault block is reached and hands the boiler back (entry 623 point 3, ADR-333 Ordering)."""

    def test_a_fault_with_a_stale_flow_does_not_hand_back(self):
        cmds, flag = run("fault_invalid", 200)
        self.assertEqual(handbacks(cmds), [], f"the fault wins: no CS=0 / CH=1 / MM=T hand-back: {cmds}")
        self.assertEqual(COUNT[0], 0, "no hand-back is counted")
        self.assertEqual(flag, 0, "bFlowTempMissing stays false while the fault wins")

    def test_when_the_fault_clears_and_the_flow_is_still_stale_the_next_pass_hands_back(self):
        cmds, flag = run("fault_clears", 200)
        self.assertEqual(handbacks(cmds), [100], f"the fault bit is set until 99 s; the first pass without it hands back: {cmds}")
        self.assertEqual(flag, 1)


class Pm25Deadlock(unittest.TestCase):
    """The architect's blocker on TASK-3036 (2026-12-07 21:54): on a PIC board whose thermostat never reads MsgID 25, SAT's own PM=25
    (satPm25PollStep(), TASK-1653, entry 276) is the only source of the flow temperature. It needs state.sat.bActive and the 300 s
    thermostat-quiet rule; the flow gate hands back at 120 s (boot silence 60 s + SAT_FLOW_VALID_MS) and satDisable() clears bActive,
    so PM=25 is never asked and the flow never comes. Real satRestartStep(), satPm25PollStep() and satPm25Decide() are compiled."""

    def test_pic_board_without_thermostat_id25_still_gets_its_own_pm25_and_takes_over(self):
        cmds, flag = run("pm25board", 420)
        pm = [t for t, c in cmds if c == "PM=25"]
        self.assertTrue(pm, f"SAT never asked for the flow itself (deadlock); hand-backs at {handbacks(cmds)}")
        self.assertTrue(own_sends(cmds, pm[0] + 2), "SAT takes control once the answer of its own PM=25 arrives")
        self.assertEqual(handbacks(cmds), [], "SAT never handed back: the boot grace outlasts the first PM=25")
        self.assertEqual(flag, 0)

    def test_pm25_keeps_asking_while_the_flow_is_handed_back(self):
        # a flow that was fresh once and then stopped (a thermostat that no longer reads MsgID 25): hand-back, then PM=25 brings it back
        cmds, flag = run("pm25_after_loss", 800)
        hb = handbacks(cmds)
        pm = [t for t, c in cmds if c == "PM=25"]
        self.assertEqual(len(hb), 1, cmds)
        self.assertTrue(pm and pm[0] > hb[0], f"PM=25 must run during the hand-back: hand-back {hb}, PM=25 {pm}")
        self.assertTrue(own_sends(cmds, pm[0] + 2), "SAT takes over again after the answer")
        self.assertEqual(flag, 0)


class SourceGuards(unittest.TestCase):
    """The status surface of ADR-333 Must: JSON field and retained topic (source level; nothing here compiles them)."""
    src = SAT_INO.read_text(encoding="utf-8")

    def test_never_grace_covers_the_first_own_pm25(self):
        hdr = (SRC / "SATpm25Poll.h").read_text(encoding="utf-8")
        quiet = int(re.search(r"SAT_PM25_THERMOSTAT_QUIET_MS\s*=\s*(\d+)UL", hdr).group(1))
        flow = int(re.search(r"SAT_FLOW_VALID_MS\s*=\s*(\d+)UL", self.src).group(1))
        grace = int(re.search(r"SAT_FLOW_NEVER_GRACE_MS\s*=\s*(\d+)UL", self.src).group(1))
        self.assertGreaterEqual(grace, quiet + flow, "the first PM=25 can start after the thermostat-quiet time and needs one valid sample")

    def test_pm25_gate_accepts_the_flow_hand_back(self):
        a = self.src.index("static void satPm25PollStep()")
        gates = self.src[a:self.src.index("satPm25Decide(", a)]
        self.assertIn("(state.sat.bActive || state.sat.bFlowTempMissing ||", gates)

    def test_status_json_and_mqtt_publish_the_flag(self):
        self.assertIn('flow_temp_missing', self.src)
        self.assertIn('sat/flow_temp_missing', self.src)


if __name__ == "__main__":
    unittest.main()
