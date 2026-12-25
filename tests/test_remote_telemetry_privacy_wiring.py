#!/usr/bin/env python3
"""Telemetry privacy review 2026-11-27 (OTGW-field-data/_comms/telemetry_privacy_review_2026-11.md): the wiring of the
privacy fixes in RemoteTelemetryDevice.h.

The redaction functions themselves (diagScrubHostnames, diagRedactTopicValue, diagRedactBody for lat/lon keys, diagNetField)
are tested on the REAL localRecording.h, with mutants, by test/host/test_local_recording_redaction.py (cases H, M, B5-B6,
N). This test checks that the recorder calls them on every path:
  1  EV_NET never sends the IP (diagNetField)
  2  MQTT publish and MQTT in round a location topic's value to 0.1 degree (diagRedactTopicValue)
  3  the shared scrub also masks hostnames
  4  EV_DALLAS sends no 1-wire ROM address
  5  EV_TELNET_KEY is never written
  6  PIC command, OT-Direct command, response and firmware-event text go through the scrub; EV_BRIDGE_IN is never written
Old-vs-fix: set OTGW_RT_DEVICE to an older copy of RemoteTelemetryDevice.h (git show <rev>:...) and every check fails.
Run: python tests/test_remote_telemetry_privacy_wiring.py
"""
import os
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
DEV = Path(os.environ.get("OTGW_RT_DEVICE", str(FW / "RemoteTelemetryDevice.h")))


def body(src, start):
    i = src.index(start)
    return src[i:src.index("\n}\n", i)]


class PrivacyWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = DEV.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_1_net_never_sends_the_ip(self):
        f = body(self.dev, "void remoteTelemetryEvNet(")
        self.assertIn("diagNetField(kind, ip)", f)
        self.assertNotIn("e.u32le(ip)", f)

    def test_2_location_topic_value_at_a_tenth_of_a_degree(self):
        # one pipeline for both: diagPrepareMqtt rounds a location topic's value (diagRedactTopicValue) and scrubs topic and value
        for start, cmd in (("void remoteTelemetryEvMqttPub(", "false"), ("void remoteTelemetryEvMqttIn(", "true")):
            f = body(self.dev, start)
            self.assertIn("remoteTelemetryPrepareMqtt(%s, top, tmp, k)" % cmd, f, start)
            self.assertLess(f.index("remoteTelemetryPrepareMqtt("), f.index("e.send("), start)   # before it is encoded
        p = body(self.dev, "static bool remoteTelemetryPrepareMqtt(")
        self.assertIn("diagPrepareMqtt(isCommand, top, val, valLen, w,", p)
        self.assertIn("remoteTelemetryPrepareBody(tmp, k)", body(self.dev, "void remoteTelemetryEvRestIn("))
        self.assertIn("diagPrepareBody(body, len, w,", body(self.dev, "static bool remoteTelemetryPrepareBody("))

    def test_3_shared_scrub_masks_hostnames(self):
        self.assertIn("diagScrubAll(buf, len, mask, w,", body(self.dev, "static size_t remoteTelemetryScrub("))
        lh = (FW / "localRecording.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("diagScrubHostnames(buf, len, mask)", body(lh, "static inline size_t diagScrubAll("))

    def test_4_dallas_sends_no_rom_address(self):
        f = body(self.dev, "void remoteTelemetryEvDallas(")
        self.assertNotIn("e.textz(address)", f)
        self.assertIn('e.textz("")', f)

    def test_5_telnet_key_is_never_written(self):
        self.assertNotIn(".send(", body(self.dev, "void remoteTelemetryEvTelnetKey("))
        self.assertNotIn("send(rtel::EV_TELNET_KEY)", self.dev)

    def test_6_command_response_and_firmware_text_are_scrubbed(self):
        self.assertIn("remoteTelemetryScrubText(tmp, k)", body(self.dev, "static void remoteTelemetryEvText("))
        self.assertIn("diagFwClass(text, cls, sizeof(cls));", body(self.dev, "void remoteTelemetryEvFw("))   # the extension only (F2)
        self.assertNotIn("e.textz(text)", body(self.dev, "void remoteTelemetryEvFw("))
        # the three text events all go through remoteTelemetryEvText
        for fn in ("EvPicCmd", "EvOtdCmd", "EvResponse"):
            line = [l for l in self.dev.splitlines() if "void remoteTelemetry" + fn + "(" in l][0]
            self.assertIn("remoteTelemetryEvText(", line, fn)

    def test_7_bridge_traffic_is_never_written(self):
        self.assertNotIn(".send(", body(self.dev, "void remoteTelemetryEvBridge("))
        self.assertNotIn("send(rtel::EV_BRIDGE_IN)", self.dev)

    def test_8_energy_pulses_and_date_marker_are_never_written(self):
        # otgw-architect 2026-11-27 (ADR-302 decision 2): the approved consent text names neither the energy-meter pulses nor the time zone
        self.assertNotIn(".send(", body(self.dev, "void remoteTelemetryEvS0("))
        self.assertNotIn("send(rtel::EV_S0)", self.dev)
        self.assertNotIn("send(rtel::EV_DATE)", self.dev)
        self.assertIn("remoteTelemetrySnapshotPending = true;", body(self.dev, "static void remoteTelemetryEvDateIfNew("))

    def test_9_weather_debug_lines_print_the_location_at_a_tenth_of_a_degree(self):
        # found by the sample test (tests/test_remote_telemetry_privacy_sample.py): the weather status dump and the fetch line printed
        # the exact coordinates (the URL) into the debug text, which the telemetry stream records
        w = (FW / "SATweather.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertNotIn('"  Coords        : %.4f', w)
        self.assertIn("Coords        : %.1f, %.1f (0.1 degree)", w)
        self.assertNotIn('Weather: fetching %s', w)
        self.assertIn("Weather: fetching, location %.1f, %.1f (0.1 degree)", w)

    def test_10_the_scrub_word_list_names_every_cached_word_and_the_refresh_copies_every_setting(self):
        # otgw-architect review of 8e3168ccb: the sample test mirrors the firmware list in its own WORDS[]; this reads the firmware itself
        words = body(self.dev, "static size_t remoteTelemetryScrubWords(")
        cached = ("remoteTelemetrySsid", "REMOTE_TELEMETRY_AP_PASS", "remoteTelemetryMacLo", "remoteTelemetryMacUp", "remoteTelemetryHost",
                  "remoteTelemetryMqttBroker", "remoteTelemetryMqttUser", "remoteTelemetryTopTopic", "remoteTelemetryUniqueId",
                  "remoteTelemetryNtpHost", "remoteTelemetryHaPrefix", "remoteTelemetryPresetTopic",
                  "remoteTelemetryApName")                                                       # TASK-3413: the fallback AP's own name
        for w in cached:
            self.assertIn("w[n++] = " + w + ";", words, w)
        for w in ("w[n++] = settings.sat.sBleMAC;", "for (size_t i = 0; i < SAT_BLE_MAX_ROSTER; i++) w[n++] = settings.sat.sBleMac[i];"):
            self.assertIn(w, words, w)                                                           # TASK-3793: the known BLE sensors
        self.assertEqual(words.count("w[n++] ="), len(cached) + 2)                               # no word outside this list
        self.assertIn("REMOTE_TELEMETRY_SCRUB_WORDS = %d + SAT_BLE_MAX_ROSTER;" % (len(cached) + 1), self.dev)   # the stack buffers hold them all
        refresh = body(self.dev, "static void remoteTelemetryRefreshSettingWords() {")
        for setting in ("settings.mqtt.sBroker", "settings.mqtt.sUser", "settings.mqtt.sTopTopic", "settings.mqtt.sUniqueid",
                        "settings.ntp.sHostname", "settings.mqtt.sHaprefix", "settings.sat.sPresetSyncTopic"):
            self.assertIn(setting, refresh, setting)


if __name__ == "__main__":
    unittest.main()
