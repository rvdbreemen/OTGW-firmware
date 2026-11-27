#!/usr/bin/env python3
"""TASK-3133 (ADR-302 decision 1): the wiring of the consent version and the ID reset around the state machine that
tests/test_remote_telemetry_optin_state.py compiles (blocks of the real header, with mutants).

  1  remoteTelemetryStart() refuses to start without the current consent version (nothing is sent before consent)
  2  POST remotetelemetry is checked with remoteTelemetryConsentPostOk() and answered 400 before updateSetting() runs
  3  health.remote_telemetry carries consent_ver, consent_at and state
  4  the ID reset: only while telemetry is off (409 otherwise), drops the NVS salt and secret, makes the identity again,
     is applied on the loop task, and is answered without a new REST route (settings POST 'remotetelemetryresetid')
Old-vs-fix: OTGW_RT_DEVICE and OTGW_RT_REST point at older copies (git show <rev>:...); every check fails on them.
Run: python tests/test_remote_telemetry_consent_wiring.py
"""
import os
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
DEV = Path(os.environ.get("OTGW_RT_DEVICE", str(FW / "RemoteTelemetryDevice.h")))
REST = Path(os.environ.get("OTGW_RT_REST", str(FW / "restAPI.ino")))


def body(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i)]


class ConsentWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = DEV.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.rest = REST.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_1_start_needs_the_current_consent(self):
        f = body(self.dev, "static void remoteTelemetryStart() {")
        self.assertIn("rtel::consentCurrent(remoteTelemetryConsentVer)", f)
        self.assertLess(f.index("rtel::consentCurrent("), f.index("remoteTelemetryInitCore()"))

    def test_2_post_on_needs_the_version_and_is_refused_before_the_setting_changes(self):
        self.assertIn("remoteTelemetryConsentPostOk(EVALBOOLEAN(newValue), posted)", self.rest)
        i = self.rest.index("remoteTelemetryConsentPostOk(EVALBOOLEAN(newValue), posted)")
        self.assertIn("webSend(400", self.rest[i:i + 200])
        self.assertLess(i, self.rest.index("  updateSetting(field, newValue);", i))

    def test_3_health_carries_the_consent_and_the_state(self):
        for need in ('je.field(F("consent_ver")', 'je.field(F("consent_at")', 'je.field(F("state")'):
            self.assertIn(need, self.rest)

    def test_4_reset_id_only_while_off_and_makes_a_new_identity(self):
        req = body(self.dev, "bool remoteTelemetryRequestResetId() {")
        self.assertIn("remoteTelemetryOptIn() == 1) return false", req)
        app = body(self.dev, "static void remoteTelemetryApplyResetId() {")
        self.assertIn('prefs.remove("idsalt")', app)
        self.assertIn('prefs.remove("secret")', app)
        self.assertIn("remoteTelemetryIdentity();", app)
        self.assertIn("remoteTelemetryOptIn() == 1) return;", app)             # re-checked on the loop task
        loop = body(self.dev, "void remoteTelemetryLoop() {")
        self.assertIn("remoteTelemetryApplyResetId();", loop)
        i = self.rest.index('PSTR("remotetelemetryresetid")')
        seg = self.rest[i:i + 700]
        self.assertIn("webSend(409", seg)
        self.assertIn("!remoteTelemetryRequestResetId()", seg)


if __name__ == "__main__":
    unittest.main()
