#!/usr/bin/env python3
"""TASK-3002: capture_plot.py --band parses 'Label=ISO/ISO', 'HW=0=ISO/ISO' and a bare 'ISO/ISO'.

The old inline code took the else branch ('band', whole argument) for a label with exactly one '=', so
fromisoformat got 'Label=2026-...' and raised ValueError. The test calls the real parse_band() of the real script.

    python tests/test_capture_plot_band.py
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / ".claude" / "skills" / "analyze-capture" / "scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import capture_plot
except ImportError as e:  # matplotlib missing on this machine
    capture_plot = None
    IMPORT_ERR = e

A, B = "2026-11-05T21:22:26", "2026-11-06T04:31:01"
SPAN = (dt.datetime.fromisoformat(A), dt.datetime.fromisoformat(B))


@unittest.skipIf(capture_plot is None, "capture_plot needs matplotlib")
class BandParsing(unittest.TestCase):
    def test_label_with_one_equals_sign(self):
        self.assertEqual(capture_plot.parse_band(f"Homey={A}/{B}"), ("Homey", *SPAN))

    def test_documented_label_with_its_own_equals_sign(self):
        self.assertEqual(capture_plot.parse_band(f"HW=0={A}/{B}"), ("HW=0", *SPAN))

    def test_bare_span_gets_the_default_label(self):
        self.assertEqual(capture_plot.parse_band(f"{A}/{B}"), ("band", *SPAN))

    def test_a_bad_span_still_raises(self):
        with self.assertRaises(ValueError):
            capture_plot.parse_band("Label=not-a-time/also-not")


if __name__ == "__main__":
    unittest.main(verbosity=2)
