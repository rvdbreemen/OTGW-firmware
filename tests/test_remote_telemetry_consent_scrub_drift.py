#!/usr/bin/env python3
"""Flip review M1 (Robert 2026-12-02): the consent text and the scrub cannot drift apart again.
Every item that v2.js (dlg_masked) says is removed must have its scrub in the code, and every scrub that exists must be named in the text; the
dlg_kept text may not claim as 'still in the data' what the scrub covers. Red when a text claim loses its scrub (mutation below) or a scrub is added
without telling the user."""
import re, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FW = ROOT / "src" / "OTGW-firmware"
JS = (FW / "data" / "v2.js").read_text(encoding="utf-8")
LR = (FW / "localRecording.h").read_text(encoding="utf-8")
DEV = (FW / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")

# phrase in dlg_masked  ->  evidence that the code masks it
CLAIMS = {
    "Wi-Fi name": ("remoteTelemetrySsid", DEV),
    "MAC address": ("remoteTelemetryMacLo", DEV),
    "host name": ("remoteTelemetryHost", DEV),
    "IPv4": ("diagScrubAddrs(buf, len, mask)", LR),
    "IPv6": ("diagScrubIPv6(buf, len, mask)", LR),
    "e-mail addresses": ("diagScrubEmail(buf, len, mask)", LR),
    "serial numbers of connected sensors": ("diagScrubBareHex(buf, len, mask)", LR),
    "MQTT broker": ("remoteTelemetryMqttBroker", DEV),
    "user name": ("remoteTelemetryMqttUser", DEV),
    "topic prefix": ("remoteTelemetryTopTopic", DEV),
    "NTP server": ("remoteTelemetryNtpHost", DEV),
}


def key(name):
    m = re.search(r'"%s": "((?:[^"\\]|\\.)*)"' % name, JS)   # a JSON string value with escapes
    assert m, name
    return m.group(1)


def scrub_all_body():
    i = LR.index("static inline size_t diagScrubAll(")
    return LR[i:LR.index("\n}\n", i)]


class Drift(unittest.TestCase):
    def test_every_claim_has_its_scrub(self):
        masked = key("dlg_masked")
        for phrase, (evidence, src) in CLAIMS.items():
            self.assertIn(phrase, masked, f"text no longer names: {phrase}")
            self.assertIn(evidence, src, f"the text claims '{phrase}' but the scrub is gone: {evidence}")

    def test_every_scrub_in_diagscruball_is_named_in_the_text(self):
        body = scrub_all_body()
        called = set(re.findall(r"(diagScrub\w+)\(", body)) - {"diagScrubAll"}
        self.assertEqual(called, {"diagScrubAddrs", "diagScrubIPv6", "diagScrubEmail", "diagScrubHostnames", "diagScrubBareHex", "diagScrubWord"},
                         "a scrub was added or removed: update dlg_masked and CLAIMS")

    def test_kept_text_does_not_claim_what_is_scrubbed(self):
        kept = key("dlg_kept").lower()
        for covered in ("ip address", "broker", "ntp server", "topic names", "serial numbers", "mac address", "e-mail"):
            self.assertNotIn(covered, kept, covered)
        self.assertIn("host name with an unusual ending", kept)       # the real M9 gaps stay named
        self.assertIn("one- or two-letter", kept)

    def test_a_dropped_scrub_is_caught(self):
        mutant = LR.replace(" + diagScrubIPv6(buf, len, mask)", "", 1)
        self.assertNotEqual(mutant, LR, "the mutation point moved")
        lost = [p for p, (ev, src) in CLAIMS.items() if ev not in (mutant if src is LR else src)]
        self.assertEqual(lost, ["IPv6"])                               # the claim 'IPv6' has no scrub any more: the text would lie


if __name__ == "__main__":
    unittest.main(verbosity=2)
