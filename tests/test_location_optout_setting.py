#!/usr/bin/env python3
"""TASK-3227 (ADR-318) guard: the one new device setting of the location dialog, ui_locationoptout, and the 0.1 degree
telemetry rule it relies on.

The dialog runs in the browser (tests/webui/location-dialog-3227.test.mjs). The firmware stores one boolean: the user chose
"Do not use a location", the web UI stops asking. SAT never reads it. The key is checked in all four places it needs:
  - the UISection struct (UItypes.h), default false;
  - the settings file write and read (settingStuff.ino);
  - GET /api/v2/settings (restAPI.ino addBool);
  - the POST whitelist (restAPI.ino knownSettings);
and it is a hidden row in v2.js (the web UI shows it through the Location row, not as a raw switch).
Also checked: no SAT source reads the flag, and the telemetry recorder rounds weather_lat/weather_lon to 0.1 degree before
anything is sent (AC7; the rounding itself is tested on the real header by test/host/test_local_recording_redaction.py,
cases S8-S11, M1, M2, B5, B6).

Run: python tests/test_location_optout_setting.py
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"


def read(name):
    return (FW / name).read_text(encoding="utf-8", errors="replace")


class LocationOptOut(unittest.TestCase):
    def test_struct_field_defaults_to_false(self):
        self.assertIn("bool bLocationOptOut   = false;", read("UItypes.h"))

    def test_settings_file_write_and_read(self):
        st = read("settingStuff.ino")
        self.assertIn('writeJsonBoolKV(file, F("ui_locationoptout"), settings.ui.bLocationOptOut);', st)
        # TASK-3341: the setter is a block now (it also empties the location, see tests/test_location_setting_3341.py)
        self.assertRegex(st, r'strcasecmp_P\(field, PSTR\("ui_locationoptout"\)\) == 0\) \{(?:\s*//[^\n]*)*\s+settings\.ui\.bLocationOptOut = EVALBOOLEAN\(newValue\);')

    def test_rest_get_and_post_whitelist(self):
        rest = read("restAPI.ino")
        wl = rest[rest.index("knownSettings"):rest.index("static bool isKnownSetting")]
        self.assertIn('addBool(F("ui_locationoptout"), settings.ui.bLocationOptOut, "b");', rest)
        self.assertIn('"ui_locationoptout"', wl, "not POST-able")

    def test_hidden_row_in_the_web_ui(self):
        self.assertRegex(read("data/v2.js"), r"var SET_HIDE_ROW = \{[^}]*ui_locationoptout: 1")

    def test_sat_never_reads_the_flag(self):
        hits = [p.name for p in sorted(FW.glob("SAT*")) if p.suffix in (".ino", ".h")
                and "bLocationOptOut" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(hits, [], "SAT must not depend on the web UI's opt-out")

    def test_telemetry_rounds_location_to_a_tenth_of_a_degree(self):
        dev = read("RemoteTelemetryDevice.h").replace("\r\n", "\n")
        i = dev.index("void remoteTelemetryEvMqttPub(")
        self.assertIn("remoteTelemetryPrepareMqtt(false, top, tmp, k)", dev[i:i + 2500])
        rec = read("localRecording.h")
        self.assertIn("static inline void diagRedactTopicValue(", rec)
        self.assertIn("if (diagTopicIsLocation(topic)) diagRoundLocationPad(val, len);", rec)


if __name__ == "__main__":
    unittest.main()
