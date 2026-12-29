#!/usr/bin/env python3
"""TASK-3829: build.bat must treat negative exit codes as failures and only 0 as success.

cmd's `if errorlevel 1` is true for codes >= 1, so a crashed tool ending in -1 or
-1073741819 was read as success. A failure check is now `not "%ERRORLEVEL%"=="0"` or the
pair `if errorlevel 1` + `if not errorlevel 0`; a success check is `if errorlevel 0 if not
errorlevel 1`. The one deliberate `if errorlevel 1 exit /b 0` (no base interpreter found,
portable bootstrap follows) is allowed and documented.

Old-vs-fix: OTGW_BUILD_BAT points at another build.bat.
Run: python tests/test_build_bat_errorlevel_3829.py
"""
import os
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAT = Path(os.environ.get("OTGW_BUILD_BAT") or HERE.parent / "build.bat")


def problems(text):
    lines = [l.rstrip() for l in text.splitlines()]
    bad = []
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line == "if errorlevel 1 exit /b 1":
            prev = lines[i - 1].strip() if i else ""
            if prev != "if not errorlevel 0 exit /b 1":
                bad.append(f"line {i + 1}: positive-only failure check: {line}")
        if line == "if errorlevel 1 (":
            bad.append(f"line {i + 1}: positive-only failure block: {line}")
        if line.startswith("if not errorlevel 1"):
            bad.append(f"line {i + 1}: negative exit reads as success: {line}")
    return bad


class BuildBatErrorlevel(unittest.TestCase):
    def test_negative_exit_codes_are_failures(self):
        text = BAT.read_text(encoding="utf-8")
        self.assertEqual(problems(text), [])
        self.assertIn('if errorlevel 1 exit /b 0', text, "the find_python fallback stays intentional")
        self.assertIn("TASK-3829", text, "the intentional fallback carries its reason")


if __name__ == "__main__":
    unittest.main(verbosity=2)
