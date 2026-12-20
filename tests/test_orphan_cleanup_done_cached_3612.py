"""TASK-3612: the REST discovery handler serves the orphan-cleanup marker from RAM, the loop task reads it.

tests/test_rest_no_littlefs_on_async_tcp.py is the real gate (no REST handler reaches LittleFS through a helper).
This pins the two halves of the fix as source facts: REST calls the RAM accessor, and the LittleFS read is primed on
the loop task before the uptime wait, so the REST answer is not stuck on 'false' for the first hour after boot.
"""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


class OrphanCleanupDoneCached(unittest.TestCase):
    def test_rest_uses_the_ram_accessor(self):
        rest = read("restAPI.ino")
        self.assertIn("orphanCleanupDoneCached()", rest)
        self.assertNotIn("orphanCleanupDoneMarker()", rest)

    def test_cached_accessor_touches_no_littlefs(self):
        mq = read("MQTTstuff.ino")
        m = re.search(r"bool orphanCleanupDoneCached\(\)\s*\{(.*?)\}", mq, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("LittleFS", m.group(1))

    def test_marker_is_primed_before_the_uptime_wait(self):
        mq = read("MQTTstuff.ino")
        m = re.search(r"static void checkOrphanCleanupAutoStart\(\)\s*\{(.*?)\n\}", mq, re.S)
        self.assertIsNotNone(m)
        body = m.group(1)
        self.assertLess(body.index("orphanCleanupDoneMarker()"), body.index("state.uptime.iSeconds < need"))


if __name__ == "__main__":
    unittest.main()
