#!/usr/bin/env python3
"""TASK-3135 (architect review, Should S1): POST /api/v2/settings {"name":"remotetelemetryresetid"} must reach its handler.

postSettings() answers "remotetelemetryresetid" (ADR-302: a new telemetry ID, only while telemetry is off), but isKnownSetting() runs
first and answered 400 "Unknown setting name" because the name was not in the POST whitelist; the existing wiring test only grepped
for the handler. This test checks the order and the whitelist on the real restAPI.ino: the name is in the whitelist array, and the
whitelist check comes before the handler in postSettings().
OTGW_RESTAPI_INO points at an older copy for the red run.
Run: python tests/test_remote_telemetry_resetid_reachable_3135.py
"""
import os
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REST = Path(os.environ.get("OTGW_RESTAPI_INO", HERE.parent / "src" / "OTGW-firmware" / "restAPI.ino"))


class ResetIdReachable(unittest.TestCase):
    def setUp(self):
        self.s = REST.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_name_is_in_the_post_whitelist(self):
        m = re.search(r"static bool isKnownSetting\(const char\* field\)", self.s)
        self.assertTrue(m)
        arr_start = self.s.rindex("[] PROGMEM", 0, m.start()) if "[] PROGMEM" in self.s[:m.start()] else 0
        names = re.findall(r'"([A-Za-z0-9_]+)"\s*,?', self.s[arr_start:m.start()])
        self.assertIn("remotetelemetry", names, "sanity: the list parsed")
        self.assertIn("remotetelemetryresetid", names)

    def test_whitelist_check_runs_before_the_handler(self):
        body = self.s[self.s.index("void postSettings()"):]
        self.assertLess(body.index("isKnownSetting(field)"), body.index('PSTR("remotetelemetryresetid")'))


if __name__ == "__main__":
    unittest.main(verbosity=2)
