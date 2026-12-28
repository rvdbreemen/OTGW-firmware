#!/usr/bin/env python3
"""TASK-3485 AC4: one telnet decision line per wire-supervisor decision, each with its reason.

Source check on the shipped text: every decision line is present once, uses DebugTln with F()/PSTR() and names the
reason (no String object). Removing a line makes the check fail.

Not covered here: the real telnet stream, timing and the W5500 link events.
Run: python tests/test_wire_telnet_lines_3485.py
"""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"

DECISIONS = (
    ("Ethernet.ino", "Ethernet: link lost, falling back to WiFi", "switch to WiFi"),
    ("networkStuff.ino", "WiFi: cable lost, starting WiFi", "start WiFi after cable loss"),
    ("networkStuff.ino", "WiFi: cable lost and no network stored, opening the setup portal", "open portal"),
    ("Ethernet.ino", "Ethernet: three link losses in 30 s, the cable is unstable", "unstable marked"),
    ("Ethernet.ino", "Ethernet: link and address ready", "return to the wire"),
)


def read_source(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def check_lines(sources):
    problems = []
    for name, phrase, decision in DECISIONS:
        lines = [ln.strip() for ln in sources[name].splitlines() if phrase in ln]
        if len(lines) != 1:
            problems.append("%s: %s line occurs %d times (%s)" % (name, decision, len(lines), phrase))
            continue
        line = lines[0]
        if "DebugTln(" not in line:
            problems.append("%s: %s is not printed with DebugTln (telnet)" % (name, decision))
        if 'F("' not in line and 'PSTR("' not in line:
            problems.append("%s: %s does not use F() or PSTR()" % (name, decision))
        if "String(" in line:
            problems.append("%s: %s uses a String object" % (name, decision))
    return problems


class WireTelnetLines(unittest.TestCase):
    def setUp(self):
        self.sources = {name: read_source(name) for name, _, _ in DECISIONS}

    def test_each_decision_has_one_telnet_line_with_its_reason(self):
        self.assertEqual(check_lines(self.sources), [])

    def test_a_removed_line_is_noticed(self):
        for name, phrase, decision in DECISIONS:
            broken = dict(self.sources)
            broken[name] = "\n".join(ln for ln in broken[name].splitlines() if phrase not in ln)
            problems = check_lines(broken)
            self.assertTrue(any(decision in p for p in problems),
                            "%s: removal was not noticed (%s)" % (decision, problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
