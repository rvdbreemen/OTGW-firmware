#!/usr/bin/env python3
"""TASK-3135 (architect review of the telemetry flip, Must M3): a settings.ini line "remotetelemetry": true must not opt in.

ADR-299 (a settings.ini restore must not turn the upload on) and ADR-302 decision 1 (an On needs the consent-text version).
readSettings() feeds every line of settings.ini through updateSetting(), so a USB --migrate restore (flash_otgw keeps /settings.ini)
or a hand-edited file reached remoteTelemetryRequestOptIn() without any consent check, and the loop task then stored
CONSENT_VER_CURRENT. The opt-in is applied in one place only: postSettings(), after remoteTelemetryConsentPostOk().

Source-level wiring test (updateSetting() and postSettings() need the whole firmware and cannot be compiled on the host):
 1. updateSetting() holds no call to remoteTelemetryRequestOptIn();
 2. readSettings() reaches updateSetting() for each line (so the restore path is the one tested in 1);
 3. postSettings() calls remoteTelemetryRequestOptIn() exactly once, after remoteTelemetryConsentPostOk(), inside the
    "remotetelemetry" branch, and does not fall through to updateSetting() for that field;
The consent check itself (rtel::consentPostOk) is covered by tests/test_remote_telemetry_optin_state.py.
OTGW_SETTINGSTUFF_INO / OTGW_RESTAPI_INO point at older copies for the red run.
Run: python tests/test_settings_ini_remotetelemetry_no_optin_3135.py
"""
import os
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

FW = HERE.parent / "src" / "OTGW-firmware"
SETTING_INO = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", FW / "settingStuff.ino"))
REST_INO = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))


def code(path):
    s = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return re.sub(r"//[^\n]*", "", s)


def function_body(src, header_regex):
    m = re.search(header_regex, src)
    assert m, header_regex
    i = src.index("{", m.end())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    raise AssertionError("unbalanced")


class SettingsIniPath(unittest.TestCase):
    def test_updatesetting_does_not_apply_the_opt_in(self):
        body = function_body(code(SETTING_INO), r"void updateSetting\(const char \*field, const char \*newValue\)\s*")
        self.assertNotIn("remoteTelemetryRequestOptIn", body,
                         "updateSetting() is what readSettings() calls for every settings.ini line: it must not opt in")

    def test_readsettings_feeds_every_line_to_updatesetting(self):
        body = function_body(code(SETTING_INO), r"void readSettings\(bool show\)\s*")
        self.assertRegex(body, r"updateSetting\(\s*keyBuf\s*,\s*valueBuf\s*\)")


class RestPath(unittest.TestCase):
    def test_postsettings_applies_the_opt_in_after_the_consent_check(self):
        body = function_body(code(REST_INO), r"void postSettings\(\)\s*")
        calls = [m.start() for m in re.finditer(r"remoteTelemetryRequestOptIn\(", body)]
        self.assertEqual(len(calls), 1, "exactly one place applies the opt-in")
        check = body.index("remoteTelemetryConsentPostOk(")
        self.assertGreater(calls[0], check, "the opt-in must come after the consent version check")
        branch = body.index('PSTR("remotetelemetry")')
        self.assertGreater(calls[0], branch)
        tail = body[calls[0]:]
        self.assertRegex(tail[:300], r"return\s*;", "the remotetelemetry branch must return before updateSetting()")


if __name__ == "__main__":
    unittest.main(verbosity=2)
