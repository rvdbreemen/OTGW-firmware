#!/usr/bin/env python3
"""TASK-3628 U1a (ADR-364 point 2, Proposed): one decision rule for a link that is up but passes no traffic, shared by the
WiFi supervisor and, later, the wired one.

The test cuts the REAL rule block ([link-dead-rule:start] .. [link-dead-rule:end]) and the real WIFI_* constants out of
networkStuff.ino, compiles them on the host and checks every rule. Each rule has a mutant of the real text that must
turn a check red. That the WiFi supervisor still behaves the same with the rule in place is shown by
tests/test_wifi_deadlink.py, which drives the real state machine and is unchanged.

NOT proven here: anything on Ethernet (the rule is not called from Ethernet.ino yet, U1b), the probe itself, and the
ADR-330 rule (Accepted, not in the code: TASK-2038, milestone 2.1.0).
Run: python tests/test_link_dead_rule_3628.py   (OTGW_NET_INO points at another copy)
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
from test_sat_pwm_override import compile_cpp  # noqa: E402

INO = Path(os.environ.get("OTGW_NET_INO", REPO / "src" / "OTGW-firmware" / "networkStuff.ino"))
START, END = "// [link-dead-rule:start]", "// [link-dead-rule:end]"
CONSTS = ("WIFI_PROBE_FAILS_TO_ACT", "WIFI_DEAD_RESTART_CAP", "WIFI_CAPPED_RECONNECT_MIN", "WIFI_STARVED_MAXBLOCK")

MAIN = r"""
int main(int argc, char** argv) {
  if (argc == 2) { printf("%u %u %u %u\n", (unsigned)WIFI_PROBE_FAILS_TO_ACT, (unsigned)WIFI_DEAD_RESTART_CAP,
                          (unsigned)WIFI_CAPPED_RECONNECT_MIN, (unsigned)WIFI_STARVED_MAXBLOCK); return 0; }
  if (argc == 9 && argv[1][0] == 'd') {
    printf("%u\n", (unsigned)linkDeadDecide(atoi(argv[2]) != 0, (uint8_t)atoi(argv[3]), atoi(argv[4]) != 0, (uint8_t)atoi(argv[5]),
                                            atoi(argv[6]) != 0, atoi(argv[7]) != 0, (uint32_t)strtoul(argv[8], 0, 10)));
    return 0;
  }
  if (argc == 4 && argv[1][0] == 's') { printf("%d\n", linkProbeUnrunnableCountsDead(atoi(argv[2]) != 0, (uint32_t)strtoul(argv[3], 0, 10)) ? 1 : 0); return 0; }
  if (argc == 3 && argv[1][0] == 'r') { printf("%d\n", linkStreakResetsOnReconnect((uint32_t)strtoul(argv[2], 0, 10)) ? 1 : 0); return 0; }
  return 2;
}
"""
COUNTING, HOLD, CAPPED_WAIT, CAPPED_STEP, FIRST_STEP, RESTART = range(6)


def build(src, workdir, name):
    a, b = src.find(START), src.find(END)
    if a < 0 or b < a:
        return None
    defs = []
    for c in CONSTS:
        m = re.search(r"^#define %s\s+\S+" % c, src, re.M)
        if not m:
            return None
        defs.append(m.group(0))
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text("#include <cstdio>\n#include <cstdlib>\n#include <cstdint>\n" + "\n".join(defs) + "\n" + src[a:b] + MAIN,
                   encoding="utf-8")
    exe = compile_cpp(cpp, Path(workdir) / (f"{name}.exe" if os.name == "nt" else name))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


def call(exe, *args):
    return [int(x) for x in subprocess.run([str(exe)] + [str(a) for a in args], capture_output=True, text=True, check=True).stdout.split()]


def decide(exe, armed=1, dead=8, witness=0, restarts=0, first_done=0, capped_done=0, capped_age_ms=0):
    return call(exe, "d", armed, dead, witness, restarts, first_done, capped_done, capped_age_ms)[0]


class Rule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.src, cls.tmp.name, "rule")
        if cls.exe:
            cls.N, cls.CAP, cls.CAPMIN, cls.STARVED = call(cls.exe, "c")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        self.assertIsNotNone(self.exe, "the [link-dead-rule] block is not in networkStuff.ino")
        return self.exe

    def test_the_numbers_are_the_wifi_values(self):   # Robert, DM 1584541320339525734: the WiFi values, one code path
        self.need()
        self.assertEqual((self.N, self.CAP, self.CAPMIN, self.STARVED), (8, 3, 15, 4096))

    def test_seven_unanswered_probes_only_count_and_the_eighth_acts(self):
        e = self.need()
        for dead in range(1, self.N):
            self.assertEqual(decide(e, dead=dead), COUNTING, dead)
        self.assertEqual(decide(e, dead=self.N), FIRST_STEP)

    def test_a_quiet_unit_is_not_dead_before_the_probe_streak(self):
        # no witness at all (MQTT off, no REST, no port 25238 client) and one lost echo: nothing may happen
        self.assertEqual(decide(self.need(), dead=1, witness=0), COUNTING)

    def test_a_witness_holds_every_action(self):
        e = self.need()
        for restarts, first_done in ((0, 0), (0, 1), (self.CAP, 0), (self.CAP, 1)):
            self.assertEqual(decide(e, witness=1, restarts=restarts, first_done=first_done), HOLD, (restarts, first_done))

    def test_a_check_that_was_never_armed_never_acts(self):
        e = self.need()
        self.assertEqual(decide(e, armed=0, dead=self.N), COUNTING)
        self.assertEqual(decide(e, armed=0, dead=255, first_done=1), COUNTING)

    def test_the_steps_rise_first_step_then_restart(self):
        e = self.need()
        self.assertEqual(decide(e, first_done=0), FIRST_STEP)
        self.assertEqual(decide(e, first_done=1), RESTART)
        self.assertEqual(decide(e, first_done=1, restarts=self.CAP - 1), RESTART)

    def test_at_the_cap_no_restart_and_one_step_per_window(self):
        e = self.need()
        win = self.CAPMIN * 60000
        self.assertEqual(decide(e, restarts=self.CAP, first_done=1), CAPPED_STEP)
        self.assertEqual(decide(e, restarts=self.CAP, first_done=1, capped_done=1, capped_age_ms=win - 1), CAPPED_WAIT)
        self.assertEqual(decide(e, restarts=self.CAP, first_done=1, capped_done=1, capped_age_ms=win), CAPPED_STEP)
        self.assertEqual(decide(e, restarts=self.CAP + 1, first_done=1), CAPPED_STEP)

    def test_adr258_a_probe_that_cannot_run_counts_only_when_armed_and_starved(self):
        e = self.need()
        self.assertEqual(call(e, "s", 1, self.STARVED - 1), [1])
        self.assertEqual(call(e, "s", 1, self.STARVED), [0])
        self.assertEqual(call(e, "s", 0, self.STARVED - 1), [0])

    def test_adr261_a_reconnect_resets_the_streak_only_on_a_heap_that_is_not_starved(self):
        e = self.need()
        self.assertEqual(call(e, "r", self.STARVED), [1])
        self.assertEqual(call(e, "r", self.STARVED - 1), [0])

    def test_the_wifi_supervisor_calls_the_rule(self):
        self.need()
        body = self.src[self.src.find("static void handleWifiProbeVerdict("):self.src.find("static void wifiLinkProbeTick()")]
        self.assertEqual(body.count("linkDeadDecide("), 1)
        self.assertEqual(body.count("linkProbeUnrunnableCountsDead("), 1)
        tail = self.src[self.src.find("static void wifiLinkProbeOnReconnect()"):self.src.find("static bool wifiDeadLinkFailedRetry()")]
        self.assertEqual(tail.count("linkStreakResetsOnReconnect("), 1)


class Mutants(unittest.TestCase):
    src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def mutant(self, old, new, name):
        a, b = self.src.find(START), self.src.find(END)
        self.assertTrue(0 <= a < b, "rule block not found")
        self.assertEqual(self.src[a:b].count(old), 1, "mutant anchor not found once: " + old)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return build(self.src[:a] + self.src[a:b].replace(old, new) + self.src[b:], tmp.name, name)

    def test_without_the_probe_streak_a_quiet_unit_goes_red(self):
        e = self.mutant("if (deadProbes < WIFI_PROBE_FAILS_TO_ACT) return LINK_DEAD_COUNTING;", "", "m1")
        self.assertNotEqual(decide(e, dead=1, witness=0), COUNTING)

    def test_without_the_witness_rule_goes_red(self):
        e = self.mutant("if (witness) return LINK_DEAD_HOLD_WITNESS;", "", "m2")
        self.assertNotEqual(decide(e, witness=1), HOLD)

    def test_without_the_armed_rule_goes_red(self):
        e = self.mutant("if (!armed) return LINK_DEAD_COUNTING;", "", "m3")
        self.assertNotEqual(decide(e, armed=0, dead=8), COUNTING)

    def test_without_the_cap_goes_red(self):
        e = self.mutant("if (restarts >= WIFI_DEAD_RESTART_CAP)", "if (false)", "m4")
        self.assertEqual(decide(e, restarts=3, first_done=1), RESTART)

    def test_without_the_capped_window_goes_red(self):
        e = self.mutant("cappedStepDone && cappedStepAgeMs < WIFI_CAPPED_RECONNECT_MIN * 60000UL", "false", "m5")
        self.assertNotEqual(decide(e, restarts=3, first_done=1, capped_done=1, capped_age_ms=1000), CAPPED_WAIT)

    def test_restart_before_the_first_step_goes_red(self):
        e = self.mutant("if (!firstStepDone) return LINK_DEAD_FIRST_STEP;", "", "m6")
        self.assertNotEqual(decide(e, first_done=0), FIRST_STEP)

    def test_adr258_without_the_armed_term_goes_red(self):
        e = self.mutant("return armed && maxBlock < WIFI_STARVED_MAXBLOCK;", "return maxBlock < WIFI_STARVED_MAXBLOCK;", "m7")
        self.assertEqual(call(e, "s", 0, 100), [1])

    def test_adr261_inverted_goes_red(self):
        e = self.mutant("return maxBlock >= WIFI_STARVED_MAXBLOCK;", "return true;", "m8")
        self.assertEqual(call(e, "r", 100), [1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
