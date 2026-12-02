#!/usr/bin/env python3
"""TASK-3135 (architect review of the telemetry flip, Must M2): the settings debug lines must not put free-text values in the stream.

Debug text is teed into the remote telemetry stream (ADR-302 decision 3: never collected: addresses, names, hosts, tokens). Before the
fix the two debug lines printed every non-password setting value as it came: a webhook URL (the Home Assistant token sits in its path),
a payload, the host name, the broker, the NTP server. Only a location was rounded.

Two parts:
 1. behaviour: the REAL diagRedactSetting() (src/OTGW-firmware/localRecording.h, compiled) turns those values into set/empty and keeps
    only plain numbers and booleans (and a location at 0.1 degree);
 2. wiring: in settingStuff.ino (updateSetting) and restAPI.ino (the POST handler) the debug line prints the redacted text for EVERY
    field that is not a password: the value passes diagRedactSetting unconditionally, and no debug call prints newValue as it is.
    OTGW_SETTINGSTUFF_INO / OTGW_RESTAPI_INO point at older copies (git show <rev>:<path>) for the red run.

Run: python tests/test_setting_debug_log_redaction_3135.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "setting_debug_redaction_3135.cpp"
SETTING_INO = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", FW / "settingStuff.ino"))
REST_INO = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))

# (field, expected shown)  None = "must not equal the value"
EXPECT = {
    ("webhookurl", "http://homeassistant.local:8123/api/webhook/AbCdEf123456SecretToken"): "set",
    ("webhookpayload", "{\"state\":\"%state%\"}"): "set",
    ("hostname", "otgw-woonkamer"): "set",
    ("mqttbroker", "mqtt.thuis.example"): "set",
    ("ntpserver", "ntp.thuis.example"): "set",
    ("mqtttopTopic", "huis-ketel"): "set",
    ("staticip", "192.168.1.50"): "set",
    ("mqttport", "1883"): "1883",
    ("satbleenable", "true"): "true",
    ("hostname", ""): "empty",
    ("mqttpasswd", "hunter2"): "set",
}


def run_cases():
    out_dir = Path(tempfile.mkdtemp(prefix="setdbg_"))
    exe = out_dir / ("h.exe" if sys.platform.startswith("win") else "h")
    ok, log = host_cxx_build([CPP], exe, includes=[FW], workdir=out_dir)
    if not ok:
        raise AssertionError("compilation failed:\n" + log[-3000:])
    r = subprocess.run([str(exe)], capture_output=True, text=True, errors="replace")
    rows = {}
    for line in r.stdout.splitlines():
        f, v, shown = line.split("|", 2)
        rows[(f, v)] = shown
    return rows


def blank_comments(s):
    return re.sub(r"//[^\n]*", "", s)


class Behaviour(unittest.TestCase):
    def test_free_text_is_set_or_empty_numbers_and_booleans_stay(self):
        rows = run_cases()
        for key, want in EXPECT.items():
            with self.subTest(field=key[0], value=key[1][:20]):
                self.assertIn(key, rows)
                self.assertEqual(rows[key], want)

    def test_a_location_is_rounded_to_a_tenth(self):
        rows = run_cases()
        shown = rows[("sathomelat", "52.3731")]
        self.assertNotEqual(shown, "52.3731")
        self.assertTrue(shown.startswith("52.4") or shown == "set", shown)


def debug_calls(src, macro):
    """Every <macro>(PSTR("...newValue[%s]..."), args...); statement of the file, comments blanked."""
    s = blank_comments(src.replace("\r\n", "\n"))
    return [m.group(0) for m in re.finditer(r"\b" + macro + r"\s*\(\s*PSTR\([^;]*?newValue\[%s\][^;]*?\);", s, re.S)]


class Wiring(unittest.TestCase):
    def check(self, path, macro):
        src = path.read_text(encoding="utf-8")
        calls = debug_calls(src, macro)
        self.assertTrue(calls, f"no {macro}(... newValue[%s] ...) line found in {path.name}")
        s = blank_comments(src.replace("\r\n", "\n"))
        masked = [c for c in calls if "***" in c]
        shown = [c for c in calls if "***" not in c]
        self.assertEqual(len(shown), 1, f"{path.name}: expected one non-password debug line, found {len(shown)}")
        line = shown[0]
        self.assertRegex(line, r",\s*field\s*,\s*shownBuf\s*\)\s*;", f"{path.name}: the debug line must print shownBuf, not the raw value:\n{line}")
        i = s.index(line)
        before = s[max(0, i - 400):i]
        self.assertRegex(before, r"diagRedactSetting\(\s*field\s*,\s*newValue[^;]*shownBuf\s*,\s*sizeof\(shownBuf\)\s*\)\s*;\s*$",
                         f"{path.name}: the value must pass diagRedactSetting right before the line, for every field")
        self.assertNotRegex(before[-200:], r"if\s*\(\s*diagNameIsLocation", f"{path.name}: the redaction must not be limited to locations")

    def test_settingstuff_updatesetting_debug_line(self):
        self.check(SETTING_INO, "DebugTf")

    def test_restapi_post_debug_line(self):
        self.check(REST_INO, "RESTDebugTf")


if __name__ == "__main__":
    unittest.main(verbosity=2)
