#!/usr/bin/env python3
"""TASK-3423 P2: an MQTT topic that carries weather_lat or weather_lon in ANY segment has its payload rounded to 0.1 degree in the recorder.

The SAT command dispatcher reads the segment after "sat/" and ignores the rest (MQTTstuff.ino, readMQTTTopicToken skips empty levels), so
.../sat/weather_lat/set, .../sat/weather_lat/ and .../sat//weather_lat set the location too. diagTopicIsLocation() looked at the last
segment only, so EV_MQTT_IN stored those payloads unrounded. HOST evidence: the REAL localRecording.h, compiled and called.
NOT run here: the recorder around it (remoteTelemetryEvMqttIn) and the dispatcher. Those are source-checked in test_remote_telemetry_location_leak.py.
Red/green: OTGW_LOCALRECORDING_H points at an older copy of the header; the old header must leave the extra-segment payloads unrounded.
Run: python tests/test_diag_topic_location_segments.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "diag_topic_location_segments.cpp"
HEADER = Path(os.environ.get("OTGW_LOCALRECORDING_H", FW / "localRecording.h"))


def run_harness(header_text):
    out = Path(tempfile.mkdtemp(prefix="diag_topic_loc_"))
    (out / "localRecording.h").write_text(header_text, encoding="utf-8")
    exe = out / ("seg.exe" if sys.platform.startswith("win") else "seg")
    ok, log = host_cxx_build([CPP], exe, includes=[out], workdir=out)
    if not ok:
        return None, log
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    return rows, p.stdout


def read(p):
    return Path(p).read_text(encoding="utf-8")


class TopicLocationSegments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(read(HEADER))
        if cls.rows is None:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + cls.log[-1500:])

    def check(self, *names):
        for n in names:
            self.assertEqual(self.rows[n], "ok", "%s: %s\n%s" % (n, self.rows[n], self.log))

    def test_the_command_topic_and_the_publish_topic_are_rounded(self):
        self.check("LAST_SEGMENT_LAT", "LAST_SEGMENT_LON", "PUBLISH_TOPIC", "LAST_SEGMENT_SUFFIX_LAT", "LAST_SEGMENT_SUFFIX_LON")

    def test_a_segment_after_the_command_name_does_not_hide_the_location(self):
        self.check("EXTRA_SEGMENT_SET", "EXTRA_SEGMENT_STATE", "TRAILING_SLASH")

    def test_an_empty_level_and_mixed_case_still_route_and_are_rounded(self):
        self.check("EMPTY_LEVEL_BEFORE", "MIXED_CASE_WITH_EXTRA", "MIXED_CASE_LON")

    def test_a_node_or_room_that_ends_in_lat_or_lon_is_not_rounded(self):
        self.check("NODE_ENDING_IN_LAT_UNTOUCHED", "ROOM_ENDING_IN_LON_UNTOUCHED", "PLAIN_TOPIC_UNTOUCHED",
                   "PREFIX_ONLY_NOT_A_MATCH", "NULL_TOPIC_UNTOUCHED")


class Mutants(unittest.TestCase):
    """The real header with the any-segment rule undone must go red."""

    def test_last_segment_only_is_caught(self):
        h = read(HEADER)
        bad = h.replace("if (diagSegmentIsLocationCmd(seg, (size_t)(p - seg))) return true;", "", 1)
        self.assertNotEqual(bad, h, "the mutation did not apply")
        rows, log = run_harness(bad)
        self.assertIsNotNone(rows, log)
        self.assertNotEqual(rows["EXTRA_SEGMENT_SET"], "ok")

    def test_a_suffix_test_on_every_segment_is_caught(self):
        h = read(HEADER)
        bad = h.replace("if (diagSegmentIsLocationCmd(seg, (size_t)(p - seg))) return true;",
                        "if (diagNameIsLocation(seg, (size_t)(p - seg))) return true;", 1)
        self.assertNotEqual(bad, h, "the mutation did not apply")
        rows, log = run_harness(bad)
        self.assertIsNotNone(rows, log)
        self.assertNotEqual(rows["NODE_ENDING_IN_LAT_UNTOUCHED"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
