#!/usr/bin/env python3
"""TASK-3986 / ADR-439 step 7: what the status, MQTT and Home Assistant say about the confirmation.

The state and the seconds come from the real functions in the host program of tests/test_sat_confirm_wait_3986.py. The writers around them
(REST answer, MQTT topics) are read as text, because the program has stubs for both. The Home Assistant row is in tests/test_sat_health_discovery.py.

Run: python tests/test_sat_confirm_status_3986.py
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_confirm_wait_3986 as W  # noqa: E402

WRONG = W.WRONG + [
    ("SATcontrol.ino", "  if (settings.sat.iStopReason != 0 && settings.sat.iConfirmTimeoutMin != 0) return { SAT_CONFIRM_EXPIRED, 0 };",
     "  if (settings.sat.iStopReason != 0 && settings.sat.iConfirmTimeoutMin != 0 && !@expired_is_gone_after_the_stop@) return { SAT_CONFIRM_EXPIRED, 0 };"),
    ("SATcontrol.ino", "settings.sat.bEnabled, state.sat.bConfirmWait || !_sat_confirmBooted, _sat_confirm, millis);", "settings.sat.bEnabled, state.sat.bConfirmWait && !@waiting_is_not_shown@, _sat_confirm, millis);"),
]
DRIVER = W.DRIVER + [
    ("    else if (!strcmp(cmd, \"noout\"))", "    else if (!strcmp(cmd, \"status\")) { const SatConfirmView c = satConfirmView(); ev(\"STATUS\", \"%s %s %u [%s]\", a, satConfirmStateName(c.state), (unsigned)c.remainingS, satStopReasonName()); }\n"
                                           "    else if (!strcmp(cmd, \"noout\"))"),
]


class Status(W.S.Host):
    WRONG = WRONG
    DRIVER = DRIVER

    def boot(self, minutes, *steps, on=1, wrong=None):
        r = self.go(*steps, args=(minutes, on, W.S.names(WRONG).index(wrong) + 1 if wrong else 0))
        return {x.split()[0]: x.split(maxsplit=1)[1] for t, k, x in r.ev if k == "STATUS"}

    def a_life(self, wrong=None):
        got = self.boot(2, "status start", "for 60", "status waits", "confirm", "status confirmed", "for 100", "status later", "for 21", "status stopped",
                        "for 600", "status long", "sat 1", "status on", "sat 0", "status by_hand", "timeout 0", "status off", wrong=wrong)
        self.assertEqual(got, {"start": "waiting 115 []", "waits": "waiting 55 []", "confirmed": "ok 120 []", "later": "ok 20 []",
                               "stopped": "expired 0 [confirmation_missing]", "long": "expired 0 [confirmation_missing]",
                               "on": "ok 120 []", "by_hand": "inactive 0 []", "off": "off 0 []"})

    def test_the_state_the_seconds_and_the_reason(self):
        self.a_life()
        for wrong in ("expired_is_gone_after_the_stop", "waiting_is_not_shown"):
            self.red(self.a_life, wrong)

    def test_a_restart_after_a_stop_still_says_expired(self):
        self.assertEqual(self.boot(5, "reason 1", "for 100", "status a", on=0), {"a": "expired 0 [confirmation_missing]"})

    def test_the_takeover_is_inactive(self):
        self.assertEqual(self.boot(5, "mqtt 1", "for 1", "mqtt 0", "for 700", "status a", on=0), {"a": "inactive 0 []"})


class Writers(unittest.TestCase):
    """Text checks: they say that the values are written, not how the answer looks."""

    @classmethod
    def setUpClass(cls):
        cls.sat = B.rd(B.FW / "SATcontrol.ino")

    def test_the_status_answer_has_the_four_fields_from_one_reading(self):
        """The answer is made in pieces, twice: a value that is read again can have another length then."""
        self.assertEqual(self.sat.count("snap->confirm = satConfirmView();"), 1)
        for name, value in (("confirm_timeout_min", "(int32_t)settings.sat.iConfirmTimeoutMin"), ("confirm_state", "satConfirmStateName(snap->confirm.state)"),
                            ("confirm_remaining_s", "(int32_t)snap->confirm.remainingS"), ("stop_reason", "snap->stopReason")):
            self.assertRegex(self.sat, r'je\.field\(F\("%s"\),\s*%s\);' % (name, re.escape(value)))

    def test_the_two_topics_are_in_the_core_state(self):
        """The core state goes out in every pass, also with SAT off: after a stop that is the only moment that counts."""
        core = re.search(r"^static void satPublishCoreState\(\)\n\{.*?^\}", self.sat, re.M | re.S).group(0)
        for topic in ("confirm_state", "stop_reason"):
            self.assertRegex(core, r'publishIfChangedS\(F\("sat/%s"\),[^;]*, true\);' % topic)
        self.assertRegex(core, r'F\("sat/stop_reason"\), [^;]*: "none",', "an empty retained message removes the topic from the broker")

    def test_openapi_has_the_fields(self):
        api = B.rd(B.REPO / "docs" / "api" / "openapi.yaml")
        for name in ("confirm_timeout_min", "confirm_remaining_s"):
            self.assertRegex(api, r"\n        %s:\n          type: integer\n" % name)
        self.assertRegex(api, r'\n        confirm_state:\n          type: string\n          enum: \["off", inactive, waiting, ok, expired\]\n')
        self.assertRegex(api, r'\n        stop_reason:\n          type: string\n          enum: \["", confirmation_missing\]\n')


if __name__ == "__main__":
    unittest.main(verbosity=2)
