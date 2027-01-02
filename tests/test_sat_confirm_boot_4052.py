#!/usr/bin/env python3
"""TASK-4052: after a restart the confirmation state says waiting from the start, not ok in the first seconds.

setup() starts the web server before initSAT(), so REST status and MQTT are served while bConfirmWait is not set yet. The harness is the
gateway of tests/test_sat_confirm_wait_3986.py: settings loaded, clock at 5 s, then the status before and after initSAT().

Run: python tests/test_sat_confirm_boot_4052.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_confirm_wait_3986 as W  # noqa: E402

BOOT = '  { const SatConfirmView c = satConfirmView(); ev("STATUS", "pre %s %u", satConfirmStateName(c.state), (unsigned)c.remainingS); }\n'


def driver():
    out = []
    for old, new in W.DRIVER:
        if new.endswith("  initSAT();\n"):
            new = (new[:-len("  initSAT();\n")] + BOOT +
                   "  initSAT();\n" +
                   '  { const SatConfirmView c = satConfirmView(); ev("STATUS", "post %s %u", satConfirmStateName(c.state), (unsigned)c.remainingS); }\n')
        out.append((old, new))
    return out


WRONG = W.WRONG


class BootStatus(W.Wait):
    WRONG = WRONG
    DRIVER = driver()

    def pre(self, minutes, on, wrong=None):
        args = (minutes, on, W.S.names(self.WRONG).index(wrong) + 1 if wrong else 0)
        r = self.go(args=args)
        return {x.split()[0]: x.split(maxsplit=1)[1] for t, k, x in r.ev if k == "STATUS"}

    def test_a_restart_with_sat_on_and_a_timeout_waits_from_the_start(self):
        """REST is up before initSAT(): the status must say waiting, not ok, while nobody confirmed yet."""
        self.assertEqual(self.pre(2, 1), {"pre": "waiting 115", "post": "waiting 115"})

    def test_off_states_are_the_same_before_init(self):
        """The boot wait never turns inactive or off into waiting."""
        self.assertEqual(self.pre(2, 0), {"pre": "inactive 0", "post": "inactive 0"})
        self.assertEqual(self.pre(0, 1), {"pre": "off 0", "post": "off 0"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
