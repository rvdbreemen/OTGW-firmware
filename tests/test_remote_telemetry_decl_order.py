"""TASK-2901: every remoteTelemetry*() function that RemoteTelemetryDevice.h defines is declared before its first call.

Build of 2.0.0-beta.477+b95bece failed: remoteTelemetryHealthRead() (line ~1429) called remoteTelemetryConsentVersion() and
remoteTelemetryConsentEpoch(), defined at line ~1652 and declared nowhere ('was not declared in this scope'). The host tests
compile pieces of the code, never the whole translation unit, so they did not see it; the combo build did.
What this checks (text, on the real sources): for every function the device header defines with external linkage (or static),
the first textual use of its name in RemoteTelemetryDevice.h is at or after a declaration in RemoteTelemetry.h or after its own
definition. Red on the tree of that build (two missing prototypes). The full proof stays the esp32-combo build.
"""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
DEV = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
HDR = (SRC / "RemoteTelemetry.h").read_text(encoding="utf-8").replace("\r\n", "\n")

DEF = re.compile(r"^(?:static\s+|inline\s+)*(?:[A-Za-z_][\w:<>\*&\s]*?)\s+\**(remoteTelemetry\w+)\s*\([^;{]*\)\s*(?:const\s*)?\{", re.M)


def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), s, flags=re.S)
    return re.sub(r"//[^\n]*", lambda m: " " * len(m.group(0)), s)


class DeclOrder(unittest.TestCase):
    def test_definitions_are_declared_before_first_use(self):
        code = strip_comments(DEV)
        hdr = strip_comments(HDR)
        bad = []
        for m in DEF.finditer(code):
            name = m.group(1)
            defpos = m.start()
            if re.search(r"\b" + name + r"\s*\(", hdr):          # declared in the public header, included first
                continue
            proto = re.search(r"^[^\n{};]*\b" + name + r"\s*\([^;{]*\)\s*;", code, re.M)   # a prototype inside the device header
            first_use = None
            # the first textual hit that is not the definition itself
            for hit in re.finditer(r"(?<![\w])" + name + r"\s*\(", code):
                if hit.start() == m.start(1):
                    break
                if hit.start() < defpos and not (proto and proto.start() <= hit.start()):
                    bad.append((name, code.count("\n", 0, hit.start()) + 1, code.count("\n", 0, defpos) + 1))
                    break
        self.assertEqual(bad, [], "used before definition and not declared in RemoteTelemetry.h: " + repr(bad))

    def test_no_file_scope_variable_is_defined_twice(self):
        # Build of 2.0.0-beta.638 (TASK-3217 restack) failed: "redefinition of volatile bool remoteTelemetryWanted" (defined at the top and again
        # lower in the file after a merge). The host tests never compile the whole unit, so this checks the text.
        code = strip_comments(DEV)
        seen = {}
        dup = []
        for n, line in enumerate(code.split("\n"), 1):
            m = re.match(r"static\s+(?:volatile\s+|const\s+)*[\w:<>]+\s+\*?(\w+)(?:\[[^\]]*\])?\s*(?:=|;)", line)
            if m:
                if m.group(1) in seen: dup.append((m.group(1), seen[m.group(1)], n))
                seen.setdefault(m.group(1), n)
        self.assertEqual(dup, [], "file-scope variable defined twice (name, first line, again): " + repr(dup))

    def test_consent_accessors_are_declared_in_the_header(self):
        for n in ("remoteTelemetryConsentVersion", "remoteTelemetryConsentEpoch"):
            self.assertRegex(HDR, r"\b" + n + r"\(\);")


if __name__ == "__main__":
    unittest.main()
