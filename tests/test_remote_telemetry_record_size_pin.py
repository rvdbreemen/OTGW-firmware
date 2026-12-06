#!/usr/bin/env python3
"""TASK-3199 AC3: the largest record the recorder can send, in base64, stays below the collection point's payload limit.

The collection point (pb_migrations/1763100000_otgw_recorder.js, field batches.payload, max) refuses a longer payload
with a 400. A record is at most REC_MAX_BYTES (RemoteTelemetryCodec.h: the section budgets plus headers) and travels as
base64 (4 * ceil(n / 3) characters). This test reads both numbers from the real files, so a section budget that grows
past the limit turns it red, and so does a smaller limit in the migration.
Run: python tests/test_remote_telemetry_record_size_pin.py
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODEC = ROOT / "src" / "OTGW-firmware" / "RemoteTelemetryCodec.h"
MIGRATION = ROOT / "tools" / "remote-telemetry" / "pocketbase" / "pb_migrations" / "1763100000_otgw_recorder.js"


def rec_max_bytes(text):
    sec = re.search(r"REC_OT_BYTES\s*=\s*(\d+),\s*REC_SAT_BYTES\s*=\s*(\d+),\s*REC_DBG_BYTES\s*=\s*(\d+),\s*REC_EVT_BYTES\s*=\s*(\d+)\s*;", text)
    hdr = re.search(r"REC_MAX_BYTES\s*=\s*REC_OT_BYTES\s*\+\s*REC_SAT_BYTES\s*\+\s*REC_DBG_BYTES\s*\+\s*REC_EVT_BYTES\s*\+\s*(\d+)\s*;", text)
    if not sec or not hdr:
        raise AssertionError("the REC_*_BYTES budget lines changed shape: update this test with them")
    return sum(int(x) for x in sec.groups()) + int(hdr.group(1))


def payload_limit(text):
    m = re.search(r'name:\s*"payload"[^}]*?max:\s*(\d+)', text)
    if not m:
        raise AssertionError("the payload field of the batches collection has no max in the migration")
    return int(m.group(1))


def b64_len(n):
    return 4 * ((n + 2) // 3)


class RecordSizePin(unittest.TestCase):
    def test_largest_record_fits_the_payload_limit(self):
        n = rec_max_bytes(CODEC.read_text(encoding="utf-8"))
        limit = payload_limit(MIGRATION.read_text(encoding="utf-8"))
        self.assertEqual((n, b64_len(n), limit), (4144, 5528, 65536), "numbers read from the real files")
        self.assertLess(b64_len(n), limit)

    def test_a_grown_section_budget_turns_it_red(self):
        text = CODEC.read_text(encoding="utf-8")
        grown = text.replace("REC_DBG_BYTES = 1792", "REC_DBG_BYTES = 49152")
        self.assertNotEqual(grown, text, "the mutant must change the real text")
        self.assertGreaterEqual(b64_len(rec_max_bytes(grown)), payload_limit(MIGRATION.read_text(encoding="utf-8")))

    def test_a_smaller_limit_turns_it_red(self):
        mig = MIGRATION.read_text(encoding="utf-8")
        smaller = re.sub(r'(name:\s*"payload"[^}]*?max:\s*)\d+', r"\g<1>4096", mig, count=1)
        self.assertNotEqual(smaller, mig)
        self.assertGreaterEqual(b64_len(rec_max_bytes(CODEC.read_text(encoding="utf-8"))), payload_limit(smaller))


if __name__ == "__main__":
    unittest.main(verbosity=2)
